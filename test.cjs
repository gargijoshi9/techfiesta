const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm')
const app={}
const ctx={structuredClone,document:{getElementById:()=>app,querySelectorAll:()=>[]},assert}
vm.runInNewContext(fs.readFileSync(__dirname+'/index.html','utf8').split('<script>')[1].split('</script>')[0]+`
for(let c=0;c<=12;c++){
 const a=replay(c)
 assert.equal(new Set(a.map(x=>x.id)).size,12)
 assert(a.every(x=>x.b<=c))
}
for(const [c,w,m] of [[0,3,19.2],[Infinity,15,6.6],[2,9,11.4]]){
 let a=replay(c)
 assert.equal(a.findIndex(x=>x.id===2)*3,w)
 assert.equal(a.reduce((s,x,i)=>s+(x.pos?3*i:0),0)/5,m)
}
read(false);read(false);assert.equal(q[1].b,2);read(true);assert.equal(events.length,3)
while(q.length) read(false)
reset();page(1);assert($('app').innerHTML.includes('9 min'))
`,ctx)
console.log('Queue checks passed')
