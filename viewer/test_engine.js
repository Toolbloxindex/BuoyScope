/* Independent numerical replay using only Node >= 20. No network. */
"use strict";
const path = require("node:path");
const fs = require("node:fs");
const assert = require("node:assert/strict");
const D=require("./engine.js");
const files=require("./files.json");
const trial=require("../vectors/confirmation.json");
const close=(a,b,tol=2e-6)=>assert.ok(Number.isFinite(a) && Math.abs(a-b)<tol,"mismatch "+a+" vs "+b);

async function main(){
  const q=D.inspect(D.synthetic());
  assert.equal(q.frames.length,10);
  assert(q.sse<.001*q.rawSse);
  for(let i=0;i<=36000;i++) {
    const a=i/100,s=1+(i%999);
    const p=D.bearing(s*.01*Math.cos(a),s*.01*Math.sin(a));
    assert.equal(p.a+0,i);
    assert.equal(p.s,s);
    close(p.u,s*Math.sin(a*Math.PI/180)/360,1e-12);
    close(p.v,s*Math.cos(a*Math.PI/180)/360,1e-12);
  }
  assert.equal(D.bearing(1/3,0),null);
  const fake=new ArrayBuffer(99);
  await assert.rejects(D.identify(fake,files), /File size/);
  await assert.rejects(D.identify(fake,[{bytes:99,sha256:"wrong"}]), /SHA-256/);
  console.log("Synthetic motion, every course, both components and both hash guards passed.");
  if(!process.argv[2])return;
  const records=[];
  let count=0;
  for(const entry of files) {
    const bytes=fs.readFileSync(path.join(process.argv[2],entry.name));
    const input=await D.identify(bytes.buffer.slice(bytes.byteOffset,bytes.byteOffset+bytes.byteLength),files);
    assert.equal(input.spec.mission,entry.mission);
    const trialRow=trial.missions.find(r=>r.mission===entry.mission);
    let joint=0,n=0,eligible=0,raw=0,corrected=0,power=0,edge=0;
    for(let row=0; row<entry.rows; row++) {
      const result=D.inspect(input.read(row));
      const data=D.csv(result,row);
      assert.equal(data.trim().split(/\r?\n/).length,1+result.knots.length);
      assert(!/NaN|Infinity|undefined/.test(data));
      n+=result.frames.length;
      eligible+=result.eligible;
      joint+=result.joint;
      edge+=result.tied;
      raw+=result.rawSse;corrected+=result.sse;power+=result.power;
      count++;
    }
    const metrics={mission:entry.mission,rows:entry.rows,n,eligible,joint,edge,raw:raw/n,mse:corrected/n,skill:1-corrected/power};
    if(trialRow) {
      const e=trialRow.tests.eight;
      assert.equal(n,e.n);
      assert.equal(eligible,e.eligible);
      assert.equal(joint,trialRow.counts.joint);
      assert.equal(edge,trialRow.counts.faithful_edges);
      close(raw/n,e.model.published.mse);
      close(corrected/n,e.model.recovered.mse);
      close(1-corrected/power,e.model.recovered.skill);
    }
    records.push(metrics);
    console.log("checked",entry.mission,n,eligible,joint,edge);
  }
  if(process.argv[3])fs.writeFileSync(process.argv[3],JSON.stringify(records,null,2)+"\n",{flag:"wx"});
  console.log("Verified",count,"rows in",records.length,"files including",trial.missions.length,"confirmation missions.");
}

main().catch(e=>{console.error(e);process.exitCode=1;});
