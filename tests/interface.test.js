// Tests the offline page in a simulated DOM. Requires jsdom 26 and Node 22+.
const {JSDOM}=require('jsdom'),assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path');
const html=fs.readFileSync(path.join(__dirname,'../ThreadDelta.html'),'utf8');
let saved;
const dom=new JSDOM(html,{runScripts:'dangerously',beforeParse(w){
  w.File=File;w.Blob=Blob;
  Object.defineProperty(w.crypto,'subtle',{value:crypto.subtle});
  w.URL.createObjectURL=b=>{saved=b;return 'blob:test'};
  w.URL.revokeObjectURL=()=>{};
  w.HTMLAnchorElement.prototype.click=()=>{};
  w.setTimeout=()=>{};
}});
const doc=dom.window.document,el=id=>doc.getElementById(id);
const pick=async (id,files)=>await el(id).onchange({target:{files,value:''}});
async function main(){
 if(el('lang').textContent==='中文')el('lang').click();
 await el('demo').onclick();
 assert.equal(doc.querySelectorAll('.row').length,8);
 assert(el('list').textContent.includes('B 中未找到'));
 el('nums').children[1].click();assert.equal(doc.querySelectorAll('.row').length,4);
 el('feedback').click();assert(JSON.parse(await saved.text()).demo);
 el('reset').click();
 const file=(i,s)=>{const f=new File([s],'00000000-2222-4000-8000-'+String(i).padStart(12,'0')+'.jsonl');
 f.webkitRelativePath='user-<b>path</b>/'+f.name;return f};
 const a=Array.from({length:105},(_,i)=>file(i,'private content'));
 await pick('fa',a);await el('save').onclick();
 const manifest=await saved.text();
 assert(!manifest.includes('private')&&!manifest.includes('user-'));
 el('reset').click();await pick('fm',[new File([manifest],'test.json')]);
 const b=a.slice(1);b[0]=file(1,'private content add');await pick('fb',b);
 await el('go').onclick();assert.equal(el('page').textContent,'1 / 4');
 el('next').click();assert.equal(el('page').textContent,'2 / 4');
 el('filter').value='missing';el('filter').onchange({target:el('filter')});
 assert.equal(doc.querySelectorAll('.row').length,1);
 assert(el('list').textContent.includes('来自清单'));
 el('search').value='bad-id';el('search').oninput();assert.equal(doc.querySelectorAll('.row').length,0);
 el('lang').click();assert(el('list').textContent.includes('No matching IDs'));
 el('feedback').click();let r=JSON.parse(await saved.text());
 assert(!r.demo&&r.fromManifest&&r.counts.match===103&&r.counts.missing===1&&r.counts.extended===1);
 assert(!JSON.stringify(r).includes('user-')&&!JSON.stringify(r).includes('00000000-'));
 await pick('fm',[new File(['{}'],'bad.json')]);assert(el('results').hidden&&el('go').disabled);
 console.log('Simulated DOM passed',r);dom.window.close()
}
main().catch(e=>{console.error(e);process.exitCode=1});
