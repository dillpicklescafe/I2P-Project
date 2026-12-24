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
      image.data[k]=6+key*.94+95*violet+168*pink+36*blue;
      image.data[k+1]=7+key+31*violet+35*pink+125*blue;
      image.data[k+2]=22+key*1.08+212*violet+104*pink+230*blue;
      image.data[k+3]=255;
    }
    ctx.putImageData(image,0,0);
    studio = pixels;
    bead = document.createElement("canvas");
    bead.width=bead.height=64;
    bead.getContext("2d").drawImage(surface,0,0,64,64);
  }

  function start(canvas) {
    if (!studio) lights();
    const low = innerWidth<600 || navigator.hardwareConcurrency<=4;
    const size = canvas.width = canvas.height = low ? 520 : 820;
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

    function surface(t) {
      pixels.fill(0);
      const turn=t*2.45, angle=.28*sin(turn)+t*.25;
      const cs=cos(angle), sn=sin(angle);
      // Revolved, tapered profile with two travelling waves. Changing the
      // width and centerline together models the slightly asymmetric tip.
      function section(v) {
        const y=2*v-1;
        const bulge=.265*sqrt(Math.max(0,1-y*y))*(1+.91*y);
        const axis=.051*sin(turn+v*3)*(1-v)**2;
        const ripple=.032*sin(10*v+turn)+.015*cos(17*v-turn);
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
    return function draw(t) {
      stage.clearRect(0,0,size,size);
      const gather=ease(t,.37,1.36), burst=ease(t,2.78,3.68);
      const cx=size*.5, cy=size*(.5-.125*ease(t,1.4,1.93)+.021*sin(t*4));
      // Each bead follows its own spiral inward and a new path on release.
      for (let i=0; i<(low?40:76);i++) {
        const q=(i*.414214)%1, delay=q*.51;
        const flow=1-ease(t,.43+delay,1.07+delay);
        const a=i*2.4+t*(.66+q)+flow*.9;
        const dist=size*((.14+q*.33)*flow+.08+.55*burst);
        const r=size*(.002+.018*q*q)*(.3+flow*.8+burst*.47);
        stage.globalAlpha=ease(t,0,.43)*(1-ease(t,3.1,3.7))*(q>.9?.85:Math.min(1,flow*3+burst*6));
        stage.drawImage(bead,cx+cos(a)*dist-r,cy+sin(a)*dist*.92-r,2*r,2*r);
      }
      stage.globalAlpha=1;
      const height=size*(.48+.026*sin(t*4))*gather*(1-ease(t,2.76,3.08));
      if(height<1) return;
      surface(t);
      stage.save();
      stage.translate(cx,cy);
      stage.rotate(sin(t*2.8)*.095);
      const width=height*w/h;
      stage.drawImage(metal,-width/2,-height/2,width,height);
      stage.restore();
    };
  }
  return {start};
})();
