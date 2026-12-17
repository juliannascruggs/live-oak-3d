import {rankIdeas, materialCatalog, ideaOptions} from './kitchen-ideas.js';
import {hardwareProduct, tradeFor} from './kitchen-hardware.js';

const usd = value => value.toLocaleString('en-US',{style:'currency',currency:'USD'});
const el = (tag, text, cls) => { const n=document.createElement(tag); if(text) n.textContent=text; if(cls) n.className=cls; return n; };
const link = (url,text) => { const a=el('a',text); a.href=url; a.target='_blank'; a.rel='noopener noreferrer'; return a; };
const swatches = colors => { const n=el('span','','ki-palette'); n.setAttribute('aria-hidden','true'); for (const c of colors) { const s=el('span'); s.style.backgroundColor=c; n.append(s); } return n; };

export function wireKitchenIdeas({$,cat,target,apply,undo,canUndo,pickLine}) {
  let ideas=rankIdeas(), active=0;
  const catalog=materialCatalog(cat), strip=$('ki-strip');
  function show(index, focus=false) {
    active=(index+ideas.length)%ideas.length;
    const idea=ideas[active], {lines,stock,pull}=ideaOptions(cat,idea), price=cat.lines[lines[0]]?.rows;
    for (const [i,button] of Array.from(strip.children).entries()) button.setAttribute('aria-pressed',String(i===active));
    const thumb=strip.children[active];
    if(focus) thumb.focus({preventScroll:true});
    if (thumb.offsetLeft < strip.scrollLeft || thumb.offsetLeft+thumb.offsetWidth > strip.scrollLeft+strip.clientWidth) strip.scrollLeft=thumb.offsetLeft;
    $('ki-count').textContent=`${active+1} / ${ideas.length}`;
    $('ki-name').textContent=idea.name;
    $('ki-pitch').textContent=idea.pitch;
    const rows=$('ki-materials'); rows.replaceChildren();
    const pullPrice=hardwareProduct(pull)?.offer.priceUsd, listed=price?.filter(r=>Number.isFinite(r.usd))??[];
    const from=listed.length?Math.min(...listed.map(r=>r.usd)):null;
    const finish=(role,note='')=>rows.append(el('li',`${role}: ${idea.materials[role.toLowerCase()]}${note}`));
    finish('Fronts', from===null?'':` · ${cat.lines[lines[0]].label} from ${usd(from)} per order unit`);
    finish('Counter',' · quote for your size');
    finish('Hardware',pullPrice==null?'':` · suggested pull ${usd(pullPrice)} each`);
    finish('Island',stock?.kind==='fabrication_sheet'?' · fabrication stock, not a finished top':'');
    const refs=$('ki-references'); refs.replaceChildren();
    for (const [label,text] of [['Show kitchen',idea.show_kitchen],['Back kitchen',idea.back_kitchen],['Budget',idea.budget_translation],['Before ordering',idea.specification_check]]) if(text) refs.append(el('p',`${label}: ${text}`));
    for (const ref of idea.reference_images??[]) refs.append(link(ref.article_url, `${ref.project_designer}${ref.published_image_credit?` · ${ref.published_image_credit}`:''} ↗`));
    for (const [i,url] of (idea.source_urls??[]).entries()) refs.append(link(url,`Trend source ${i+1} ↗`));
  }
  function rank() {
    ideas=rankIdeas($('ki-text').value);
    strip.replaceChildren(...ideas.map((idea,i)=>{
      const b=el('button','','ki-thumb'); b.type='button'; b.title=idea.name; b.setAttribute('aria-label',idea.name); b.append(swatches(idea.palette),el('small',`${i+1}`)); b.onclick=()=>show(i); return b;
    }));
    show(0);
  }
  $('ki-form').onsubmit=e=>{e.preventDefault();rank();};
  $('ki-prev').onclick=()=>show(active-1); $('ki-next').onclick=()=>show(active+1);
  strip.addEventListener('keydown', e=>{if (['ArrowLeft','ArrowRight'].includes(e.key)) {e.preventDefault();show(active+(e.key==='ArrowLeft'?-1:1),true);}});
  $('ki-apply').onclick=()=>{$('ki-status').textContent=apply(ideas[active]); sync();};
  $('ki-undo').onclick=()=>{if(undo()) $('ki-status').textContent='Kitchen idea undone.';sync();};
  function sync() { const current=target(); $('ki-target').textContent=current.label; $('ki-apply').disabled=!current.ready; $('ki-undo').hidden=!canUndo(); }

  const Speech=window.SpeechRecognition||window.webkitSpeechRecognition, mic=$('ki-mic');
  if(Speech) {
    mic.hidden=false;
    let speech;
    const stopped=()=>{mic.setAttribute('aria-pressed','false'); mic.textContent='Dictate';speech=null;};
    mic.onclick=()=>{
      if(speech) {speech.stop();return;}
      try {
        speech=new Speech(); speech.lang='en-US';
        speech.onresult=e=>{$('ki-text').value=e.results[0][0].transcript.slice(0,600);rank();$('ki-status').textContent='Ideas matched to your description.';};
        speech.onerror=()=>{$('ki-status').textContent='Dictation unavailable. You can still type a description.'; stopped();}; speech.onend=stopped;
        speech.start(); mic.setAttribute('aria-pressed','true');mic.textContent='Stop';
        $('ki-status').textContent='Listening… your browser may send audio to its speech service.';
      } catch {stopped();$('ki-status').textContent='Dictation unavailable. You can still type a description.';}
    };
  }

  const filter=$('ki-search'), list=$('ki-products');
  function renderCatalog() {
    const q=filter.value.trim().toLowerCase().split(/\s+/).filter(Boolean);
    const matches=catalog.filter(p=>q.length?q.every(w=>`${p.label} ${p.supplier} ${p.fit??''} ${p.kind??''} ${p.tags?.join(' ')??''} ${p.rows.map(r=>r.sku??'').join(' ')}`.toLowerCase().includes(w)):p.trend);
    $('ki-product-count').textContent=`${matches.length} ${matches.length===1?'result':'results'}`;
    list.replaceChildren(...matches.map(p=>{
      const detail=el('details','','ki-product'); detail.append(el('summary',`${p.label} · ${p.supplier}`));
      detail.addEventListener('toggle',()=>{
        if(!detail.open||detail.children.length>1)return;
        detail.append(el('p',p.fit ? `${p.fit} · ${p.line?'Listed compatible fronts only for layout.':'Verify mounting / request a quote.'}` : p.kind?.includes('sheet')||p.kind==='decorative_cladding'?'Raw stock or cladding, not a ready-to-hang front.':'Confirm dimensions, fabrication and fit before ordering.'));
        if (p.line) {const b=el('button','Use this front line'); b.type='button'; b.onclick=()=>{$('ki-catalog-status').textContent=pickLine(p.line);}; detail.append(b);}
        const program=tradeFor(p.supplier); if (program) detail.append(link(program.application_url,`Trade pricing & terms · ${program.program} ↗`));
        if (p.url) detail.append(link(p.url,'Supplier site ↗'));
        const sizes=el('ul','','ki-size-list');
        for(const r of p.rows) {
          const item=el('li'), title=[r.size,r.sku,r.kind?.replaceAll('_',' ')].filter(Boolean).join(' · ');
          if(r.url)item.append(link(r.url,`${title||'Supplier listing'} ↗`)); else item.append(el('span',title));
          item.append(el('small',`${r.usd==null?'Quote / price not listed':usd(r.usd)}${(r.piecesPerOrder??r.pieces)>1?` / pack of ${r.piecesPerOrder??r.pieces}`:''}${r.seen?` · ${r.liveChecked?'Price checked':'Seen'} ${r.seen}`:''}${r.pageGone?' · Product page gone — pick another':''}`));
          if(r.fitStatus==='verify_custom_boring') item.append(el('small','Blank only — confirm drilling and fit.'));
          sizes.append(item);
        }
        if(p.rows.length) detail.append(sizes); else detail.append(el('small','Request a quote for your size.'));
      });
      return detail;
    }));
  }
  filter.oninput=renderCatalog;
  $('ki-catalog').addEventListener('toggle',()=>{if($('ki-catalog').open&&!list.children.length)renderCatalog();});
  rank(); sync();
  return {sync};
}
