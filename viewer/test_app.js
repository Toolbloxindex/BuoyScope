/* Node logic tests against the exact embedded page. No browser, network or rendering. */
"use strict";
const vm = require("node:vm");
const fs = require("node:fs");
const path=require("node:path");
const assert=require("node:assert/strict");
const {webcrypto}=require("node:crypto");
const page=fs.readFileSync(path.join(__dirname,"..","BuoyScope.html"),"utf8");
const inventory=JSON.parse(page.match(/<script id="data"[^>]*>([\s\S]*?)<\/script>/)[1]);
const nodes={};
const events={};
let download=null;
let count=0;
function element(id){
  const handlers={};
  return {id,handlers,dataset:{},hidden:false,disabled:false,style:{},value:0,attributes:{},
    classList:{add(){},remove(){}},setAttribute(k,v){this.attributes[k]=v},removeAttribute(k){delete this.attributes[k]},
    addEventListener(k,f){handlers[k]=f},
    emit(k,e={}){assert.equal(typeof handlers[k],"function",id+" "+k);return handlers[k](e)},
    click(){if(this.download)download=this.download;else return this.emit("click")},
    scrollIntoView(){},querySelectorAll(){return []},remove(){},closest(){return this}};
}
for(const m of page.matchAll(/[\s]id="([a-zA-Z0-9_-]+)"/g)){
  assert(!nodes[m[1]],"duplicate "+m[1]); nodes[m[1]]=element(m[1]);
}
const ids=["evidence","inspect","method"];
const links=ids.map(t=>{const el=element(t);el.dataset.tab=t;return el});
const document={getElementById(id){assert(nodes[id],"missing "+id);return nodes[id]},
  querySelectorAll:q=>q===".page"?ids.map(k=>nodes[k]):links,
  createElement:()=>element("link"),body:{append(){}}};
for(const m of page.matchAll(/<label for="(\w+)"/g))assert(nodes[m[1]]);
nodes.data.textContent=JSON.stringify(inventory);
nodes.interval.value="eight";nodes.sort.value="mission";nodes.course.value="25240";nodes.phase.value="34";
const sandbox={crypto:webcrypto,Blob,URL,document,location:{hash:""},console,
  setTimeout:f=>f(),scrollTo(){},matchMedia:()=>({matches:false}),addEventListener:(k,fn)=>events[k]=fn};
sandbox.window=sandbox;
const context=vm.createContext(sandbox);
assert.match(page,/connect-src 'none'/);
const code=Array.from(page.matchAll(/<script>([\s\S]*?)<\/script>/g),m=>m[1]);
assert.equal(code.length,2);
for(const s of code) {
  assert(!/fetch\s*\(|XMLHttpRequest|sendBeacon|WebSocket|localStorage|indexedDB|document.cookie|eval\s*\(/.test(s));
  vm.runInContext(s,context,{timeout:5000});
}
function healthy(){
  for(const node of Object.values(nodes)) {
    if(node.id==="data")continue;
    for(const text of [node.innerHTML,node.textContent]) if(text!=null)
      assert(!/NaN|Infinity|undefined|<script\b/.test(text),node.id+" "+text.slice(0,200));
  }
  count++;
}

async function main(){
  assert.equal(nodes.primary.textContent,"82.0%");
  assert.equal(nodes.cover.textContent,"92.7%");
  assert.match(nodes.details.innerHTML,/Mission 43/);
  assert.match(nodes.count.textContent,/16,994/);
  for(const id of ids) {
    sandbox.location.hash="#"+id;events.hashchange();
    assert.deepEqual(ids.map(k=>nodes[k].hidden),ids.map(k=>k!==id));
    assert.equal(links.filter(k=>k.attributes["aria-current"]==="page").length,1);
  }
  for(const mode of Object.keys(inventory.summary)){
    nodes.interval.value=mode;nodes.interval.emit("change");
    assert.equal((nodes.rows.innerHTML.match(/data-mission=/g)||[]).length,18);
    for(const key of ["mission","cover","skill","gain"]){
      nodes.sort.value=key;nodes.sort.emit("change");
      for(const row of inventory.missions) {
        const el=element("choice");el.dataset.mission=String(row.mission);
        nodes.rows.emit("click",{target:el});
        assert(nodes.details.innerHTML.includes("Mission "+row.mission));
        assert(nodes.details.innerHTML.includes(row.tests[mode].mse.recovered.toFixed(2)));
        healthy();
      }
    }
  }
  for(const i of [0,1,8999,9000,18000,27000,35999,36000]) {
    nodes.course.value=i;nodes.course.emit("input");healthy();
    assert(nodes.vectors.innerHTML.includes((i/100).toFixed(2)+"°"));
  }
  for(const i of [5,34,50,95]) {nodes.phase.value=i;nodes.phase.emit("input");healthy()}
  assert.equal(Number(nodes.window.max),9);
  nodes.next.click();assert.equal(Number(nodes.window.value),1);
  nodes.prev.click();assert.equal(Number(nodes.window.value),0);
  nodes.worst.click();healthy();
  nodes.csv.click();assert.equal(download,"BuoyScope-synthetic.csv");
  const file=async b=>nodes.local.emit("change",{target:{files:[{size:b.byteLength,arrayBuffer:async()=>b.buffer.slice(b.byteOffset,b.byteOffset+b.byteLength)}]}});
  await file(new Uint8Array(100));assert.match(nodes.status.textContent,/Example shown/);
  if(process.argv[2]) {
    for(const m of [1,10,34,41,43]){
      const raw=fs.readFileSync(path.join(process.argv[2],"mission_"+m+".nc"));
      await file(raw);
      assert.equal(nodes.fileName.textContent,"mission_"+m+".nc");
      const entry=inventory.files.find(r=>r.mission===m);
      for(let j=0;j<entry.rows;j++){
        nodes.trace.value=j;nodes.trace.emit("change");healthy();
        if(!nodes.worst.disabled) {
          nodes.worst.click();healthy();
          nodes.window.value=nodes.window.max;nodes.window.emit("input");healthy();
        }
        if(!nodes.csv.disabled){
          nodes.csv.click();assert.equal(download,"BuoyScope-mission-"+m+"-row-"+j+".csv");
        }
      }
      raw[raw.length-1]^=1;
      await file(raw);assert.match(nodes.status.textContent,/SHA-256 differs/);
    }
    nodes.demo.click();healthy();
  }
  console.log("Passed",count,"logic states, 5 comparisons, 18 deployments and 4 sorts. Rendering was not exercised.");
}
main().catch(e=>{console.error(e);process.exitCode=1;});
