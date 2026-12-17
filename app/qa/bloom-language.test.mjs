import test from 'node:test';
import assert from 'node:assert/strict';
import {parseBloom, bloomColors} from '../bloom-language.js';
const examples = [
 ['blush pink fading to ivory','fade'],['make it coral and cream','color'],['make the orchids deep plum and the buds lighter','color,tone'],['warmer lights','tone'],['taller and wispier','shape,density'],['more like wisteria','style'],['base 24 inches','base'],['only the selected flowers in coral','color'],['make it blush','color'],['paint the petals terracotta','color'],['make the buds champagne','color'],['make it oxblood','color'],['butter','color'],['lilac','color'],['make the stems sage','color'],['cooler lights','tone'],['lights in amber','color'],['darker petals','tone'],['make it more saturated','tone'],['shorter','shape'],['fuller','density'],['denser','density'],['more cascading','shape'],['more upright','shape'],['ink branch','style'],['switch to meadow drift','style'],['base height 12 in','base'],['please make it ruby','color'],['make it navy, gold and cream','color'],['make it #880066','color'],['blush pink fading to ivory, warmer lights, base 24 inches','fade,tone,base'],['make the flowers lighter','tone'],['blush pink to ivory','fade'],['wisteria and taller','style,shape'],['make it more like the orchid','style']
];
for (const [phrase, kinds] of examples) test(phrase,()=>assert.equal(parseBloom(phrase).map(x=>x.kind).join(','),kinds));
for (const phrase of ['make it plaid','warmer lights, make it sparkle','base 300 inches','make the base red','do not make it coral','coral and nonsense','move the room']) test(`reject: ${phrase}`,()=>assert.throws(()=>parseBloom(phrase),/Try/));
test('typed/spoken aliases give exact colors and scope',()=>{
 assert.ok(Object.keys(bloomColors).length>=190);
 assert.deepEqual(parseBloom('blush pink fading to ivory')[0].colors,['#e8a7b6','#fffff0']);
 assert.equal(parseBloom('only the selected flowers in coral')[0].target,'selected');
 assert.equal(parseBloom('base twenty four inches')[0].value,24);
});
