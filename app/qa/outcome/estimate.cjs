const {assert,need,glb,single}=require('./harness.cjs');
module.exports=single(module,async h=>{
const {editor,tab,l,click,download}=h;await editor();await tab('shop');await l('#shop-results article').filter({hasText:/Wolf.*36/}).first().locator('button:text-is("Replace range")').click();await click('#running-budget');
const row=l('#estimate-table tbody tr[data-line]').first();await row.waitFor();await row.locator('input[data-cost=price]').fill('123');await row.locator('input[data-cost=price]').press('Tab');
const total=await l('#budget-total').textContent();assert.notEqual(total,'$0');assert.match(await l('#estimate-totals').innerText(),/\$123\.00/);
const csv=(await download('#estimate-csv')).toString();const lines=csv.trim().split(/\r?\n/);const cols=line=>[...line.matchAll(/"((?:[^"]|"")*)"(?:,|$)/g)].map(a=>a[1]);const cells=cols(lines[1]);assert.equal(Number(cells[8]),123);assert.equal(Number(cells[19]),Number(total.replace(/[$,]/g,'')));
const xlsx=await download('#estimate-xlsx');const {zipEntries}=require('./zip.cjs');const xml=zipEntries(xlsx).get('xl/worksheets/sheet1.xml').toString();assert.match(xml,/<c r="I2"><v>123<\/v>/);assert(xml.includes(`<v>${cells[19]}</v>`));assert.match(xml,/<f>/);
await tab('history-panel');await l('#history-list button').first().click();await click('#running-budget');assert.match(await l('#estimate-totals').innerText(),/No changes/);
return `Unit price $123 recalculated to ${total}; CSV and decoded XLSX agree; Undo removed the priced edit`;
});
