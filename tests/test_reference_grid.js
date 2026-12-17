// Optional regression probe. Run with Node, no packages or network.
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const source=fs.readFileSync(require('node:path').join(__dirname,'../tools/reference_grid.html'),'utf8');
const script=source.split('<script>')[1].split('</script>')[0];
const el=()=>({style:{},checked:true,files:[],getBoundingClientRect:()=>({left:10,top:15,width:500,height:400}),
  removeAttribute(k){delete this[k]},async decode(){if(this.src.bad)throw Error();this.naturalWidth=this.src.w;this.naturalHeight=this.src.h}});
const views=[0,1].map(()=>{const map={};return {querySelector:k=>map[k]??=el()}});
const ids={},classes=new Set(),doc={querySelectorAll:()=>views,getElementById:k=>ids[k]??=el(),
  body:{classList:{toggle:(k,on)=>on?classes.add(k):classes.delete(k)}}};
const ctx={document:doc,URL:{createObjectURL:f=>f,revokeObjectURL:()=>{}}};
vm.runInNewContext(script,ctx);
const p=ctx.point,d=ctx.difference;
assert.equal(p(0,0,500,400).col,1);
assert.equal(p(50,40,500,400).row,2);
assert.equal(p(499.99,399.99,500,400).col,10);
for(const xy of [[-1,2],[500,0],[0,400],[NaN,6]])assert.equal(p(...xy,500,400),null);
const a=p(300,240,1000,800),b=p(280,272,1000,800);
const eq=(a,b)=>assert.ok(a.every((n,i)=>Math.abs(n-b[i])<1e-8));
eq(d(a,b,1000,800,1000,800),[-2,4,-20,32]);
eq(d(b,a,1000,800,500,400),[2,-4,10,-16]);
assert.equal(d(a,b,1000,800,1024,1024),null);
assert.equal(d(a,null,1000,800,1000,800),null);
async function load(i,w,h,bad=false){
  const f=views[i].querySelector('input');
  f.files=[{type:'image/png',size:500,w,h,bad}];await f.onchange();
}
(async()=>{
  await load(0,1000,800);await load(1,500,400);
  const click=(i,x,y)=>views[i].querySelector('img').onclick({clientX:x+10,clientY:y+15});
  click(0,150,120);click(1,140,136);
  const old=ids.delta.textContent;
  assert.ok(old.includes('-10.00 px')&&old.includes('16.00 px'));
  for(const k of ['grid','mono','marks']){ids[k].checked=false;ids[k].onchange()}
  assert.deepEqual([...classes],['clean']);assert.equal(ids.delta.textContent,old);
  ids.reset.onclick();assert.equal(ids.delta.textContent,'');
  await load(1,500,500);assert.ok(ids.delta.textContent.includes('пропорции'));
  await load(1,500,500,true);assert.equal(ids.delta.textContent,'');
  assert.ok(views[1].querySelector('output').textContent.includes('Не удалось'));
  console.log('Grid math and simulated UI passed');
})().catch(err=>{console.error(err);process.exitCode=1});
