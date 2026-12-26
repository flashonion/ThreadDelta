const $=id=>document.getElementById(id);
let en=!navigator.language.startsWith('zh'), A,B,rows=null,demo=false,busy=false,page=0,filter='all',manifest=false;
const t=(z,e)=>en?e:z;
const copy={
privacy:['● 本地只读 · 无上传','● Local only · Read-only'],title:['换了电脑，旧会话都在吗？','Did every chat make the move?'],
intro:['选择迁移前后的两个文件夹，核对本地会话文件。两台电脑不在一起时，先在旧电脑导出清单。','Compare two folders of local transcripts. On separate computers? Save a manifest on the old one first.'],
src:['原始记录','Originals'],dst:['迁移后的副本','Copied files'],choose:['选择文件夹','Choose folder'],load:['导入清单','Load manifest'],save:['导出清单','Save manifest'],demo:['试用示例 →','Try a demo →'],go:['开始核对 →','Compare →'],reset:['清空','Reset'],
help:['选哪个文件夹？怎样跨电脑核对？','Which folders? How do I compare across machines?'],
help1:['先关闭正在写入会话的应用。Codex 请选 ~/.codex/sessions，归档记录另选 ~/.codex/archived_sessions 单独核对。Claude Code 选 ~/.claude/projects。Windows 中 ~ 代表用户主目录。自定义存储位置请选对应目录。','Close active writers. Select ~/.codex/sessions for Codex. Compare ~/.codex/archived_sessions separately. For Claude Code choose ~/.claude/projects. On Windows ~ means your user folder. Use custom equivalents if configured.'],
help2:['跨电脑时，旧电脑选 A 后导出清单，把清单和工具带到新电脑。在 A 导入清单，B 选择对应的副本。清单含文件 ID、大小、校验值和排除计数，请自行保管。清单无法恢复聊天。','On the old machine choose A and save a manifest. Take the app and manifest to the new machine. Load the manifest in A and select the copied folder in B. Keep the manifest private. It holds IDs, sizes, fingerprints and exclusion counts, and cannot restore chats.'],
help3:['只识别文件名为 rollout-…-UUID.jsonl（含可选 _UUID 后缀及 .zst 压缩）或 UUID.jsonl 的文件。按原始字节比对。其他文件不参与，包括数据库、附件及部分子代理记录。请核对报告的排除计数。','Only rollout-…-UUID.jsonl (optional _UUID suffix and .zst compression) and UUID.jsonl names qualify. Comparison uses raw bytes. Databases, attachments and some subagent records are excluded. Check exclusion counts.'],
report:['核对结果','Comparison'],feedback:['下载匿名计数','Download counts'],limit:['仅核对选中且能识别的文件。源文件本身可能不完整。结果无法证明侧栏可见、聊天可恢复或备份完整，请保留原件。','Only selected, recognized files are checked. Originals may already be incomplete. Results cannot confirm sidebar visibility, restorability or full backup coverage. Keep your originals.'],
all:['全部 ID','All IDs'],review:['待核实','Review'],kept:['原内容保留','Original retained'],missing:['B 中未找到','Missing in B'],smaller:['B 文件更小','Smaller in B'],changed:['内容不同','Different bytes'],duplicate:['ID 重复','Duplicate ID'],empty:['存在空文件','Empty file'],unreadable:['读取失败','Read failed'],extended:['末尾有新增','Appended'],match:['逐字节一致','Same bytes'],new:['仅 B 有','Only in B']};
const why={
missing:['请核对目录范围、归档位置和文件名。此 ID 未在 B 的已识别文件中出现。','Check folder scope, archives and filenames. This ID was absent from recognized files in B.'],
smaller:['副本更小。可能被截短、压缩或重写，请保留 A 并手动核实。','The copy is smaller. Check for truncation, compression or a rewrite. Keep A.'],
changed:['B 未保留 A 的完整字节前缀。压缩或元数据更新也会造成差异。','B does not begin with all bytes of A. Recompression or metadata changes can also cause this.'],
duplicate:['同一侧存在多个候选文件，未自动选择。请缩小到单个记录目录重试。','Multiple candidates on one side. Retry with narrower folders.'],
empty:['至少有一份记录大小为零。请检查其他备份。','At least one file is empty. Check another backup.'],
unreadable:['无法完成比对，请关闭写入程序并重新选取文件夹。','Could not compare. Close active writers and reselect the folders.'],
extended:['B 的开头与 A 的全部内容一致，末尾有新字节。','B starts with the full byte content of A and has additional bytes.'],
match:['文件大小和内容指纹一致。','Size and content fingerprint match.'],new:['仅在 B 找到这个 ID，请核实是否为新会话。','Only B has this ID. Check if it is a new session.']};
const label=k=>copy[k][+en],fmt=n=>n==null?'—':n<1024?n+' B':n<1048576?(n/1024).toFixed(1)+' KiB':(n/1048576).toFixed(2)+' MiB';
const node=(tag,txt,cls)=>{const e=document.createElement(tag);e.textContent=txt;if(cls)e.className=cls;return e};
function info(s,base) {
  if(!s) return base?t('选择旧电脑的记录，或导入之前导出的清单。','Choose the old folder or load a saved manifest.'):t('选择新电脑或备份盘上的对应文件夹。','Choose the matching folder on the new device or backup drive.');
  return (demo?t('示例','Demo'):s.name)+' · '+s.entries.length+t(' 个识别文件',' recognized')+' · '+fmt(s.entries.reduce((a,x)=>a+x.size,0));
}
function display() {
  document.documentElement.lang=en?'en':'zh-CN';
  document.querySelectorAll('[data-t]').forEach(e=>e.textContent=label(e.dataset.t));
  $('lang').textContent=en?'中文':'English';$('an').textContent=info(A,true);$('bn').textContent=info(B,false);
  $('guide').textContent=busy?t('正在本地计算，请保持页面打开…','Checking locally. Keep this tab open…'):demo?t('模拟案例 · 两边文件总数相同，试着找出少了哪条。','Demo · Equal file counts. Can you find the missing ID?'):t('Codex 选 sessions，Claude Code 选 projects。请先关闭正在写入记录的应用。','Choose sessions for Codex or projects for Claude Code. Close active writers first.');
  for(const id of ['pickA','pickB','load','reset','go','save','demo','lang']) $(id).disabled=busy;
  $('go').disabled=busy||!A?.entries.length||!B?.entries.length;
  $('save').disabled=busy||!A?.entries.length||manifest||demo;
  $('prog').hidden=!busy;$('results').hidden=!rows;
  $('search').placeholder=t('搜索文件 ID','Search ID');
  if(rows) report();
}
function clearReport(){rows=null;filter='all';page=0;$('search').value='';$('notice').textContent='';$('list').replaceChildren()}
function reset(){A=B=null;demo=manifest=false;clearReport();display()}
$('reset').onclick=reset;$('lang').onclick=()=>{en=!en;display()};
function pick(id,cb){$(id).onchange=async e=>{const f=Array.from(e.target.files);e.target.value='';if(!f.length)return;if(demo)reset();clearReport();await cb(f);display()}}
for(const k of ['A','B']){
  const id='f'+k.toLowerCase();$('pick'+k).onclick=()=>$(id).click();
  pick(id,async files=>{
    const x=TD.select(files);x.name=files[0].webkitRelativePath.split('/')[0];
    if(k==='A'){A=x;manifest=false}else B=x;
    if(!x.entries.length)$('notice').textContent=t('这个目录没有可识别的会话文件。请展开下方说明核对目录。','No supported files found. Check the folder guide below.');
  })
}
$('load').onclick=()=>$('fm').click();
pick('fm',async ([f])=>{
  A=null;manifest=false;busy=true;display();
  try{if(f.size>64*1024*1024)throw Error();A=TD.parse(await f.text());A.name=f.name;manifest=true}
  catch{$('notice').textContent=t('请选择有效的 ThreadDelta 清单（最大 64 MiB）。','Select a valid ThreadDelta manifest (max 64 MiB).')}
  finally{busy=false}
});
function download(name,data) {
  const a=document.createElement('a');a.download=name;a.href=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:'application/json'}));a.click();setTimeout(()=>URL.revokeObjectURL(a.href),15000);
}
async function run(save=false){
  clearReport();busy=true;display();$('prog').removeAttribute('value');
  let done=0;const tick=n=>{done+=n;$('guide').textContent=t('已核对数据量 ','Bytes read · ')+fmt(done)};
  try{
    if(!globalThis.crypto?.subtle) throw Error();
    if(save){download('thread-delta-manifest.json',await TD.snapshot(A,tick));$('notice').textContent=t('已生成清单，仅含 ID、大小、校验值和排除计数。请保留原件。','Manifest generated with IDs, sizes, fingerprints and exclusion counts. Keep originals.')}
    else {rows=await TD.compare(A,B,tick);rows.sort((a,b)=>rank(a)-rank(b)||a.id.localeCompare(b.id))}
  }catch{$('notice').textContent=t('读取失败。请用桌面版 Chrome 或 Edge 打开本地文件，并重新选择目录。','Read failed. Open the local HTML in desktop Chrome or Edge and reselect the folders.')}
  finally{busy=false;display()}
}
$('go').onclick=()=>run();$('save').onclick=()=>run(true);
$('demo').onclick=async()=>{
  reset();demo=true;
  const sample=(i,s)=>new File([s],(i%2?'rollout-2026-12-01T10-10-10-':'')+String(i).repeat(8)+'-aaaa-4000-8000-00000000000'+i+'.jsonl');
  const one='{"n":1}\n',two=one+'{"n":2}\n';
  A=TD.select([1,2,3,4,5,6,7].map(i=>sample(i,two)));
  B=TD.select([sample(1,two),sample(2,one),sample(3,two+one),sample(5,two.replace('2','9')),sample(6,''),sample(7,two),sample(8,one)]);
  await run();
};
const rank=r=>r.status==='new'?2:['match','extended'].includes(r.status)?1:0;
const matches=(r,f)=>f==='all'||f==='review'&&rank(r)===0||f==='kept'&&rank(r)===1||f===r.status;
const count=f=>rows.filter(r=>matches(r,f)).length;
function report(){
  $('mode').textContent=demo?t('模拟数据','SAMPLE DATA'):'';
  $('coverage').textContent=[A,B].map((s,i)=>'AB'[i]+' · '+s.entries.length+t(' 个已识别，排除 ',' included, excluded ')+(s.excluded.other+s.excluded.possible)).join('    /    ');
  $('nums').replaceChildren();$('filter').replaceChildren();
  for(const f of ['all','review','kept','new',...Object.keys(why).filter(k=>k!=='new')]) {
    const n=count(f);
    if(['all','review','kept','new'].includes(f)){
      const b=node('button',label(f),filter===f?'on':'');b.prepend(node('b',n,'num'));b.onclick=()=>{filter=f;page=0;$('search').value='';report()};$('nums').append(b)
    }
    $('filter').add(new Option(label(f)+' ('+n+')',f));
  }
  $('filter').value=filter;
  $('summary').textContent=count('review')?t('先查看待核实项。展开每行可见文件位置及核查建议。','Review flagged IDs first. Expand a row for locations and next steps.'):t('A 中已识别的记录均能在 B 中找到相同内容或完整前缀。请继续检查应用内能否打开。','All recognized originals match or are prefixes of copies. Check in-app access separately.');
  const n=A.excluded.possible+B.excluded.possible;
  const sameSelection=!demo&&!manifest&&A.name===B.name&&A.entries.length===B.entries.length&&A.entries.every((x,i)=>{
    const y=B.entries[i];
    return x.file.webkitRelativePath===y.file.webkitRelativePath&&x.size===y.size&&x.file.lastModified===y.file.lastModified;
  });
  $('warn').hidden=!n&&!sameSelection;
  $('warn').textContent=n?t('另有 '+n+' 个可能相关的文件格式未纳入比对，结果仅覆盖已识别文件。',n+' potentially relevant files were excluded. Only recognized files were compared.'):'';
  if(sameSelection)$('warn').textContent+=t(' 两侧的相对路径、大小和修改时间相同。请确认 A 和 B 分别选了原件和副本，浏览器无法区分完整路径。',' The relative paths, sizes and timestamps match. Check that A and B are separate folders. Browsers hide full paths.');
  list()
}
$('filter').onchange=e=>{filter=e.target.value;page=0;report()};$('search').oninput=()=>{page=0;list()};
$('prev').onclick=()=>{page--;list()};$('next').onclick=()=>{page++;list()};
function list(){
  const shown=rows.filter(r=>matches(r,filter)&&r.id.includes($('search').value.trim().toLowerCase()));
  $('count').textContent=shown.length+t(' 条 · A / B 文件大小',' IDs · A / B sizes');$('list').replaceChildren();
  const pages=Math.ceil(shown.length/30);$('prev').disabled=page<=0;$('next').disabled=page+1>=pages;$('page').textContent=pages?page+1+' / '+pages:'0 / 0';
  if(!shown.length)$('list').append(node('p',t('没有匹配项。','No matching IDs.')));
  for(const r of shown.slice(page*30,page*30+30)){
    const d=node('details','','row'),s=node('summary',''),parts=r.id.split(':');
    s.append(node('span',label(r.status),'pill '+r.status),node('span',(parts[0]==='codex'?'Codex':'Claude')+' · '+parts[1].slice(0,8)+'…'+parts[1].slice(-4)));
    for(const side of ['a','b']) s.append(node('span',side.toUpperCase()+' '+(r[side].length>1?'×'+r[side].length:fmt(r[side][0]?.size))));
    d.append(s,node('p',why[r.status][+en]),node('code',r.id));
    for(const side of ['a','b'])for(const x of r[side]){const path=node('div',side.toUpperCase()+' · '+(x.file?.webkitRelativePath||x.file?.name||t('来自清单','Manifest'))+' · '+x.size+' B','sub');path.style.overflowWrap='anywhere';d.append(path)}
    $('list').append(d)
  }
}
$('feedback').onclick=()=>download('thread-delta-counts.json',{version:'0.1',demo,fromManifest:manifest,excluded:[A.excluded,B.excluded],counts:Object.fromEntries(Object.keys(why).map(k=>[k,count(k)]))});
display();
