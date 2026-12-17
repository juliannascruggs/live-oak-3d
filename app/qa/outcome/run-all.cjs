const {run}=require('./harness.cjs');
const names=('selection-and-direct-edit cabinets-and-counters history layout-and-access files-and-scenes camera-and-walk materials-and-finishes floor-finishes estimate shop yard roof-deck measure edit-surfaces voice cabinet-studio kitchen-ideas island-sculpt bloom-fabrication wall-finishes realistic-view unreal-export publishing address-to-house product-placement render-sharing walkable-render video-tour immersive-viewing tell-ace-inbox-executor model-learning').split(' ');
const cases=Object.fromEntries(names.map(n=>[n,require(`./${n}.cjs`)]));
run(cases,process.argv.slice(2)).catch(e=>{console.error(e);process.exitCode=1;});
