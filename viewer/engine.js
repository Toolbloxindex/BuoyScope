/* BuoyScope • offline, independent JavaScript implementation. No file data outside this page. */
const Drifter = (() => {
  "use strict";
  const PI = Math.PI;
  const hyp = Math.hypot;
  const round = Math.round;
  const DEG = PI / 180;
  const GAP = .60;
  const FWD = 1e-7;
  const strides = 96;
  const R = 6378137, e2 = 6.6943799901413165e-3;
  const mid = DEG * 36.178039;
  const curvature = 1 - e2 * Math.sin(mid) ** 2;
  const eastScale = R * Math.cos(mid) * DEG / Math.sqrt(curvature);
  const northScale = R * (1 - e2) * DEG / curvature ** 1.5;

  function normalize(t, e, n, x, y) {
    for(let i=0; i<t.length; i++) {
      if(!Number.isFinite(t[i]) || (i && Math.abs(t[i]-t[i-1]-1/12)>2e-6))
        throw new Error("Unrecognized time grid.");
      if(!(hyp(e[i], n[i])<100)) e[i]=n[i]=NaN;
      if(!(Math.abs(x[i])<1e4 && Math.abs(y[i])<1e4)) x[i]=y[i]=NaN;
    }
    return {t,e,n,x,y};
  }

  async function identify(bytes, files) {
    const matches=files.filter(f=>f.bytes===bytes.byteLength);
    if(!matches.length) throw new Error("File size differs from the 32 supported public files.");
    if(!globalThis.crypto?.subtle)
      throw new Error("This environment cannot verify the file. Use the Python reader.");
    const digest=new Uint8Array(await globalThis.crypto.subtle.digest("SHA-256",bytes));
    const hash=Array.from(digest, u=>u.toString(16).padStart(2,"0")).join("");
    const spec=matches.find(f=>f.sha256===hash);
    if(!spec) throw new Error("SHA-256 differs from the approved archives. No fields were read.");
    const view=new DataView(bytes);
    return Object.freeze({spec,read(row) {
      if(!Number.isInteger(row) || row<0 || row>=spec.rows) throw new RangeError("Invalid trace index.");
      function vector(name) {
        const start=spec.offsets[name]+(name==="time" ? 0 : row*spec.n*8);
        const a=new Float64Array(spec.n);
        for(let i=0;i<spec.n;i++) a[i]=view.getFloat64(start+8*i,true);
        return a;
      }
      const t=vector("time"), o=t[0], x=vector("longitude"), y=vector("latitude");
      for(let i=0;i<t.length;i++) {
        t[i]-=o;
        x[i]=(x[i]+75.749672)*eastScale;
        y[i]=(y[i]-36.178039)*northScale;
      }
      return normalize(t,vector("velocity_ew"),vector("velocity_ns"),x,y);
    }});
  }

  // Enumerate possible wraps instead of using the sorted table in Python.
  function bearing(x,y) {
    const mag=hyp(x,y);
    if(mag<1e-10) return {a:-1,s:0,u:0,v:0,x:0,y:0};
    const s=round(mag*100);
    if(s<=0 || Math.abs(mag-s/100)>=1e-8) return null;
    const theta=Math.atan2(y,x);
    let a=-1;
    for(let k=0;k<=57;k++) {
      const q=theta+2*PI*k;
      const j=round(q*100);
      if(j>=0 && j<=36000 && Math.abs(j/100-q)<1e-8) {
        if(a>=0) throw new Error("Ambiguous course.");
        a=j;
      }
    }
    if(a<0) return null;
    const rad=a*.01*DEG;
    const out={a,s,u:s*Math.sin(rad)/360,v:s*Math.cos(rad)/360,
      x:s*Math.cos(a/100)/100,y:s*Math.sin(a/100)/100};
    if(hyp(out.x-x,out.y-y)>1.001e-8*(1+mag)) throw new Error("Re-encoding mismatch.");
    return out;
  }

  function solve(t,e,n) {
    const knots=[];
    let available=0, joint=0, transitions=0, tied=0;
    for(let i=0;i<t.length;i++) {
      if(Number.isFinite(e[i])) available++;
      if(i+3>=t.length) continue;
      const l=t[i+1]-t[i], b=t[i+2]-t[i+1], r=t[i+3]-t[i+2];
      const p=(e[i+1]-e[i])/l, q=(n[i+1]-n[i])/l;
      const f=(e[i+3]-e[i+2])/r, g=(n[i+3]-n[i+2])/r;
      const a=p-f, c=q-g;
      const u=(e[i+2]-e[i+1])/b-f, v=(n[i+2]-n[i+1])/b-g;
      const den=a*a+c*c;
      if(!(den>1e-6))continue;
      const alpha=(a*u+c*v)/den;
      if(!(alpha>1e-7 && alpha<1-1e-7 && Math.abs(a*v-c*u)/den<1e-9)) continue;
      transitions++;
      const h=b*alpha;
      const out=bearing(e[i+1]+p*h,n[i+1]+q*h);
      if(!out)continue;
      out.t=t[i+1]+h;
      out.left=i+1;
      out.edge=false;
      out.miss=NaN;
      if(out.s)joint++;
      const prev=knots.at(-1);
      if(prev) {
        const delta=out.t-prev.t;
        if(delta<=0) throw new Error("Timestamps out of order.");
        let worst=0;
        for(let j=prev.left+1;j<=out.left;j++) {
          const w=(t[j]-prev.t)/delta;
          const deviation=hyp(e[j]-(prev.x+(out.x-prev.x)*w),n[j]-(prev.y+(out.y-prev.y)*w));
          worst=Number.isFinite(deviation) ? Math.max(worst,deviation) : Infinity;
        }
        prev.miss=worst;
        prev.edge=delta<=GAP && worst<=FWD;
        if(prev.edge)tied++;
      }
      knots.push(out);
    }
    return {knots,available,joint,transitions,tied};
  }

  // Integrate over each subinterval. A gap aborts the complete assessment window.
  function paths(src,knots,start,k0) {
    const {t,e,n,x,y}=src;
    const raw=[[0,0]],fixed=[[0,0]],gps=[[0,0]];
    let a=0,b=0,c=0,d=0,k=k0;
    for(let j=start;j<start+strides;j++) {
      const end=t[j+1];
      let p=t[j];
      a+=(end-p)*(e[j]+e[j+1])*.5;
      b+=(end-p)*(n[j]+n[j+1])*.5;
      while(p<end) {
        const u=knots[k],v=knots[k+1];
        if(!u || !v || !u.edge || p<u.t) return null;
        const stop=Math.min(end,v.t);
        const w=((p-u.t)+(stop-u.t))/(2*(v.t-u.t));
        c+=(stop-p)*(u.u+w*(v.u-u.u));
        d+=(stop-p)*(u.v+w*(v.v-u.v));
        p=stop;
        if(p===v.t)k++;
      }
      raw.push([a,b]);
      fixed.push([c,d]);
      gps.push([x[j+1]-x[start],y[j+1]-y[start]]);
    }
    const [dx,dy]=gps.at(-1);
    return {raw,fixed,gps,start:t[start],last:t[start+strides],
      before:hyp(a-dx,b-dy),after:hyp(c-dx,d-dy)};
  }

  function inspect(src) {
    const {t,e,n,x}=src;
    const solution=solve(t,e,n);
    const ks=solution.knots;
    let eligible=0, index=0, sse=0, rawSse=0, power=0;
    const frames=[];
    for(let i=0;i+strides<t.length;i+=strides) {
      let valid=true;
      for(let k=i;k<=i+strides;k++) if(!Number.isFinite(e[k]) || !Number.isFinite(x[k])) {valid=false;break}
      if(!valid)continue;
      eligible++;
      while(index+1<ks.length && ks[index+1].t<=t[i])index++;
      const path=paths(src,ks,i,index);
      if(!path)continue;
      sse+=path.after**2;
      rawSse+=path.before**2;
      power+=hyp(...path.gps.at(-1))**2;
      frames.push(path);
    }
    return {...solution,eligible,frames,sse,rawSse,power};
  }
  function synthetic() {
    // Smooth analytic test motion quantized before the erroneous transformation.
    const n=96*12+1;
    const t=new Float64Array(n), e=new Float64Array(n), v=new Float64Array(n);
    const x=new Float64Array(n), y=new Float64Array(n);
    const u=new Float64Array(n), w=new Float64Array(n);
    function make(time) {
      const a=round((227+46*Math.sin(.28*time)+22*Math.sin(1.05*time))*100)/100;
      const s=round((2.3+1.25*Math.cos(.89*time)+.45*Math.sin(.21*time))*100)/100;
      return [s*Math.cos(a),s*Math.sin(a),s*Math.sin(a*DEG)/3.6,s*Math.cos(a*DEG)/3.6];
    }
    for(let i=0;i<n;i++) {
      t[i]=i/12;
      const left=Math.floor((t[i]-.035)*4)*.25+.035;
      const A=make(left),B=make(left+.25);
      const mix=j=>A[j]+(B[j]-A[j])*(t[i]-left)*4;
      e[i]=mix(0);v[i]=mix(1);u[i]=mix(2);w[i]=mix(3);
      if(i) {
        x[i]=x[i-1]+(u[i]+u[i-1])/24;
        y[i]=y[i-1]+(w[i]+w[i-1])/24;
      }
    }
    return normalize(t,e,v,x,y);
  }

  function csv(solution, row) {
    const lines=["row_0based,time_s,course_deg,speed_kmh,east_ms,north_ms,use_to_next,gap_s,max_residual"];
    solution.knots.forEach((v,i,table)=>{
      const next=table[i+1];
      lines.push([row,v.t.toFixed(9),v.a<0?"":(v.a/100).toFixed(2),(v.s/100).toFixed(2),
        v.u.toFixed(10),v.v.toFixed(10),+v.edge,next?(next.t-v.t).toFixed(9):"",
        Number.isFinite(v.miss)?v.miss.toExponential(6):""].join(","));
    });
    return lines.join("\r\n")+"\r\n";
  }

  return Object.freeze({identify,bearing,solve,inspect,synthetic,csv});
})();
if(typeof module!=="undefined" && module.exports)module.exports=Drifter;
