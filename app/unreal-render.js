import {exportGLB} from './unreal-package.js';

export function wireUnrealRender({$, T, root, design, prune, camera, baked, rooms, floorY, outlines}) {
  const button=$('render-unreal'), auth=$('render-auth'), password=$('render-password');
  const image=$('render-image'), download=$('render-download'), status=$('render-status');
  const base=document.querySelector('meta[name="unreal-render-api"]')?.content || '/house3d-api';
  const bake=$('render-baked');
  let secret='', imageURL, quality='high';
  async function request(path, options={}) {
    const res=await fetch(base+path,{...options,cache:'no-store',credentials:'omit',redirect:'error',
      signal:AbortSignal.timeout(75_000),headers:{...options.headers,Authorization:'Bearer '+secret}});
    if(!res.ok){const error=new Error();error.code=res.status;throw error;}
    return res;
  }
  async function render() {
    button.disabled=true;bake.disabled=true; auth.hidden=true;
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
        if(state.status==='failed'){status.textContent=state.message;return;}
        status.textContent=quality==='baked'?'Baking daylight on the MacBook…':'Rendering on the MacBook…';
        await new Promise(resolve=>setTimeout(resolve,1300));
      }
      status.textContent='The render is taking too long. Try again in a moment.';
    }catch(error){
      if(error.code===401){secret='';auth.hidden=false;password.focus();status.textContent='Enter your studio password to render.';}
      else if(error.code===429||error.code===409)status.textContent='The renderer is busy. Try again in a moment.';
      else if(error.code===413)status.textContent='This design is too large to send to Unreal.';
      else if(error.code===422)status.textContent='Unreal could not read this design or camera view.';
      else status.textContent='Could not reach the Unreal renderer. The render bridge may be offline. Try again in a moment.';
    }finally{button.disabled=false;bake.disabled=false;}
  }
  const start=q=>{quality=q;if(secret)void render();else{auth.hidden=false;password.focus();}};
  button.onclick=()=>start('high');bake.onclick=()=>start('baked');
  auth.onsubmit=event=>{event.preventDefault();secret=password.value;password.value='';void render();};
}
