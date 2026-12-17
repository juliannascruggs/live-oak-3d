import {layoutConcepts,feedbackRules} from './area-layout.js';
self.onmessage=({data:{ctx,text,notes}})=>{
 try{layoutConcepts(ctx,text,feedbackRules([text,...notes]),concept=>self.postMessage({concept}));self.postMessage({done:true});}
 catch{self.postMessage({failed:true});}
};
