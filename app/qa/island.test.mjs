import test from 'node:test';
import assert from 'node:assert/strict';
import {buildInterior} from '../interior.js';

function island(){
 const group=(p,name)=>{const g={name,userData:{},children:[],position:{set(){}},rotation:{}};p.children.push(g);return g;};
 const box=(p,name,w,h,d,x,y,z,material,finish)=>{const o={name,w,h,d,x,y,z,material,finish,userData:{}};p.children.push(o);return o;};
 const levels=[{children:[]},{children:[]}];
 buildInterior(levels,{box,group},{FF2:12});
 return levels[0].children[0].children.find(o=>o.name==='Kitchen').children;
}

test('waterfall joins only the photographed end without enlarging the worktop',()=>{
 const parts=island(), top=parts.find(o=>o.name==='Island counter');
 const ends=parts.filter(o=>o.userData.islandRole==='waterfall');
 assert.equal(ends.length,1);
 const [end]=ends;
 assert.ok(Math.abs(end.x-end.w/2-(top.x-top.w/2))<1e-8);
 assert.ok(Math.abs(end.y-end.h/2)<1e-8 && Math.abs(end.y+end.h/2-(top.y-top.h/2))<1e-8);
 assert.equal(end.d,top.d);assert.equal(end.material,top.material);assert.equal(end.finish,top.finish);
});

test('photo-backed kitchen has white stone, an exposed hood and two open shelves',()=>{
 const parts=island(), byName=name=>parts.find(o=>o.name===name);
 const top=byName('Island counter'), range=byName('Range'), hood=byName('Range hood canopy');
 assert.ok(top.material.color.getHex()>=0xf2f2f2,'island stone is tan');
 assert.equal(top.material.name,'White island stone');
 assert.ok(hood && hood.x===range.x && hood.y>range.y+2);
 assert.ok(byName('Range hood chimney'));
 const shelves=parts.filter(p=>p.name.startsWith('Floating kitchen shelf'));
 assert.equal(shelves.length,2);
 assert.ok(shelves.every(p=>p.h<.25 && p.y>range.y));
 assert.ok(parts.filter(p=>p.name.startsWith('Diamond tile backsplash')).length>=2);
 assert.ok(parts.filter(p=>p.userData.cabinet?.modules==='upper').every(p=>Math.abs(p.x-range.x)>(p.w+hood.w)/2));
});

test('seating face is dark and recessed from countertop edge',()=>{
 const parts=island(), top=parts.find(o=>o.name==='Island counter');
 const face=parts.find(o=>o.userData.islandRole==='seating-face');
 assert.ok(face, 'missing sourced seating face');
 assert.ok(top.z+top.d/2-(face.z+face.d/2)>.5);
 assert.ok(face.material.color.getHex()<0x404040);
 assert.equal(face.finish,'cabinets');
});
