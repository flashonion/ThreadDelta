/* ThreadDelta 0.1 — local comparison engine, no I/O beyond selected File objects */
const TD = (() => {
  const block = 4 * 1024 * 1024;
  const uuid = '[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}';
  const codex = new RegExp('^rollout-(?:.+-)?('+uuid+'(?:_'+uuid+')?)\\.jsonl(?:\\.zst)?$', 'i');
  const claude = new RegExp('^('+uuid+')\\.jsonl$', 'i');
  const valid = new RegExp('^(?:codex:'+uuid+'(?:_'+uuid+')?|claude:'+uuid+')$');
  function key(file) {
    const c = file.name.match(codex), a = file.name.match(claude);
    return c ? 'codex:'+c[1].toLowerCase() : a ? 'claude:'+a[1].toLowerCase() : null;
  }
  function select(list) {
    const entries = [], excluded = {other:0,possible:0};
    for (const file of list) {
      const id = key(file);
      if (id) entries.push({id,size:file.size,file});
      else if (/\.jsonl(?:\..+)?$|^rollout-|\.sqlite$/i.test(file.name)) excluded.possible++;
      else excluded.other++;
    }
    return {entries,excluded};
  }
  const digest = async data => new Uint8Array(await crypto.subtle.digest('SHA-256', data));
  async function fingerprint(file, length = file.size, tick=()=>{}) {
    const hashes = new Uint8Array(Math.ceil(length/block)*32);
    for(let i=0; i<length; i+=block) {
      const buf=await file.slice(i,Math.min(i+block,length)).arrayBuffer();
      if(buf.byteLength!==Math.min(block,length-i)) throw Error('incomplete');
      hashes.set(await digest(buf),i/block*32);
      tick(buf.byteLength);
    }
    return Array.from(await digest(hashes),x=>x.toString(16).padStart(2,'0')).join('');
  }
  function parse(raw) {
    const m=JSON.parse(raw);
    if(m.format!=='ThreadDelta/1' || !Array.isArray(m.entries) || !m.entries.length ||
      ![m.excluded?.possible,m.excluded?.other].every(n=>Number.isSafeInteger(n)&&n>=0) ||
      !m.entries.every(x=>x&&typeof x.id==='string'&&valid.test(x.id)&&Number.isSafeInteger(x.size)&&x.size>=0&&
        typeof x.sum==='string'&&/^[0-9a-f]{64}$/.test(x.sum))) throw Error('manifest');
    return {entries:m.entries.map(({id,size,sum})=>({id,size,sum})),excluded:{other:m.excluded.other,possible:m.excluded.possible}};
  }
  async function snapshot(a,tick) {
    if(!a.entries.length)throw Error('empty');
    const entries=[];
    for(const x of a.entries) entries.push({id:x.id,size:x.size,sum:x.sum||await fingerprint(x.file,x.size,tick)});
    return {format:'ThreadDelta/1',excluded:a.excluded,entries};
  }
  const group=a=>{
    const m=new Map();
    for (const x of a.entries){if(!m.has(x.id))m.set(x.id,[]);m.get(x.id).push(x)}
    return m;
  };
  async function compare(a,b,tick=()=>{}) {
    const A=group(a), B=group(b), rows=[];
    for (const id of new Set([...A.keys(),...B.keys()])) {
      const aa=A.get(id)||[],bb=B.get(id)||[],[x]=aa,[y]=bb;
      let status;
      if(aa.length>1||bb.length>1) status='duplicate';
      else if(!y) status='missing';
      else if(!x) status='new';
      else if(!x.size || !y.size) status='empty';
      else if(x.size>y.size) status='smaller';
      else {
        try {
          const sum=x.sum||await fingerprint(x.file,x.size,tick);
          const same=sum===await fingerprint(y.file,x.size,tick);
          status=same?(x.size===y.size?'match':'extended'):'changed';
        } catch {status='unreadable'}
      }
      rows.push({id,status,a:aa,b:bb});
      tick(0);
    }
    return rows;
  }
  return {select,parse,snapshot,compare,key,fingerprint};
})();
if(typeof module!=='undefined')module.exports=TD;
