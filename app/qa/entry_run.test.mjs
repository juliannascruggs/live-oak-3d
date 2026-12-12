import test from 'node:test';
import assert from 'node:assert/strict';
import {entryRun} from '../opening-layout.js';

test('stairs meet the driveway elevation and stay at its end, not at the door',()=>{
 const run=entryRun({door:30,runEnd:60,threshold:0,arrival:-2,grade:()=>-2,
                    landingWidth:6,tread:1.1,maxRise:.55,minRisers:2,maxRisers:3});
 assert.equal(run.landing.start,27);
 assert.ok(run.walk.end>56,'the walk reaches the parking approach before descending');
 assert.equal(run.steps.at(-1).end,60);
 assert.equal(run.steps.at(-1).top,-2);
 let h=run.walk.endTop;
 for(const step of run.steps){assert.ok(h>step.top && h-step.top<=.55); h=step.top;}
});
test('reject impossible site controls rather than reverse the route',()=>{
 assert.throws(()=>entryRun({door:30,runEnd:31,threshold:0,arrival:-2,landingWidth:6,tread:1,maxRise:.5}),/run/i);
});
