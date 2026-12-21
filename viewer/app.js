(() => {
  "use strict";
  const $=id=>document.getElementById(id);
  const dataset=JSON.parse($("data").textContent);
  const {files,missions,summary}=dataset;
  const num=n=>n.toLocaleString("en-US");
  const pct=(x,d=1)=>(x*100).toFixed(d)+"%";
  const fixed=(x,d=2)=>Number(x).toFixed(d).replace(/^-0\.00$/,"0.00");
  const metric=(title,val,style="")=>'<div class="metric"><span>'+title+'</span><strong class="'+style+'">'+val+'</strong></div>';
  const labels={published:"Published units", units:"Divide by 3.6",still:"No motion",affine:"Fitted correction",recovered:"Recovered"};
  const cols=["published","units","still","affine","recovered"];
  let selected=43;
  let mode="eight";
  let holder=null;
  let row=0;
  let test=null;
  let loadId=0;
  const mapColor="#14373c", recoverColor="#007766", oldColor="#c04926";
  function view(){
    const tab=["evidence","inspect","method"].includes(location.hash.slice(1)) ? location.hash.slice(1) : "evidence";
    for(const node of document.querySelectorAll(".page"))node.hidden=node.id!==tab;
    for(const node of document.querySelectorAll("nav a")){
      if(node.dataset.tab===tab)node.setAttribute("aria-current","page");
      else node.removeAttribute("aria-current");
    }
    if(location.hash!=="#content")window.scrollTo(0,0);
  }
  window.addEventListener("hashchange",view);
  function bars(models) {
    const max=Math.max(...cols.map(k=>models[k]));
    return cols.map(k=>{
      const c=k==="published"?"original":k==="recovered"?"reconstructed":"";
      return '<div class="bar '+c+'"><div class="bar-title"><span>'+labels[k]+'</span><b>'+fixed(models[k])+'</b></div><div class="track"><i style="width:'+pct(models[k]/max,3)+'"></i></div></div>';
    }).join("");
  }
  function report(){
    mode=$("interval").value;
    const a=summary[mode];
    $("primary").textContent=pct(summary.eight.relative_gain.published);
    $("modelbars").innerHTML=bars(a.mse);
    $("cover").textContent=pct(a.coverage);
    $("fill").style.width=pct(a.coverage,3);
    $("count").textContent=num(a.scored)+" of "+num(a.eligible)+" eligible intervals could be reconstructed. "+num(a.eligible-a.scored)+" were omitted.";
    $("win").textContent=a.wins.affine+" / "+a.missions+" beat fitted";
    $("gap").textContent="Error fell "+pct(a.relative_gain.published)+" versus the published velocities and "+pct(a.relative_gain.affine)+" versus the per-mission fit. "+(mode==="dense"?"Gaps up to 0.32 s and a forward check were required.":mode==="loose"?"Gaps up to 0.60 s were allowed without a forward check.":"Connections must span at most 0.60 s and reproduce the archived samples.");
    $("fallback").textContent=mode==="eight"?"If omitted intervals are assigned zero motion, error across all eligible windows is "+fixed(dataset.full.fallback)+" versus "+fixed(dataset.full.published)+" m² for the published vectors.":"This comparison tests sensitivity to the rule or the interval. The eight-second primary test determined the decision.";
    renderRows();
  }
  function renderRows(){
    const up=$("sort").value;
    const data=missions.map(r=>{
      const a=r.tests[mode];
      return {mission:r.mission,day:r.day,n:a.n,cover:a.n/a.eligible,skill:a.skill,gain:1-a.mse.recovered/a.mse.published};
    }).sort((a,b)=>a[up]-b[up]||a.mission-b.mission);
    const rows=$("rows");
    rows.innerHTML=data.map(r=>'<button type="button" class="row" data-mission="'+r.mission+'" aria-pressed="'+(selected===r.mission)+'" aria-label="Mission '+r.mission+', October '+r.day+', coverage '+pct(r.cover)+', skill '+fixed(r.skill,3)+', '+r.n+' windows"><span>'+r.mission+'</span><span>'+r.day+'</span><span class="pct '+(r.cover<.7?'low':'')+'"><span class="track"><i style="width:'+pct(r.cover)+'"></i></span><em>'+pct(r.cover)+'</em></span><span>'+fixed(r.skill,3)+'</span><span>'+num(r.n)+'</span></button>').join("");
    detail();
  }
  function detail(){
    const r=missions.find(x=>x.mission===selected);
    const a=r.tests[mode];
    const change=1-a.mse.recovered/a.mse.affine;
    $("details").innerHTML='<p class="label">October '+r.day+' · '+r.rows+' trajectory rows</p><h2>Mission '+selected+'</h2><p class="note">'+num(a.n)+' of '+num(a.eligible)+' eligible windows · errors in m²</p><div class="bars">'+bars(a.mse)+'</div><hr>'+
      metric("Versus fitted correction",pct(Math.abs(change))+(change>=0?" lower":" higher"),change>=0?"c":"r")+
      metric("Recovered median error",fixed(a.median)+" m")+metric("90th percentile error",fixed(a.p90)+" m")+
      '<p class="note">'+num(r.joint)+' course readings matched the grid. '+(r.mission===43?"Long or inconsistent connections limit coverage here.":"This file was held out when the decoder was designed.")+'</p>'+
      '<p><a href="https://zenodo.org/records/7757991/files/mission_'+selected+'.nc?download=1" target="_blank" rel="noopener noreferrer">Get original mission file ↗</a></p>';
  }
  $("rows").addEventListener("click",event=>{
    const button=event.target.closest("[data-mission]");
    if(!button)return;
    selected=Number(button.dataset.mission);
    for(const el of $("rows").querySelectorAll("button"))el.setAttribute("aria-pressed",String(el===button));
    detail();
    if(window.matchMedia("(max-width:850px)").matches)$("details").scrollIntoView({block:"start"});
  });
  $("interval").addEventListener("change",report);
  $("sort").addEventListener("change",renderRows);

  const pt=(x,y)=>fixed(x,3)+","+fixed(y,3);
  const svg=(w,h,description,g)=>'<svg role="img" aria-label="'+description+'" viewBox="0 0 '+w+' '+h+'" xmlns="http://www.w3.org/2000/svg"><title>'+description+'</title>'+g+'</svg>';
  const path=(p,c,w,dash="")=>'<polyline points="'+p.map(a=>pt(...a)).join(" ")+'" stroke="'+c+'" stroke-width="'+w+'" '+(dash?'stroke-dasharray="'+dash+'" ':"")+'fill="none" stroke-linecap="round" stroke-linejoin="round"/>';
  const dot=(x,y,c,r=5,fill=c)=>'<circle cx="'+x+'" cy="'+y+'" r="'+r+'" fill="'+fill+'" stroke="'+c+'" stroke-width="2"/>';
  const txt=(x,y,s,align="middle",color="#506a70",size=14)=>'<text x="'+x+'" y="'+y+'" text-anchor="'+align+'" fill="'+color+'" font-size="'+size+'">'+s+'</text>';
  function showPath(frame) {
    const spread=[...frame.gps,...frame.raw,...frame.fixed];
    const X=spread.map(v=>v[0]),Y=spread.map(v=>v[1]);
    const cx=(Math.min(...X)+Math.max(...X))*.5,cy=(Math.min(...Y)+Math.max(...Y))*.5;
    const scale=Math.min(455/Math.max(.15,Math.max(...X)-Math.min(...X)),265/Math.max(.15,Math.max(...Y)-Math.min(...Y)));
    const at=([x,y])=>[275+(x-cx)*scale,164-(y-cy)*scale];
    const dist=105/scale, base=10**Math.floor(Math.log10(dist));
    const step=[1,2,5,10].map(v=>v*base).filter(x=>x<=dist).at(-1)||base;
    let g='<rect x="1" y="1" width="548" height="355" rx="12" fill="#f3f6f1"/>';
    const [ox,oy]=at([0,0]);
    const span=scale*step;
    for(let i=-Math.ceil(550/span);i<=Math.ceil(550/span);i++){
      const x=ox+i*span,y=oy+i*span;
      if(x>9&&x<541)g+=path([[x,10],[x,320]],i===0?"#a8bebb":"#dde6e1",1);
      if(y>9&&y<320)g+=path([[10,y],[540,y]],i===0?"#a8bebb":"#dde6e1",1);
    }
    g+=path([[19,338],[19+span,338]],mapColor,2)+txt(29+span,343,Number(step.toPrecision(3))+" m","start");
    g+=txt(532,343,"8 s","end");
    g+=path(frame.raw.map(at),oldColor,2.4,"7 5");
    g+=path(frame.gps.map(at),mapColor,5);
    g+=path(frame.fixed.map(at),recoverColor,2.8);
    g+=dot(...at(frame.raw.at(-1)),oldColor,4.2,"#fff");
    g+=dot(...at(frame.gps.at(-1)),mapColor,7,"#fff");
    g+=dot(...at(frame.fixed.at(-1)),recoverColor,3.8);
    g+=dot(ox,oy,mapColor,4.5,"#fff");
    g+=txt(ox,oy<48?oy+24:oy-12,"Start","middle",mapColor,14);
    return svg(550,357,"Shared origin and three eight-second displacement paths in metres",g);
  }
  function changeFrame() {
    const i=Number($("window").value);
    const frame=test.frames[i];
    $("prev").disabled=!frame||i===0;
    $("next").disabled=!frame||i>=test.frames.length-1;
    $("window").disabled=test.frames.length<=1;
    $("worst").disabled=!frame;
    if(!frame) {
      $("time").textContent="No complete interval";
      $("map").innerHTML='<p class="note">No eight-second interval meets the recovery criteria for this row. Try another trajectory.</p>';
      $("endpoints").textContent="Insufficient data";
      return;
    }
    $("map").innerHTML=showPath(frame);
    $("time").textContent=(i+1)+" / "+test.frames.length+"  ·  "+fixed(frame.start,1)+"–"+fixed(frame.last,1)+" s";
    $("endpoints").innerHTML=metric("Published convention",fixed(frame.before,3)+" m","r")+
        metric("Recovered",fixed(frame.after,3)+" m","c")+
        '<p class="note">'+(frame.after<frame.before?"Recovery was closer to the position endpoint on this interval.":"The published values were at least as close on this interval.")+'</p>';
  }
  function changeTrace(){
    row=Number($("trace").value);
    test=Drifter.inspect(holder?holder.read(row):Drifter.synthetic());
    $("aboutRow").innerHTML='<h3>Entire selected trace</h3>'+
      metric("Nonzero courses",num(test.joint))+
      metric("Usable intervals",num(test.frames.length)+" / "+num(test.eligible))+
      metric("Displacement skill",test.power>0?fixed(1-test.sse/test.power,3):"—")+
      metric("RMS distance error",test.frames.length?fixed(Math.sqrt(test.sse/test.frames.length),3)+" m":"—");
    $("window").max=Math.max(0,test.frames.length-1);
    $("window").value=0;
    $("csv").disabled=!test.knots.length;
    changeFrame();
  }
  function setFile(v) {
    holder=v;
    $("fileName").textContent=v?v.spec.name:"Synthetic example";
    $("status").textContent=v?"Verified against Zenodo and Dryad. "+v.spec.rows+" trajectory rows, "+num(v.spec.n)+" time steps each.":"Known motion with the suspected course conversion applied.";
    $("observation").textContent=v?"Local data · mission "+v.spec.mission:"Simulated data";
    $("trace").innerHTML=v?Array.from({length:v.spec.rows},(_,i)=>'<option value="'+i+'">Row '+i+'</option>').join(""):'<option value="0">Example</option>';
    $("trace").disabled=!v;
    $("trace").value="0";
    changeTrace();
  }
  async function choose(file) {
    if(!file)return;
    const id=++loadId;
    $("status").textContent="Verifying the selected file…";
    try {
      if(!files.some(r=>r.bytes===file.size))throw new Error("Choose one of the 32 original files listed below.");
      const v=await Drifter.identify(await file.arrayBuffer(),files);
      if(id===loadId)setFile(v);
    } catch(e) {
      if(id===loadId) {
        setFile(null);
        $("status").textContent="Example shown. "+e.message;
      }
    } finally { $("local").value=""; }
  }
  $("demo").addEventListener("click",()=>{loadId++;setFile(null)});
  $("local").addEventListener("change",e=>choose(e.target.files[0]));
  $("open").addEventListener("click",()=>$("local").click());
  $("drop").addEventListener("dragover",e=>{e.preventDefault();$("drop").classList.add("drag")});
  $("drop").addEventListener("dragleave",()=>$("drop").classList.remove("drag"));
  $("drop").addEventListener("drop",e=>{
    e.preventDefault();$("drop").classList.remove("drag"); choose(e.dataTransfer.files[0]);
  });
  window.addEventListener("dragover",e=>e.preventDefault());
  window.addEventListener("drop",e=>e.preventDefault());
  $("window").addEventListener("input",changeFrame);
  $("trace").addEventListener("change",changeTrace);
  for(const [name,dir] of [["next",1],["prev",-1]])$(name).addEventListener("click",()=>{
    $("window").value=Math.max(0,Math.min(test.frames.length-1,Number($("window").value)+dir));
    changeFrame();
  });
  $("worst").addEventListener("click",()=>{
    $("window").value=test.frames.reduce((best,d,i,a)=>d.after>a[best].after?i:best,0);
    changeFrame();
  });
  $("csv").addEventListener("click",()=>{
    const blob=new Blob([Drifter.csv(test,row)],{type:"text/csv;charset=utf-8"});
    const u=URL.createObjectURL(blob);
    const link=document.createElement("a");
    link.href=u;
    link.download="BuoyScope-"+(holder?"mission-"+holder.spec.mission+"-row-"+row:"synthetic")+".csv";
    document.body.append(link); link.click(); link.remove();
    setTimeout(()=>URL.revokeObjectURL(u),1500);
  });

  function compass(){
    const a=Number($("course").value)*.01;
    const x=3.6*Math.cos(a),y=3.6*Math.sin(a);
    const p=Drifter.bearing(x,y);
    const arrow=(dx,dy,color)=>{
      const h=243+dx*109,v=153-dy*109;
      return path([[243,153],[h,v]],color,4)+path([[h-14*dx+7*dy,v+14*dy+7*dx],[h,v],
        [h-14*dx-7*dy,v+14*dy-7*dx]],color,4);
    };
    let g="";
    for(const radius of [37,74,111])g+=dot(243,153,"#d4e4dd",radius,"none");
    for(let i=0;i<36;i++) {
      const t=i*Math.PI/18;
      const at=r=>[243+r*Math.cos(t),153+r*Math.sin(t)];
      g+=path([at(i%9===0?0:105),at(114)],"#abc5bd",1);
    }
    g+=txt(243,26,"N")+txt(381,159,"E")+txt(243,292,"S")+txt(105,159,"W");
    g+=arrow(x/3.6,y/3.6,oldColor)+arrow(p.u,p.v,recoverColor)+dot(243,153,mapColor,4);
    $("compass").innerHTML=svg(486,310,"Compass comparing the encoded and decoded directions",g);
    $("angle").textContent=fixed(a)+"°";
    $("vectors").innerHTML='<div class="vectors"><p>Encoded pair</p><strong class="raw">('+fixed(x,3)+", "+fixed(y,3)+')</strong><p>Recovered east and north</p><strong class="repaired">('+fixed(p.u,3)+", "+fixed(p.v,3)+') m/s</strong><p>Recovered true course</p><strong>'+fixed(p.a/100)+'°</strong></div>';
  }
  function vertex(){
    const u=Number($("phase").value)/100;
    const v=[247,54];
    const left=d=>[v[0]-103*d,v[1]+105*d];
    const right=d=>[v[0]+102*d,v[1]+68*d];
    let g=path([left(2.04),v,right(2.05)],"#86aa9c",2,"4 6");
    const a=left(u+1), b=left(u), c=right(1-u), d=right(2-u);
    g+=path([a,b],mapColor,3)+path([b,c],oldColor,2.4,"6 4")+path([c,d],mapColor,3);
    for(const p of [a,b,c,d])g+=dot(...p,mapColor,4,"#fff");
    g+=dot(...v,recoverColor,5.5)+txt(247,31,"Estimated turn","middle",recoverColor,15);
    g+=txt(a[0],a[1]+24,"A")+txt(b[0]-19,b[1],"B")+txt(c[0]+18,c[1]-4,"C")+txt(d[0],d[1]+23,"D");
    $("vertex").innerHTML=svg(490,300,"Four points on two straight segments meeting at an inferred turn",g);
    $("fraction").textContent=pct(u,0);
  }
  $("course").addEventListener("input",compass);
  $("phase").addEventListener("input",vertex);
  report();
  setFile(null);
  compass();
  vertex();
  view();
})();
