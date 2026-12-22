/* La suite du voyage : une galaxie au milieu de la page, un trou noir tout en bas. Le défilement avance la caméra, la souris ou le doigt la tourne.
   Dessiné par la carte graphique. Rien ne tourne hors de l'écran ; si l'appareil est trop lent, l'image devient moins fine, puis fixe. */
const Espace=(()=>{
const fx=()=>document.documentElement.classList.contains('fx'),rvb=h=>[1,3,5].map(i=>parseInt(h.slice(i,i+2),16)/255),borne=(x,a,b)=>Math.max(a,Math.min(b,x)),doux=x=>x*x*(3-2*x),scenes=[];
const nuit=()=>lum(COUL.bg)>.18?mix(COUL.bg,'#04050c',.94):COUL.bg;
/* ---------- galaxie : chaque étoile est un point ---------- */
const N=26000,G_V=`attribute vec4 a;attribute vec4 b;uniform float t,asp,tilt,rot,dist,px;uniform vec3 c0,c1,c2;varying vec3 c;varying float f;
void main(){vec3 p;float s=b.x;
 if(b.w>1.5){gl_Position=vec4(a.xy,0.,1.);gl_PointSize=px*s;c=c2;f=b.y*(.6+.4*sin(t*b.z+a.x*40.));return;}
 float g=a.y+rot+t*.035;p=vec3(cos(g)*a.x,a.z,sin(g)*a.x);
 float ct=cos(tilt),st=sin(tilt);p=vec3(p.x,p.y*ct+p.z*st,p.z*ct-p.y*st);
 float r=-.16;p.xy=mat2(cos(r),sin(r),-sin(r),cos(r))*p.xy;
 float z=dist-p.z;float k=1.9/max(z,.05);gl_Position=vec4(p.x*k/max(asp,.9),p.y*k*min(asp,.9)/.9,0.,1.);
 if(asp<.9)gl_Position.y=p.y*k*asp/.9;
 gl_PointSize=min(px*s*k*1.5,px*330.);float h=smoothstep(.02,.85,a.x);
 c=mix(mix(c0,c1,h),c2,b.z);f=b.y*smoothstep(.05,.5,z);if(b.w>.5)f*=.75+.25*sin(t*1.3+a.y*9.);}`,
G_F=`precision mediump float;varying vec3 c;varying float f;void main(){float d=length(gl_PointCoord-.5)*2.;float v=max(0.,1.-d);gl_FragColor=vec4(c*v*v*f,1.);}`;
function etoiles(){let g=7;const h=()=>(g=(g*16807)%2147483647)/2147483647,n=()=>(h()+h()+h()+h()-2)*.9,A=new Float32Array(N*8);
 for(let i=0;i<N;i++){const u=h();let v;
  if(i<1400)v=[h()*2-1,h()*2-1,0,0,1+h()*h()*2.4,.2+h()*.6,.4+h()*2,2];
  else if(i<1406)v=[.01,h()*6.3,0,0,[210,150,100,62,38,22][i-1400],[.1,.12,.16,.2,.25,.3][i-1400],.12,0];                                      // lueur du cœur
  else if(i<7000){const r=Math.abs(n())*.24+.004;v=[r,h()*6.283,n()*.07*Math.exp(-r*3),0,1.2+h()*1.8,(.3+h()*.4)*Math.min(1,.35+r*4),h()*.4,0]}      // bulbe
  else{const r=.1+Math.pow(u,.62)*1.05,bras=(i%2)*Math.PI+(i%7==0?Math.PI/2:0),ecart=n()*(.2+.16/(r+.25)),an=bras+Math.log(r/.1)*2.35+ecart,gaz=i<9800,pres=Math.exp(-ecart*ecart*9);
   v=[r+n()*.03,an,n()*.022,0,gaz?30+h()*46:h()>.988?5+h()*4:1.2+h()*1.9,gaz?.05*pres*(1.3-r):(.4+h()*.9)*(.35+.65*pres)*(1.3-r*.8),h()>.9?.9:h()*.35,!gaz&&h()>.93?1:0]}
  A.set(v,i*8)}return A}
/* ---------- trou noir : chaque rayon de lumière est courbé par la gravité ---------- */
const T_V=`attribute vec2 a;void main(){gl_Position=vec4(a,0.,1.);}`,
T_F=`precision highp float;uniform vec2 res;uniform float t,dist,elev,rot;uniform vec3 fond,c0,c1,c2;
float h1(vec2 p){p=fract(p*vec2(123.34,456.21));p+=dot(p,p+45.32);return fract(p.x*p.y);}
float h3(vec3 p){p=fract(p*.1031);p+=dot(p,p.yzx+33.33);return fract((p.x+p.y)*p.z);}
float br(vec2 p,float per){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);float a=mod(i.y,per),b=mod(i.y+1.,per);return mix(mix(h1(vec2(i.x,a)),h1(vec2(i.x+1.,a)),f.x),mix(h1(vec2(i.x,b)),h1(vec2(i.x+1.,b)),f.x),f.y);}
float gaz(float r,float g,float t){float an=(g+t*3.2*pow(r,-1.5)*3.)/6.28318;an=fract(an);return br(vec2(r*2.6,an*10.),10.)*.5+br(vec2(r*7.,an*22.),22.)*.32+br(vec2(r*19.,an*36.),36.)*.18;}
vec3 ciel(vec3 d){vec3 o=vec3(0.);for(int k=0;k<2;k++){float e=k==0?38.:80.;vec3 q=d*e,i=floor(q),f=fract(q)-.5;float n=h3(i);if(n>.93){vec3 w=vec3(h3(i+7.),h3(i+13.),h3(i+29.))*.5-.25;float l=length(f-w);o+=mix(c2,c1,h3(i+3.)*.6)*smoothstep(.13,0.,l)*(n-.93)*13.;}}return o;}
void main(){vec2 u=(gl_FragCoord.xy*2.-res)/min(res.y,res.x*.92);float ce=cos(elev),se=sin(elev);
 vec3 o=dist*vec3(sin(rot)*ce,se,cos(rot)*ce),w=-normalize(o),x=normalize(cross(w,vec3(.17,1.,0.))),y=cross(x,w),d=normalize(u.x*x+u.y*y+2.15*w),p=o,v=d;
 vec3 L=cross(p,v);float H=dot(L,L),jet=h1(gl_FragCoord.xy+fract(t)),op=1.;vec3 col=vec3(0.);bool pris=false;float mini=1e3;
 for(int i=0;i<150;i++){float r2=dot(p,p),r=sqrt(r2);mini=min(mini,r);if(r<1.){pris=true;break;}if(r>dist+2.||(r>13.&&dot(p,v)>0.))break;
  float dt=clamp(r*.085,.03,1.6);if(i==0)dt*=.5+.5*jet;dt=min(dt,max(.05,abs(p.y)*.75/max(abs(v.y),.08)+.04));
  v+=-1.5*H*p/(r2*r2*r)*dt;vec3 q=p+v*dt;
  if(q.y*p.y<=0.){float k=p.y/(p.y-q.y);vec3 m=mix(p,q,k);float R=length(m.xz);
   if(R>2.5&&R<11.){float g=atan(m.z,m.x),T=9.,a=fract(t/T),b=fract(t/T+.5),n=mix(gaz(R,g+2.,(b-.5)*T),gaz(R,g,(a-.5)*T),1.-abs(2.*a-1.));
    float s=smoothstep(2.5,3.2,R)*smoothstep(11.,5.,R);vec3 tg=normalize(vec3(-m.z,0.,m.x));float be=.62*pow(3./R,.5),D=sqrt(1.-be*be)/(1.+be*dot(tg,normalize(v)));
    float I=s*pow(3.1/R,1.6)*(.25+1.9*n*n)*D*D*D*sqrt(max(0.,1.-1./R))*2.6;float ch=clamp(pow(3./R,.9)*D,0.,1.6);
    vec3 cc=mix(c1*vec3(.75,.5,.5),c0,smoothstep(.2,.75,ch));cc=mix(cc,vec3(1.,.97,.92),smoothstep(.75,1.5,ch));col+=op*cc*I;op*=1.-clamp(s*(.35+n*.75),0.,.96);if(op<.03)break;}}
  p=q;}
 if(!pris)col+=op*(fond+ciel(normalize(v)));
 col+=c0*.02/(.25+dot(u,u)*2.)*step(1.,mini);
 vec3 lueur=max(col-fond,0.);col=min(col,fond)+1.-exp(-lueur*1.35);
 gl_FragColor=vec4(col+(jet-.5)/200.,1.);}`;
function prog(gl,v,f){const p=gl.createProgram();for(const[k,s]of[[gl.VERTEX_SHADER,v],[gl.FRAGMENT_SHADER,f]]){const o=gl.createShader(k);gl.shaderSource(o,s);gl.compileShader(o);if(!gl.getShaderParameter(o,gl.COMPILE_STATUS)&&!gl.isContextLost())throw Error(gl.getShaderInfoLog(o));gl.attachShader(p,o)}
 gl.linkProgram(p);if(!gl.getProgramParameter(p,gl.LINK_STATUS)&&!gl.isContextLost())throw Error(gl.getProgramInfoLog(p));gl.useProgram(p);const u={};return(n,...x)=>{u[n]??=gl.getUniformLocation(p,n);gl['uniform'+x.length+'f'](u[n],...x)}}
const GENRES={
galaxie:{fin:1,min:.5,prepare(gl){const u=prog(gl,G_V,G_F),p=gl.getParameter(gl.CURRENT_PROGRAM);gl.bindBuffer(gl.ARRAY_BUFFER,gl.createBuffer());gl.bufferData(gl.ARRAY_BUFFER,etoiles(),gl.STATIC_DRAW);['a','b'].forEach((n,i)=>{const l=gl.getAttribLocation(p,n);gl.enableVertexAttribArray(l);gl.vertexAttribPointer(l,4,gl.FLOAT,false,32,i*16)});gl.enable(gl.BLEND);gl.blendFunc(gl.ONE,gl.ONE);return u},
 dessine(gl,u,s,t,p){const e=doux(p),f=rvb(nuit());gl.clearColor(...f,1);gl.clear(gl.COLOR_BUFFER_BIT);u('t',t);u('asp',s.l/s.h);u('px',s.h/900);u('tilt',borne(.28+e*.75+s.ti,-1.5,1.5));u('rot',s.ro+e*1.3);u('dist',2.75-e*1.2);
  u('c0',...rvb(mix(COUL.or,'#ffffff',.5)));u('c1',...rvb(mix(COUL.lu,mix(COUL.or,'#7d8bff',.3),.45)));u('c2',...rvb(mix('#ffffff',COUL.or,.1)));gl.drawArrays(gl.POINTS,0,N)}},
trou:{fin:.8,min:.3,prepare(gl){const u=prog(gl,T_V,T_F),l=gl.getAttribLocation(gl.getParameter(gl.CURRENT_PROGRAM),'a');gl.bindBuffer(gl.ARRAY_BUFFER,gl.createBuffer());gl.bufferData(gl.ARRAY_BUFFER,new Float32Array([-1,-1,3,-1,-1,3]),gl.STATIC_DRAW);gl.enableVertexAttribArray(l);gl.vertexAttribPointer(l,2,gl.FLOAT,false,0,0);return u},
 dessine(gl,u,s,t,p){const e=doux(borne(p*1.5,0,1));u('res',s.l,s.h);u('t',t%900);u('dist',34-e*16);u('elev',borne(.34-e*.2+s.ti,-1.3,1.3));u('rot',s.ro+e*.6);u('fond',...rvb(nuit()));u('c0',...rvb(COUL.or));u('c1',...rvb(mix(COUL.lu,COUL.or,.45)));u('c2',1,1,1);gl.drawArrays(gl.TRIANGLES,0,3)}}};
function scene(boite){const cv=boite.querySelector('canvas'),G=GENRES[boite.id],s={boite,cv,G,vu:false,sale:true,ro:0,ti:0,vr:0,l:0,h:0,q:G.fin,lent:0,n:0,fige:false,vx:0,vy:0};let prise=null;
 s.ouvre=()=>{try{const gl=s.gl=cv.getContext('webgl',{antialias:false,alpha:false,powerPreference:'low-power'});if(!gl)throw Error('WebGL absent');s.u=G.prepare(gl);s.sale=true}catch(e){console.warn('Espace :',e.message);boite.hidden=true;s.mort=true}};
 cv.addEventListener('webglcontextlost',e=>{e.preventDefault();s.u=null});cv.addEventListener('webglcontextrestored',s.ouvre);
 cv.onpointerdown=e=>{prise={x:e.clientX,y:e.clientY,ro:s.ro,ti:s.ti};cv.setPointerCapture(e.pointerId);s.vr=0};
 cv.onpointermove=e=>{if(!prise)return;const n=prise.ro+(e.clientX-prise.x)*.005*(boite.id=='trou'?-1:1);s.vr=(n-s.ro)*.4+s.vr*.6;s.ro=n;s.ti=borne(prise.ti+(e.clientY-prise.y)*.004,-.9,.9);s.sale=true};
 cv.onpointerup=cv.onpointercancel=()=>{prise=null};s.tenu=()=>prise;
 new IntersectionObserver(e=>{s.vu=e.at(-1).isIntersecting;s.avant=0;if(s.vu&&!s.gl&&!s.mort)s.ouvre()},{rootMargin:'150px'}).observe(boite);new ResizeObserver(()=>s.sale=true).observe(cv);return s}
function image(ts){requestAnimationFrame(image);if(document.hidden||!STYLE.globe)return;const f=fx();
 for(const s of scenes){if(!s.vu||!s.u||s.mort)continue;const b=s.boite.getBoundingClientRect(),p=f?borne((innerHeight-b.top)/(b.height+innerHeight),0,1):.6,dt=s.avant?ts-s.avant:0;s.avant=ts;
  if(f&&!s.tenu()){s.ro+=s.vr;s.vr*=.95;s.ti*=.985}
  if(!s.sale&&(!f||s.fige)&&Math.abs(p-(s.p??-1))<.0005&&Math.abs(s.vr)<1e-4)continue;
  /* trop lent : d'abord moins de points, puis image fixe hors défilement */
  if(f&&dt>0&&dt<1000&&++s.n>12){s.lent+=(dt-s.lent)*.12;if(s.lent>30){if(s.q>s.G.min)s.q=Math.max(s.G.min,s.q*.75);else if(s.lent>70)s.fige=true;s.n=0;s.lent=0}}
  const D=Math.min(1.5,devicePixelRatio)*s.q,l=Math.max(1,Math.round(s.cv.clientWidth*D)),h=Math.max(1,Math.round(s.cv.clientHeight*D));if(s.l!=l||s.h!=h){s.cv.width=s.l=l;s.cv.height=s.h=h;s.gl.viewport(0,0,l,h)}
  s.p=p;s.sale=false;s.G.dessine(s.gl,s.u,s,f?ts/1000:40,p)}}
return{pret(){document.querySelectorAll('.ciel').forEach(b=>scenes.push(scene(b)));requestAnimationFrame(image)},repeindre(){for(const s of scenes)s.sale=true},scenes}})();
