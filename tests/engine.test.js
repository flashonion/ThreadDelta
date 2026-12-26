const test=require('node:test'), assert=require('node:assert/strict'),td=require('../src/engine');
const id=n=>'87654321-0123-4567-8901-'+String(n).padStart(12,'0');
const f=(n,data,cc=false)=>new File([data],(cc?'':'rollout-2026-12-15T10-20-15-')+id(n)+'.jsonl');
const compare=async (a,b)=>(await td.compare(td.select(a),td.select(b))).map(r=>r.status);
for(const [name,p,q] of [['match','abc','abc'],['smaller','abc','ab'],['empty','',''],['extended','abc','abcd'],['changed','abc','abd'],['changed','abc','abcd'.toUpperCase()],['empty','abc','']]){
 test(name+' '+p+' → '+q,async()=>assert.deepEqual(await compare([f(1,p)],[f(1,q)]),[name]));
}
test('same count with one missing and one new',async()=>assert.deepEqual(await compare([f(1,'a')],[f(2,'a')]),['missing','new']));
test('duplicate ID',async()=>assert.deepEqual(await compare([f(1,'a'),f(1,'b')],[f(1,'a')]),['duplicate']));
test('provider namespacing',async()=>assert.deepEqual(await compare([f(1,'a',true)],[f(1,'a')]),['missing','new']));
test('ignored formats',()=>assert.deepEqual(td.select([new File(['a'],'agent-o.jsonl'),new File(['a'],'config.toml')]).excluded,{possible:1,other:1}));
test('variant and compression',()=>assert.equal(td.key({name:'rollout-2026-12-25T01-01-01-'+id(1)+'_'+id(2)+'.jsonl.zst'}),'codex:'+id(1)+'_'+id(2)));
test('unreadable files cannot match',async()=>{let a=f(1,'abc');a.slice=()=>{throw Error()};assert.deepEqual(await compare([a],[f(1,'abc')]),['unreadable']);await assert.rejects(td.snapshot(td.select([a])))});
test('invalid manifest',()=>{for(const m of ['{}','null','{"format":"ThreadDelta/1","entries":[{}]}','<div>'])assert.throws(()=>td.parse(m))});
test('cross-device 105 synthetic files',async()=>{
  const a=Array.from({length:105},(_,i)=>f(i,'private test content',i%2));
  const b=a.slice(1);b[0]=f(1,'private test content + more',true);
  const json=JSON.stringify(await td.snapshot(td.select(a)));
  assert(!json.includes('private')&&!json.includes('rollout'));
  const rows=await td.compare(td.parse(json),td.select(b));
  assert.equal(rows.filter(r=>r.status==='match').length,103);
  assert.equal(rows.filter(r=>r.status==='extended').length,1);
  assert.equal(rows.filter(r=>r.status==='missing').length,1);
});
test('multi-block extension and final-byte change',async()=>{
  const a=new Uint8Array(4194305);
  const x=f(1,a);
  assert.deepEqual(await compare([x],[new File([a,'new'],x.name)]),['extended']);
  a[4194304]=1;
  assert.deepEqual(await compare([x],[f(1,a)]),['changed']);
});
