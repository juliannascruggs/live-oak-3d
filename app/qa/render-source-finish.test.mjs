import assert from 'node:assert/strict';
import { sourcedRenderFinish } from '../render-source-finish.js';

const votes=[{photo:'P10',capture:'A',finish:'paint-white'},{photo:'P26',capture:'B',finish:'paint-white'}];
const cabinet={surface:'cabinets',renderFinishEvidence:votes};
assert.equal(sourcedRenderFinish(cabinet,{name:'White oak 2',userData:{}}),'paint-white');
assert.equal(sourcedRenderFinish({...cabinet,designFinish:{key:'oak'}},{name:'Oak plank',userData:{}}),null);
assert.equal(sourcedRenderFinish(cabinet,{name:'White oak',userData:{productUrl:'https://example.com'}}),null);
assert.equal(sourcedRenderFinish({...cabinet,renderFinishEvidence:[votes[0],{...votes[1],capture:'A'}]},{name:'White oak',userData:{}}),null);
assert.equal(sourcedRenderFinish({...cabinet,renderFinishEvidence:[...votes,{photo:'P21',capture:'C',finish:'wood'},{photo:'P23',capture:'D',finish:'wood'}]},{name:'White oak',userData:{}}),null);
assert.equal(sourcedRenderFinish({surface:'floors',renderFinishEvidence:votes},{name:'White oak',userData:{}}),null);
