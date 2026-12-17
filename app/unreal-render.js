import {exportGLB} from './unreal-package.js';

export function wireUnrealRender({$, T, root, design, prune, camera, baked, rooms, floorY, outlines}) {
  const button=$('render-unreal');
  const image=$('render-image'), download=$('render-download'), status=$('render-status');
  const base=document.querySelector('meta[name="unreal-render-api"]')?.content || '/house3d-api';
  let imageURL;
  const quality='high';
  async function request(path, options={}) {
    const res=await fetch(base+path,{...options,cache:'no-store',credentials:'omit',redirect:'error',
      signal:AbortSignal.timeout(75_000)});
    if(!res.ok){
      const state=res.status===503?await res.json().catch(()=>null):null;
      const reason=state?.message??state?.error;
      const busy=res.status===409||res.status===429||(res.status===503&&(state?.status==='busy'||reason==='Unreal is busy — try again in a minute'));
      const error=new Error(busy?'Unreal is busy — try again in a minute':'Unreal rendering is offline right now');
      error.renderStatus=true;throw error;
    }
    return res;
  }
  async function render() {
    button.disabled=true;
    status.textContent='Preparing your design…';
    try {
      if (base !== '/house3d-api') await request('/health');
      const model=structuredClone(design()); model.requests=[];
      const view={eye:camera.position.toArray(),target:camera.getWorldDirection(new T.Vector3()).add(camera.position).toArray(),fov:camera.fov,aspect:camera.aspect};
      const glb=await exportGLB(root,model,prune,{realistic:base==='/house3d-api'||quality==='baked',rooms:quality==='baked'?rooms:[],floorY,outlines:quality==='baked'?outlines:[]});
      const meta=JSON.stringify({design:model,camera:view,quality});
      const body=new FormData();body.append('snapshot',new Blob([meta]),'snapshot.json');body.append('model',new Blob([glb]),'design.glb');
      status.textContent='Sending your design to the MacBook…';
      const {id}=await (await request('/render',{method:'POST',body})).json();
      const until=Date.now()+270_000;
      while(Date.now()<until){
        const res=await request('/render/'+encodeURIComponent(id));
        if(res.headers.get('content-type')==='model/gltf-binary'){
          status.textContent=await baked.load(await res.blob())?'Baked daylight ready.':'Could not open this bake. See the studio status.';return;
        }
        if(res.headers.get('content-type')==='image/jpeg'){
          const url=URL.createObjectURL(await res.blob());
          try{const preview=new Image();preview.src=url;await preview.decode();}
          catch(error){URL.revokeObjectURL(url);throw error;}
          if(imageURL)URL.revokeObjectURL(imageURL);
          imageURL=url;image.src=url;download.href=url;image.hidden=false;download.hidden=false;
          status.textContent='Unreal render ready.';return;
        }
        const state=await res.json();
        if(state.status==='failed')throw Error('Render failed');
        status.textContent=quality==='baked'?'Baking daylight on the MacBook…':'Rendering on the MacBook…';
        await new Promise(resolve=>setTimeout(resolve,1300));
      }
      throw Error('Render timed out');
    }catch(error){
      status.textContent=error.renderStatus?error.message:'Unreal rendering is offline right now';
    }finally{button.disabled=false;}
  }
  button.onclick=()=>void render();
}
