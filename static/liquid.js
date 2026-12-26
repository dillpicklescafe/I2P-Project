// A procedural studio reflection map shared by the drop and its smaller beads.
// Each texel represents one surface normal. Recompute the normals, not the
// environment, as the liquid turns. This works without a WebGL context.
window.LockInMetal = (() => {
  const {sqrt, sin, cos, exp} = Math;
  const N = 512;
  let studio, bead;
  function lights() {
    const surface = document.createElement("canvas");
    surface.width = surface.height = N;
    const ctx = surface.getContext("2d");
    const image = ctx.createImageData(N,N);
    const pixels = new Uint32Array(image.data.buffer);
    const band = x => exp(-x*x);
    for (let j=0; j<N; j++) for (let i=0; i<N; i++) {
      const x = (i+.5)*2/N-1, y = (j+.5)*2/N-1;
      const radius = x*x+y*y;
      if (radius>1) continue;
      const z = sqrt(1-radius);
      // View ray reflected off a unit sphere in camera space.
      const a=2*x*z, b=2*y*z, c=2*z*z-1;
      const horizon=b+.18*a+.17*sin(a*3+c*2);
      const edge = (1-z)**3;
      const ceiling = band((horizon+.56)/.35);
      const strip = band((a+.54*c+.2*b)/.075);
      const rim = band((a-.76+.19*b)/.14);
      const sheet = band((horizon+.18)/.036);
      const key = 235*ceiling*(.72-.34*a) + 242*strip*ceiling + 170*rim*ceiling +
        210*sheet + 237*band((b-.86+.1*a)/.062) + 184*edge + 73*band((a-.9)/.06);
      const violet=band((horizon-.44)/.29)+.4*band((c+.51)/.21);
      const pink=band((a-.7*c+.37)/.19)*band((b-.44)/.35);
      const blue=band((a+.84)/.18)+band((b+.9)/.2)+.32*edge;
      const k=(j*N+i)*4;
      image.data[k]=6+key*.94+103*violet+102*pink+36*blue;
      image.data[k+1]=7+key+73*violet+67*pink+125*blue;
      image.data[k+2]=22+key*1.08+172*violet+111*pink+230*blue;
      image.data[k+3]=255;
    }
    ctx.putImageData(image,0,0);
    studio = pixels;
    bead = document.createElement("canvas");
    bead.width=bead.height=64;
    bead.getContext("2d").drawImage(surface,0,0,64,64);
  }

  // The same outlines guide the particles and cut the final polished face.
  const outline = [
    "M0 0H43V131H147V170H0Z",
    "M188 0H306L328 22V148L306 170H188L166 148V22Z M209 39V131H285V39Z",
    "M372 0H512V39H393V131H512V170H372L350 148V22Z",
    "M534 0H577V65H601L661 0H716L638 83L718 170H661L601 105H577V170H534Z",
    "M735 0H778V170H735Z",
    "M803 0H845L957 109V0H1000V170H958L846 61V170H803Z"
  ].join(" ");

  function wordmark(low) {
    const mask=document.createElement("canvas");
    mask.width=1000;
    mask.height=170;
    const ctx=mask.getContext("2d");
    const path=new Path2D(outline);
    ctx.fill(path,"evenodd");
    const data=ctx.getImageData(0,0,1000,170).data;
    const points=[];
    const step=low ? 15 : 11;
    for(let y=3;y<170;y+=step) for(let x=3;x<1000;x+=step) {
      if(data[(y*1000+x)*4+3]) points.push([x,y]);
    }
    return {path,points};
  }

  function chrome(ctx,path,t) {
    ctx.save();
    ctx.translate(0,4);
    ctx.fillStyle="#454e78";
    ctx.fill(path,"evenodd");
    ctx.restore();
    const horizon=67+7*sin(t*5);
    const silver=ctx.createLinearGradient(0,0,0,170);
    for(const [at,color] of [[0,"#fff"],[.09,"#ecf4ff"],[.33,"#c1c6df"],[horizon/170,"#fafaff"],
      [(horizon+2)/170,"#171c39"],[.55,"#272f56"],[.73,"#6479ac"],[.92,"#d4edff"],[1,"#faf6ff"]]) {
      silver.addColorStop(at,color);
    }
    ctx.fillStyle=silver;
    ctx.fill(path,"evenodd");
    ctx.save();
    ctx.clip(path,"evenodd");
    const x=(t-3.25)*1040;
    const reflection=ctx.createLinearGradient(x-190,0,x+90,90);
    for(const [at,color] of [[0,"#9092ff00"],[.32,"#b0baff55"],[.5,"#ffffffd9"],[.57,"#ddeeff55"],[1,"#bdb0ff00"]])
      reflection.addColorStop(at,color);
    ctx.fillStyle=reflection;
    ctx.fillRect(0,0,1000,170);
    ctx.lineWidth=7;
    ctx.strokeStyle="#12183655";
    ctx.stroke(path);
    ctx.translate(0,2);
    ctx.strokeStyle="#fff9";
    ctx.lineWidth=3;
    ctx.stroke(path);
    ctx.restore();
    ctx.strokeStyle="#e4edff";
    ctx.lineWidth=1.5;
    ctx.stroke(path);
  }

  function start(canvas) {
    if (!studio) lights();
    const low = innerWidth<600 || navigator.hardwareConcurrency<=4;
    const stage = canvas.getContext("2d");
    const metal = document.createElement("canvas");
    const h=metal.height = low ? 270 : 430;
    const w=metal.width = Math.ceil(h*.85);
    const ctx=metal.getContext("2d");
    const rgba=ctx.createImageData(w,h);
    const pixels=new Uint32Array(rgba.data.buffer);
    const ease=(t,a,b)=>{
      const v=Math.max(0,Math.min(1,(t-a)/(b-a)));
      return v*v*(3-2*v);
    };

    function surface(t,flat) {
      pixels.fill(0);
      const turn=t*2.45, angle=.28*sin(turn)+t*.25;
      const cs=cos(angle), sn=sin(angle);
      // Revolved, tapered profile with two travelling waves. Changing the
      // width and centerline together models the slightly asymmetric tip.
      function section(v) {
        const y=2*v-1;
        const bulge=.265*sqrt(Math.max(0,1-y*y))*(1+.91*y*(1-flat));
        const axis=.019*sin(turn+v*3)*(1-v)**2;
        const ripple=.014*sin(10*v+turn)+.007*cos(17*v-turn);
        return [w*.5+h*axis,h*bulge*(1+ripple)];
      }
      for(let j=0;j<h;j++) {
        const v=(j+.5)/h;
        const [center,r]=section(v);
        const [x2,r2]=section(v+1/h);
        const l=Math.ceil(center-r), right=Math.floor(center+r);
        for(let i=l;i<=right;i++) {
          const dx=(i-center)/r;
          const nz=sqrt(Math.max(0,1-dx*dx));
          const nx=dx+.11*nz*sin(v*9+turn);
          const ny=(r-r2)+(center-x2)*dx+.087*nz*cos(v*12-turn+dx*3);
          const k=(N/2-1.5)/sqrt(nx*nx+ny*ny+nz*nz);
          const u=(N/2+(nx*cs-ny*sn)*k)|0;
          const y=(N/2+(ny*cs+nx*sn)*k)|0;
          pixels[j*w+i]=studio[y*N+u];
        }
      }
      ctx.putImageData(rgba,0,0);
    }
    const {path,points}=wordmark(low);
    // Map the 1000-unit lettering to the available stage, keeping its aspect ratio.
    let width,height,span;
    function resize() {
      const rect=canvas.getBoundingClientRect();
      const ratio=Math.min(devicePixelRatio,1.5,(low?900:1500)/Math.max(rect.width,rect.height));
      width=canvas.width=Math.round(rect.width*ratio);
      height=canvas.height=Math.round(rect.height*ratio);
      span=Math.min(width*.85,height*1.64);
    }
    let viewWidth=canvas.clientWidth,viewHeight=canvas.clientHeight;
    resize();
    const particles=points.map(([x,y],i)=>{
      const q=i*.41421356%1, a=i*2.399963;
      return {x:x-500,y:y-85,dx:cos(a)*(.12+.44*q),dy:sin(a)*(.1+.27*q),
        delay:(i*.357%1)*.37, r:1.5+5*(i*.73205%1)**4};
    });

    // Momentum spreads the contact patch quickly, then surface tension draws it back.
    const spread=age=>238*(1-exp(-5*age))*(1-.18*ease(age,.52,1.25));
    const rim=[[-1,.74],[-.84,.28],[-.69,1],[-.47,.4],[-.24,.65],
      [.04,.25],[.18,.43],[.36,.9],[.57,.35],[.78,.6],[1,.85]];
    function splash(age) {
      const radius=spread(age);
      const lift=64*ease(age,.04,.27)*(1-ease(age,.27,.78));
      const depth=radius*.115;
      const silver=stage.createLinearGradient(0,-lift-1,0,depth+2);
      ["#ffffff","#9fb4ed","#29334e","#8a9dc7","#f2ffff","#4a5289","#161935","#becbff"]
        .forEach((c,i)=>silver.addColorStop(i/7,c));
      stage.save();
      stage.globalAlpha=ease(age,0,.045)*(1-ease(age,.79,1.44));
      const wave=420*(1-exp(-2.9*age));
      stage.beginPath();
      stage.ellipse(0,0,wave,wave*.14,0,0,Math.PI*2);
      stage.strokeStyle=silver;
      stage.lineWidth=3;
      stage.stroke();
      stage.fillStyle=silver;
      stage.strokeStyle="#dbedffcc";
      stage.lineWidth=1.4;
      stage.beginPath();
      stage.moveTo(-radius,depth*.2);
      // A continuous curved sheet hangs between the thicker tips.
      for(let i=0;i<rim.length;i++) {
        const [u,peak]=rim[i];
        const x=u*(radius+lift*.28), y=-lift*peak;
        const next=rim[i+1];
        const edge=next ? (u+next[0])*.5*radius : radius;
        const trough=next ? -depth*.46-lift*Math.min(peak,next[1])*.51 : depth*.2;
        const lip=radius*(.038+.025*peak);
        stage.bezierCurveTo(x-lip,y*.64,x-lip,y,x,y);
        stage.bezierCurveTo(x+lip,y,x+lip*.4,trough,edge,trough);
      }
      stage.bezierCurveTo(radius,depth*1.4,-radius,depth*1.4,-radius,0);
      stage.fill();
      stage.stroke();
      stage.beginPath();
      stage.ellipse(0,0,radius,depth*.67,0,0,Math.PI*2);
      stage.fill();
      stage.stroke();
      stage.restore();

      // Release a few beads from the moving rim. Drag slows lateral travel,
      // while gravity returns them to the film at different times.
      for(const i of [0,2,4,7,9,10]) {
        const [u,peak]=rim[i];
        const release=.15+.11*(i*.618%1);
        const flight=.43+.31*(i*.414%1);
        const f=(age-release)/flight;
        if(f<=0 || f>=1) continue;
        const heightAtRelease=64*ease(release,.04,.27);
        const x=u*(spread(release)+heightAtRelease*.28+(92+86*(i*.732%1))*(1-exp(-2*f)));
        const launch=heightAtRelease*peak;
        const y=-launch*(1-f)-550*flight*flight*f*(1-f);
        const radius=(3+8*(i*.353%1))*ease(f,0,.08)*(1-ease(f,.89,1));
        stage.drawImage(bead,x-radius,y-radius,2*radius,2*radius);
      }
    }

    return function draw(t) {
      if(canvas.clientWidth!==viewWidth || canvas.clientHeight!==viewHeight) {
        viewWidth=canvas.clientWidth;
        viewHeight=canvas.clientHeight;
        resize();
      }
      stage.clearRect(0,0,width,height);
      stage.save();
      stage.translate(width/2,height*.52);
      stage.scale(span/1000,span/1000);
      // The original clock ran at 0.8x until impact (1.25 s). Add 100 ms.
      const fallDuration=1.35;
      const age=t-fallDuration;
      if(age>=0 && age<1.44) splash(age);
      if(age<.21) {
        const flat=ease(age,0,.21);
        surface(t,flat);
        const descent=Math.min(1,t/fallDuration);
        const stretch=1+.13*descent**2;
        const drop=Math.min(365,height/span*225);
        const dh=drop*stretch*(1-flat*.94);
        const dw=drop*w/h*(1+flat*.76)/sqrt(stretch);
        const fall=(descent**2-1)*height/span*183;
        stage.globalAlpha=ease(t,0,.32)*(1-ease(flat,.55,1));
        stage.drawImage(metal,-dw/2,fall-dh,dw,dh);
        stage.globalAlpha=1;
      }
      // Gather the film into the original lettering as the caption fades.
      const reveal=t-1.13;
      if(reveal>=1.83 && reveal<3.7) {
        for(const p of particles) {
          const rise=ease(reveal,1.83+p.delay,2.72+p.delay);
          if(!rise) continue;
          const pull=ease(reveal,2.16+p.delay,2.95+p.delay);
          const arc=sin(pull*Math.PI);
          const x=p.dx*(355+640*rise)*(1-pull)+p.x*pull-p.dy*230*arc;
          const y=(p.dy*215-66)*rise*(1-pull)+p.y*pull+p.dx*84*arc;
          const r=p.r*1.25+pull*2;
          stage.globalAlpha=ease(rise,0,.26)*(1-ease(reveal,3.30,3.52))*(.72+.24*cos(p.x+t*3));
          stage.drawImage(bead,x-r,y-r,2*r,2*r);
        }
      }
      if(reveal>=3.08) {
        stage.globalAlpha=ease(reveal,3.19,3.52);
        stage.translate(-500,-85);
        chrome(stage,path,reveal);
      }
      stage.restore();
    };
  }
  return {start};
})();
