import {test} from 'node:test';
import assert from 'node:assert/strict';
import {existsSync} from 'node:fs';

test('concept look has deterministic, bounded quality and physical finish definitions',async()=>{
 const path=new URL('../concept-look.js',import.meta.url);
 assert.ok(existsSync(path),'the proposed-house renderer lacks a look-development profile');
 const {lookQuality,finishProfiles}=await import(path);
 assert.ok(lookQuality(true,3).shadow<lookQuality(false,3).shadow);
 assert.ok(lookQuality(true,3).dpr<=1.25);
 for(const key of ['limestone','wood','stucco','roof','glass','paving','ground'])assert.ok(finishProfiles[key],key);
 assert.ok(finishProfiles.glass.roughness<finishProfiles.limestone.roughness);
});
