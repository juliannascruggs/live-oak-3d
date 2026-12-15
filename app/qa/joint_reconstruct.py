"""Local, photo-only VGGT: all listing views in one attention sequence."""
import argparse
import hashlib
import json
from pathlib import Path
import time

import numpy as np
from PIL import Image


CHECKPOINT = 'd15bf50a8615c8225ed48b51ea5cac673d82442ec0309036df555a053253afe0'
PREPROCESS_VERSION = 'vggt-pad-patch14-v1'


def inventory(index, root):
    rows = sorted((p for p in json.loads(index.read_text()) if p['file'].startswith('photos/mls/')),key=lambda p:p['id'])
    if len(rows)!=38 or len({p['id'] for p in rows})!=38:
        raise ValueError('Expected the complete 38-photo listing inventory')
    sizes = []
    for p in rows:
        path = root/p['file']
        if hashlib.sha256(path.read_bytes()).hexdigest()!=p['sha256']:
            raise ValueError(f"{p['id']}: source changed")
        with Image.open(path) as im:
            sizes.append(im.size)
    return rows,sizes


def preprocess(im, side, fill):
    w,h = im.size
    scale = side/max(w,h)
    nw,nh = (min(side,max(14,14*round(n*scale/14))) for n in (w,h))
    x,y = (side-nw)//2,(side-nh)//2
    arr = np.full((side,side,3),fill,np.uint8)
    arr[y:y+nh,x:x+nw] = np.asarray(im.convert('RGB').resize((nw,nh),Image.Resampling.BICUBIC))
    return arr,np.array([[nw/w,0,x],[0,nh/h,y],[0,0,1]])


def chunk_attention(torch):
    # Only partition query rows, never keys or images, so each token still sees
    # all frames. Bound temporary attention memory on Apple Silicon.
    import torch.nn.functional as f
    sdpa = f.scaled_dot_product_attention
    def attention(q,k,v,*args,**kwargs):
        if q.shape[-2]<=2048:
            return sdpa(q,k,v,*args,**kwargs)
        if args or kwargs.keys()-{'dropout_p'} or kwargs.get('dropout_p',0):
            raise ValueError('Chunking requires unmasked inference attention')
        return torch.cat([sdpa(part.contiguous(),k,v) for part in q.split(256,dim=-2)],dim=-2)
    f.scaled_dot_product_attention = attention


def main(args):
    import torch
    from vggt.models.vggt import VGGT
    from vggt.utils.pose_enc import pose_encoding_to_extri_intri
    from joint_geometry import native_intrinsics
    start = time.monotonic()
    if args.side<140 or args.side%14:
        raise ValueError('Input side must be a multiple of 14 and at least 140')
    rows,sizes = inventory(args.index,args.root)
    with args.weights.open('rb') as f:
        if hashlib.file_digest(f,'sha256').hexdigest()!=CHECKPOINT:
            raise ValueError('Invalid VGGT research checkpoint hash')
    args.out.mkdir(parents=True,exist_ok=True)
    path = args.out/'reconstruction.npz'
    if path.exists():
        raise ValueError('Reconstruction already exists; use a fresh output directory')
    data = []
    for p in rows:
        with Image.open(args.root/p['file']) as im:
            data.append(preprocess(im,args.side,args.fill))
    affine = np.stack([a for _,a in data])
    device = 'mps' if torch.backends.mps.is_available() else 'cpu'
    dtype = torch.float16 if device=='mps' else torch.float32
    torch.set_num_threads(5)
    chunk_attention(torch)
    state = torch.load(args.weights,map_location='cpu',weights_only=True,mmap=True)
    model = VGGT(enable_point=False,enable_track=False).eval()
    report = model.load_state_dict({k:v for k,v in state.items() if not k.startswith(('point_head.','track_head.'))})
    del state
    model.to(device=device,dtype=dtype)
    # DPT's positional embedding uses float32 and promotes its feature maps.
    # Keep that head in float32, with only two decoded frames per chunk.
    model.depth_head.float()
    images = torch.from_numpy(np.stack([a for a,_ in data])).permute(0,3,1,2)[None].contiguous().to(device=device,dtype=dtype)/255
    for i,layer in enumerate(model.aggregator.global_blocks):
        if i%4==3:
            def progress(module, inputs, output, i=i):
                if device=='mps':
                    torch.mps.synchronize()
                print(f'joint attention {i+1}/{len(model.aggregator.global_blocks)}',flush=True)
            layer.register_forward_hook(progress)
    print(f'{device}: all {len(rows)} views together at {args.side}px; {report}',flush=True)
    with torch.inference_mode():
        tokens, idx = model.aggregator(images)
        pose = model.camera_head(tokens)[-1].float().cpu()
        ext,k = (x[0].numpy() for x in pose_encoding_to_extri_intri(pose,(args.side,args.side)))
        depth,conf = model.depth_head([t.float() if t is not None else None for t in tokens],
                                     images=images.float(),patch_start_idx=idx,frames_chunk_size=2)
        depth,conf = depth[0,...,0].float().cpu().numpy(),conf[0].float().cpu().numpy()
    if not np.isfinite(ext).all() or not np.isfinite(k).all() or np.min(k[:,0,0])<=0 or np.min(k[:,1,1])<=0:
        raise ValueError('Non-finite or invalid photo-only camera prediction')
    if not np.allclose(ext[:,:,:3] @ np.transpose(ext[:,:,:3],(0,2,1)),np.eye(3),atol=.002):
        raise ValueError('Invalid predicted camera rotation')
    raw_k = k
    native = np.stack([native_intrinsics(m,a,square_pixels=True) for m,a in zip(raw_k,affine)])
    k = affine @ native
    with path.with_suffix('.tmp').open('wb') as f:
        np.savez_compressed(f,ids=[p['id'] for p in rows],hashes=[p['sha256'] for p in rows],sizes=sizes,
                            preprocess=PREPROCESS_VERSION,affine=affine,k=k,raw_k=raw_k,ext=ext,depth=depth,confidence=conf)
    path.with_suffix('.tmp').replace(path)
    (args.out/'reconstruction.json').write_text(json.dumps(dict(method='facebook/VGGT-1B research',checkpoint_sha256=CHECKPOINT,
        preprocess=PREPROCESS_VERSION, pad_fill=args.fill, elapsed_s=round(time.monotonic()-start,2),device=device,side=args.side,
        cameras={p['id']:dict(sha256=p['sha256'],size_px=size,intrinsics=native[i].tolist(),
            raw_intrinsics=native_intrinsics(raw_k[i],affine[i]).tolist(),relative_extrinsics=ext[i].tolist())
            for i,(p,size) in enumerate(zip(rows,sizes))}),indent=2)+'\n')
    print(f'Saved {len(rows)} jointly inferred cameras and depth maps to {path}',flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out',type=Path,required=True)
    p.add_argument('--weights',type=Path,required=True)
    p.add_argument('--index',type=Path,default=Path('pipeline/photo_index.json'))
    p.add_argument('--root',type=Path,default=Path('.'))
    p.add_argument('--side',type=int,default=392)
    p.add_argument('--fill',type=int,choices=(0,255),default=255,help='White matches upstream VGGT pad mode; black is an ablation')
    main(p.parse_args())
