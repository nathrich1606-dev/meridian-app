/* La suite du voyage : une galaxie au milieu de la page, un trou noir tout en bas. Le défilement avance la caméra, la souris ou le doigt la tourne.
   Dessiné par la carte graphique, en couleurs réelles. Rien ne tourne hors de l'écran ; si l'appareil est lent, l'image devient moins fine mais ne s'arrête jamais. */
const Espace=(()=>{
const fx=()=>document.documentElement.classList.contains('fx'),rvb=h=>[1,3,5].map(i=>parseInt(h.slice(i,i+2),16)/255),borne=(x,a,b)=>Math.max(a,Math.min(b,x)),doux=x=>x*x*(3-2*x),scenes=[];
const nuit=()=>rvb(mix(COUL.bg,'#030409',lum(COUL.bg)>.18?.97:.72));
/* un bruit de nuage qui se répète sans couture, calculé une fois */
let bruit;function nuage(){if(bruit)return bruit;const T=256,o=new Float32Array(T*T);let g=11;const h=()=>(g=(g*16807)%2147483647)/2147483647;
 for(const[n,k]of[[8,.5],[16,.27],[32,.15],[64,.08]]){const v=Float32Array.from({length:n*n},h),e=T/n;for(let y=0;y<T;y++)for(let x=0;x<T;x++){const X=x/e|0,Y=y/e|0,a=doux(x/e-X),b=doux(y/e-Y),X1=(X+1)%n,Y1=(Y+1)%n;o[y*T+x]+=k*((v[Y*n+X]*(1-a)+v[Y*n+X1]*a)*(1-b)+(v[Y1*n+X]*(1-a)+v[Y1*n+X1]*a)*b)}}
 let a=1,b=0;for(const x of o){a=Math.min(a,x);b=Math.max(b,x)}return bruit=Uint8Array.from(o,x=>(x-a)/(b-a)*255)}
const PLEIN=`#version 300 es
in vec2 a;void main(){gl_Position=vec4(a,0.,1.);}`,TETE=`#version 300 es
precision highp float;precision highp sampler2D;`,HASARD=`float h3(vec3 p){p=fract(p*.1031);p+=dot(p,p.yzx+33.33);return fract((p.x+p.y)*p.z);}`;
/* ---------- galaxie : un disque de gaz, de poussière et d'étoiles, vu en épaisseur ---------- */
const N=15000,G_F=TETE+`uniform vec2 res;uniform float ech,tilt,rot,dist,t;uniform vec3 fond;uniform sampler2D br;out vec4 o;
float b(vec2 p){return texture(br,p).r;}
void main(){vec2 u=(gl_FragCoord.xy*2.-res)/res.y/ech;float c=cos(.16),s=sin(.16);u=mat2(c,s,-s,c)*u;vec3 d=normalize(vec3(u,-1.9)),q=vec3(0.,0.,dist);float ct=cos(tilt),st=sin(tilt);
 d=vec3(d.x,d.y*ct-d.z*st,d.y*st+d.z*ct);q=vec3(0.,-dist*st,dist*ct);
 vec3 lum=vec3(0.),tr=vec3(1.);float cr=cos(rot),sr=sin(rot),dy=abs(d.y)<.02?.02*(d.y<0.?-1.:1.):d.y;
 for(int i=0;i<5;i++){float hy=(float(i)-2.)*.017*(d.y>0.?1.:-1.),k=(hy-q.y)/dy;if(k<0.)continue;vec2 m=(q+d*k).xz;float r=length(m);if(r>1.5)continue;
  m=vec2(m.x*cr+m.y*sr,m.y*cr-m.x*sr);float w=log(max(r,.02)/.1)*2.35,cw=cos(w),sw=sin(w);vec2 sp=vec2(m.x*cw+m.y*sw,m.y*cw-m.x*sw);
  float n1=b(m*.9+.3+t*.002),n2=b(sp*.55+vec2(.1,.7)),n3=b(m*3.1+n1*.12),n4=b(m*7.3-t*.004);
  float ph=2.*atan(sp.y,sp.x)+(n1-.5)*2.4+(n3-.5)*.9,cs=cos(ph),arm=pow(.5+.5*cs,2.6),arm2=pow(.5+.5*cos(ph*1.+3.14159),5.)*.28;
  float fin=smoothstep(1.32,.45,r+(n1-.5)*.35),bras=(arm+arm2)*smoothstep(.09,.3,r)*fin,z=1.-abs(float(i)-2.)*.3;
  float nua=.25+1.5*n2*n3+.5*n4*n4;vec3 e=vec3(.42,.6,1.)*bras*nua*1.15+vec3(1.,.8,.58)*exp(-r*3.4)*.62*(.75+.5*n3)*fin+vec3(.75,.72,.8)*.07*fin*(.5+n2);
  float hii=smoothstep(.62,.86,n4*.6+n3*.5)*arm*smoothstep(.18,.4,r)*fin;e+=vec3(1.,.24,.42)*hii*1.5;
  float pl=pow(.5+.5*cos(ph+.95),7.)*smoothstep(.07,.2,r)*fin*smoothstep(.25,.75,n3*.6+n2*.6)+.25*smoothstep(.55,.9,n3)*fin*smoothstep(.1,.3,r);
  lum+=tr*e*z*.42;tr*=exp(-pl*vec3(.42,.62,.86)*z*1.5);}
 float pr=length(cross(q,d));lum+=tr*(vec3(1.,.83,.58)*.16/(pr*pr*34.+.07)*exp(-pr*3.2)+vec3(1.,.95,.86)*.022/(pr*pr*90.+.012)*exp(-pr*7.));
 vec3 x=1.-exp(-lum*1.25);o=vec4(fond*(.4+.6*tr)*(1.-x)+x+(fract(sin(dot(gl_FragCoord.xy,vec2(12.99,78.23)))*43758.5)-.5)/220.,1.);}`,
E_V=`#version 300 es
in vec4 a;in vec4 b;uniform float t,ech,asp,tilt,rot,dist,px;out vec3 c;out float f;
void main(){float sc=b.y*(.72+.28*sin(t*(1.+b.z*3.)+a.y*40.));c=b.z<.3?vec3(1.,.8,.6):b.z<.7?vec3(1.,.97,.92):vec3(.68,.8,1.);
 if(b.w>1.5){vec2 q=a.xy;q.x=mod(q.x+1.-t*.0035*b.x,2.)-1.;gl_Position=vec4(q,0.,1.);gl_PointSize=max(1.2,px*b.x);f=sc;return;}
 float g=a.y+rot+(b.w>.5?t*.05*(.35/(a.x+.2)-.5):0.);vec3 p=vec3(cos(g)*a.x,a.z,sin(g)*a.x);float ct=cos(tilt),st=sin(tilt);p=vec3(p.x,p.y*ct+p.z*st,p.z*ct-p.y*st);
 float r=-.16;p.xy=mat2(cos(r),sin(r),-sin(r),cos(r))*p.xy;float z=dist-p.z,k=1.9/max(z,.05);gl_Position=vec4(p.xy*k*ech/vec2(asp,1.),0.,1.);gl_PointSize=clamp(px*b.x*k,1.2,px*9.);f=sc*smoothstep(.05,.4,z);}`,
E_F=TETE+`in vec3 c;in float f;out vec4 o;void main(){float d=length(gl_PointCoord-.5)*2.,v=max(0.,1.-d);o=vec4(c*v*v*f,1.);}`;
function etoiles(){let g=7;const h=()=>(g=(g*16807)%2147483647)/2147483647,n=()=>(h()+h()+h()+h()-2)*.9,A=new Float32Array(N*8);
 for(let i=0;i<N;i++){let v;if(i<1300)v=[h()*2-1,h()*2-1,0,0,1.3+h()**6*4,.25+h()*.7,h(),2];
  else if(i<5500){const r=.05+Math.sqrt(h())*1.15;v=[r,h()*6.283,n()*.03,0,1+h()*1.1,.16+h()*.4,h(),1]}
  else{const r=.13+h()**.7*1.02,e=n()*(.16+.12/(r+.25));v=[r,(i%2)*Math.PI+Math.log(r/.1)*2.35+e,n()*.02,0,h()>.985?3+h()*2:.9+h()*1.3,(.2+h()*.65)*(1.3-r*.8),h()>.35?.7+h()*.3:h(),0]}
  A.set(v,i*8)}return A}
/* ---------- trou noir : chaque rayon de lumière est courbé par la gravité ----------
   Le trajet des rayons ne change que si la caméra monte ou s'approche. Il est donc calculé une fois, gardé, et seul le gaz est redessiné à chaque image. */
const T_C=TETE+`uniform vec2 res;uniform float dist,elev,pas;layout(location=0)out vec4 a0;layout(location=1)out vec4 a1;layout(location=2)out vec4 a2;layout(location=3)out vec4 a3;
void main(){vec2 u=(gl_FragCoord.xy*2.-res)/min(res.y,res.x*.92);vec3 o=dist*vec3(0.,sin(elev),cos(elev)),w=-normalize(o),x=normalize(cross(w,vec3(.17,1.,0.))),y=cross(x,w),v=normalize(u.x*x+u.y*y+2.15*w),p=o,L=cross(p,v);float H=dot(L,L);
 vec4 T[3];T[0]=T[1]=T[2]=vec4(0.);int n=0;float pris=0.;
 for(int i=0;i<320;i++){float r2=dot(p,p),r=sqrt(r2);if(r<1.){pris=1.;break;}if((r>13.&&dot(p,v)>0.)||n>2)break;
  float dt=clamp((r-.8)*.1,.015,1.4)*pas;dt=min(dt,max(.03,abs(p.y)*.8/max(abs(v.y),.08)+.03));v-=1.5*H*p/(r2*r2*r)*dt;vec3 q=p+v*dt;
  if(q.y*p.y<=0.){vec3 m=mix(p,q,p.y/(p.y-q.y));float R=length(m.xz);if(R>2.4&&R<12.){T[n]=vec4(m.x,m.z,dot(normalize(vec3(-m.z,0.,m.x)),normalize(v)),1.);n++;}}
  p=q;}
 a0=T[0];a1=T[1];a2=T[2];a3=vec4(normalize(v),pris);}`,
T_F=TETE+`uniform sampler2D c0,c1,c2,c3,br;uniform vec2 res;uniform float t,rot;uniform vec3 fond;out vec4 o;`+HASARD+`
float b(vec2 p){return texture(br,p).r;}
float gaz(float R,float g,float t){float a=(g+t*2.1*pow(3./R,1.5))/6.28318;return b(vec2(a*2.,R*.13))*.42+b(vec2(a*4.+.3,R*.43+.2))*.33+b(vec2(a*7.+.6,R*1.35))*.25;}
vec3 disque(vec4 h,float R){float g=atan(h.y,h.x)-rot,T=8.,p1=fract(t/T),p2=fract(t/T+.5),n=mix(gaz(R,g+2.4,(p2-.5)*T),gaz(R,g,(p1-.5)*T),1.-abs(2.*p1-1.));
 float s=smoothstep(2.5,3.05,R)*smoothstep(11.6,5.5,R),D=1./(1.+.42*pow(3./R,.5)*h.z),f=smoothstep(.22,.85,n);
 for(int i=0;i<3;i++){float k=float(i),Q=3.5+k*1.35,e=mod(g+t*2.1*pow(3./Q,1.5)+k*2.3+3.14159,6.28318)-3.14159;f+=exp(-pow((R-Q)/.28,2.)-pow(e/(e<0.?.16:.7),2.))*(.8+.3*sin(t*5.+k*2.));}
 float I=s*pow(3.2/R,1.75)*(.1+1.75*f*f)*D*D*D,c=clamp(pow(3./R,.8)*D*(.62+.5*f),0.,1.5);
 vec3 k=mix(vec3(.62,.1,.02),vec3(1.,.42,.1),smoothstep(.15,.62,c));k=mix(k,vec3(1.,.8,.5),smoothstep(.55,1.,c));k=mix(k,vec3(1.,.96,.9),smoothstep(.95,1.4,c));o.a=clamp(s*(.3+f*.9),0.,.97);return k*I*1.9;}
vec3 ciel(vec3 d){float c=cos(rot*.5),s=sin(rot*.5);d=vec3(d.x*c-d.z*s,d.y,d.x*s+d.z*c);vec3 q=vec3(0.);for(int k=0;k<2;k++){float e=k==0?34.:75.;vec3 p=d*e,i=floor(p),f=fract(p)-.5;float n=h3(i);if(n>.93){vec3 w=vec3(h3(i+7.),h3(i+13.),h3(i+29.))*.5-.25;q+=mix(vec3(1.,.82,.64),vec3(.72,.84,1.),h3(i+3.))*smoothstep(.15,0.,length(f-w))*(n-.93)*15.*(.75+.25*sin(t*2.+n*900.));}}
 float v=d.y*.8+d.x*.45,l=exp(-v*v*7.),z=b(d.xz*.45+d.y*.3),y=b(d.xy*1.1+.4);return q+l*(vec3(.16,.13,.2)*z*z+vec3(.1,.06,.04)*y*y*z)*.8;}
void main(){ivec2 i=ivec2(gl_FragCoord.xy/res*vec2(textureSize(c3,0)));vec4 h[3];h[0]=texelFetch(c0,i,0);h[1]=texelFetch(c1,i,0);h[2]=texelFetch(c2,i,0);vec4 e=texelFetch(c3,i,0);vec3 c=vec3(0.);float op=1.;
 for(int k=0;k<3;k++){if(h[k].w<.5)break;float R=length(h[k].xy);c+=op*disque(h[k],R);op*=1.-o.a;}
 vec3 x=1.-exp(-c*1.25);if(e.w<.5)x+=op*(fond+ciel(normalize(e.xyz)));o=vec4(x,1.);}`,
/* halo de lumière autour des parties brillantes */
H_F=TETE+`uniform sampler2D im;uniform vec2 pas;uniform float seuil;out vec4 o;void main(){vec2 u=gl_FragCoord.xy/vec2(textureSize(im,0))*(seuil>0.?6.:1.);vec3 c=vec3(0.);float w=0.;for(int i=-8;i<=8;i++){float k=exp(-float(i*i)/22.);c+=max(texture(im,u+pas*float(i)).rgb-seuil,0.)*k;w+=k;}o=vec4(c/w*(1.+seuil),1.);}`,
F_F=TETE+`uniform sampler2D im,ha;uniform vec2 res;out vec4 o;void main(){vec2 u=gl_FragCoord.xy/res;vec3 c=texture(im,u).rgb,h=texture(ha,u).rgb;c=1.-(1.-c)*(1.-min(h*.75,.95));o=vec4(c+(fract(sin(dot(gl_FragCoord.xy,vec2(12.99,78.23)))*43758.5)-.5)/220.,1.);}`;
function prog(gl,v,f){const p=gl.createProgram(),x=gl.isContextLost();for(const[k,s]of[[gl.VERTEX_SHADER,v],[gl.FRAGMENT_SHADER,f]]){const o=gl.createShader(k);gl.shaderSource(o,s);gl.compileShader(o);if(!x&&!gl.getShaderParameter(o,gl.COMPILE_STATUS))throw Error(gl.getShaderInfoLog(o));gl.attachShader(p,o)}
 gl.bindAttribLocation(p,0,'a');gl.bindAttribLocation(p,1,'b');gl.linkProgram(p);if(!x&&!gl.getProgramParameter(p,gl.LINK_STATUS))throw Error(gl.getProgramInfoLog(p));const u={},lie=n=>u[n]===undefined?u[n]=gl.getUniformLocation(p,n):u[n];
 return{va(){gl.useProgram(p);return this},f(o){for(const n in o){const x=[].concat(o[n]);gl['uniform'+x.length+'f'](lie(n),...x)}return this},tex(o){Object.entries(o).forEach(([n,t],i)=>{gl.activeTexture(gl.TEXTURE0+i);gl.bindTexture(gl.TEXTURE_2D,t);gl.uniform1i(lie(n),i)});return this}}}
function texture(gl,l,h,fmt,filtre,bord,data=null){const t=gl.createTexture();gl.bindTexture(gl.TEXTURE_2D,t);gl.pixelStorei(gl.UNPACK_ALIGNMENT,1);gl.texImage2D(gl.TEXTURE_2D,0,...{r:[gl.R8,l,h,0,gl.RED,gl.UNSIGNED_BYTE],c:[gl.RGBA8,l,h,0,gl.RGBA,gl.UNSIGNED_BYTE],f:[gl.RGBA16F,l,h,0,gl.RGBA,gl.HALF_FLOAT]}[fmt],data);
 for(const[k,v]of[[gl.TEXTURE_MIN_FILTER,filtre],[gl.TEXTURE_MAG_FILTER,filtre],[gl.TEXTURE_WRAP_S,bord],[gl.TEXTURE_WRAP_T,bord]])gl.texParameteri(gl.TEXTURE_2D,k,v);return t}
function cible(gl,l,h,n,fmt){const t=Array.from({length:n},()=>texture(gl,l,h,fmt,fmt=='f'?gl.NEAREST:gl.LINEAR,gl.CLAMP_TO_EDGE)),b=gl.createFramebuffer();gl.bindFramebuffer(gl.FRAMEBUFFER,b);t.forEach((x,i)=>gl.framebufferTexture2D(gl.FRAMEBUFFER,gl.COLOR_ATTACHMENT0+i,gl.TEXTURE_2D,x,0));gl.drawBuffers(t.map((_,i)=>gl.COLOR_ATTACHMENT0+i));
 if(!gl.isContextLost()&&gl.checkFramebufferStatus(gl.FRAMEBUFFER)!=gl.FRAMEBUFFER_COMPLETE)throw Error('cible de dessin refusée');return{t,b,l,h,jette(){t.forEach(x=>gl.deleteTexture(x));gl.deleteFramebuffer(b)}}}
const vers=(gl,c,l,h)=>{gl.bindFramebuffer(gl.FRAMEBUFFER,c?c.b:null);gl.viewport(0,0,c?c.l:l,c?c.h:h)},grand=(gl)=>{gl.drawArrays(gl.TRIANGLES,0,3)};
const triangle=gl=>{const b=gl.createBuffer(),v=gl.createVertexArray();gl.bindVertexArray(v);gl.bindBuffer(gl.ARRAY_BUFFER,b);gl.bufferData(gl.ARRAY_BUFFER,new Float32Array([-1,-1,3,-1,-1,3]),gl.STATIC_DRAW);gl.enableVertexAttribArray(0);gl.vertexAttribPointer(0,2,gl.FLOAT,false,0,0);return v};
const GENRES={
galaxie:{min:.4,max:1.4e6,vit:.14,prepare(gl){const g={plan:prog(gl,PLEIN,G_F),pts:prog(gl,E_V,E_F),tri:triangle(gl),br:texture(gl,256,256,'r',gl.LINEAR,gl.REPEAT,nuage())};g.et=gl.createVertexArray();gl.bindVertexArray(g.et);gl.bindBuffer(gl.ARRAY_BUFFER,gl.createBuffer());gl.bufferData(gl.ARRAY_BUFFER,etoiles(),gl.STATIC_DRAW);for(const i of[0,1]){gl.enableVertexAttribArray(i);gl.vertexAttribPointer(i,4,gl.FLOAT,false,32,i*16)}gl.blendFunc(gl.ONE,gl.ONE);return g},
 dessine(gl,g,s,t,p){const e=doux(p),asp=s.l/s.h,v={t,ech:Math.min(1,asp/.95),tilt:borne(.34+e*.62+s.ti+Math.sin(t*.13)*.05,-1.5,1.5),rot:s.ro+e*.9,dist:2.9-e*1.05};vers(gl,null,s.l,s.h);
  gl.disable(gl.BLEND);gl.bindVertexArray(g.tri);g.plan.va().f({...v,res:[s.l,s.h],fond:nuit()}).tex({br:g.br});grand(gl);
  gl.enable(gl.BLEND);gl.bindVertexArray(g.et);g.pts.va().f({...v,asp,px:s.h/900});gl.drawArrays(gl.POINTS,0,N)}},
trou:{min:.4,max:1.4e6,vit:-.05,prepare(gl){if(!gl.getExtension('EXT_color_buffer_float')&&!gl.getExtension('EXT_color_buffer_half_float'))throw Error('calcul fin absent');return{carte:prog(gl,PLEIN,T_C),gaz:prog(gl,PLEIN,T_F),halo:prog(gl,PLEIN,H_F),fin:prog(gl,PLEIN,F_F),tri:triangle(gl),br:texture(gl,256,256,'r',gl.LINEAR,gl.REPEAT,nuage()),faite:-1}},
 dessine(gl,g,s,t,p){const e=doux(borne(p*1.5,0,1)),dist=32-e*13,elev=borne(.36-e*.2+s.ti,-1.3,1.3),{l,h}=s;gl.bindVertexArray(g.tri);
  if(g.l!=l||g.h!=h){for(const c of[g.vite,g.fine,g.im,g.h1,g.h2])c?.jette();const k=Math.min(.6,Math.sqrt(9e4/(l*h))),r=x=>Math.max(1,Math.ceil(x));g.vite=cible(gl,r(l*k),r(h*k),4,'f');g.fine=cible(gl,l,h,4,'f');g.im=cible(gl,l,h,1,'c');g.h1=cible(gl,r(l/6),r(h/6),1,'c');g.h2=cible(gl,r(l/6),r(h/6),1,'c');g.l=l;g.h=h;g.cam=null}
  const calcule=(c,pas)=>{vers(gl,c);g.carte.va().f({res:[c.l,c.h],dist,elev,pas});grand(gl)},cam=dist.toFixed(3)+elev.toFixed(4);
  if(g.cam!=cam){g.cam=cam;g.faite=0;calcule(g.vite,1.5)}                              // la caméra bouge : trajets rapides, moins fins
  else if(g.faite<h){const n=Math.ceil(h/(fx()?30:1));gl.enable(gl.SCISSOR_TEST);gl.scissor(0,g.faite,l,n);calcule(g.fine,.7);gl.disable(gl.SCISSOR_TEST);g.faite+=n;s.sale=true}      // elle est posée : l'image fine se construit par bandes
  const c=(g.faite>=h?g.fine:g.vite).t;vers(gl,g.im);g.gaz.va().f({res:[l,h],t,rot:s.ro+e*.5,fond:nuit()}).tex({c0:c[0],c1:c[1],c2:c[2],c3:c[3],br:g.br});grand(gl);
  vers(gl,g.h1);g.halo.va().f({pas:[.0075*h/l,0],seuil:.42}).tex({im:g.im.t[0]});grand(gl);vers(gl,g.h2);g.halo.f({pas:[0,.0075],seuil:0}).tex({im:g.h1.t[0]});grand(gl);
  vers(gl,null,l,h);g.fin.va().f({res:[l,h]}).tex({im:g.im.t[0],ha:g.h2.t[0]});grand(gl)}}};
function scene(boite){const cv=boite.querySelector('canvas'),G=GENRES[boite.id],s={boite,cv,G,vu:false,sale:true,ro:0,ti:0,vr:0,l:0,h:0,q:1,lent:0,n:0,t:40};let prise=null;
 s.ouvre=()=>{try{const gl=s.gl=cv.getContext('webgl2',{antialias:false,alpha:false});if(!gl)throw Error('WebGL absent');s.u=G.prepare(gl);s.sale=true}catch(e){console.warn('Espace :',e.message);boite.hidden=true;s.u=null;s.mort=true}};
 cv.addEventListener('webglcontextlost',e=>{e.preventDefault();s.u=null});cv.addEventListener('webglcontextrestored',s.ouvre);
 cv.onpointerdown=e=>{prise={x:e.clientX,y:e.clientY,ro:s.ro,ti:s.ti};cv.setPointerCapture(e.pointerId);s.vr=0};
 cv.onpointermove=e=>{if(!prise)return;const n=prise.ro+(e.clientX-prise.x)*.005*(boite.id=='trou'?1:-1);s.vr=(n-s.ro)*.4+s.vr*.6;s.ro=n;s.ti=borne(prise.ti+(e.clientY-prise.y)*.004,-.9,.9);s.sale=true};
 cv.onpointerup=cv.onpointercancel=()=>{prise=null};s.tenu=()=>prise;
 new IntersectionObserver(e=>{s.vu=e.at(-1).isIntersecting;s.avant=0;if(s.vu&&!s.gl&&!s.mort)s.ouvre()},{rootMargin:'150px'}).observe(boite);new ResizeObserver(()=>s.sale=true).observe(cv);return s}
function image(ts){requestAnimationFrame(image);if(document.hidden||!STYLE.globe)return;const f=fx();
 for(const s of scenes){if(!s.vu||!s.u||s.mort)continue;const b=s.boite.getBoundingClientRect(),p=f?borne((innerHeight-b.top)/(b.height+innerHeight),0,1):.6,dt=s.avant?ts-s.avant:0,bouge=Math.abs(p-(s.p??-1))>.0003;s.avant=ts;
  if(!f&&!s.sale&&!bouge)continue;
  if(f){const d=Math.min(dt,100);s.t+=d/1000;if(!s.tenu()){s.ro+=s.vr+s.G.vit*d/1000;s.vr*=.95;s.ti=Math.abs(s.ti)<.004?0:s.ti*.97}
   if(!bouge&&!s.tenu()&&dt>0&&dt<1000&&++s.n>15){s.lent+=(dt-s.lent)*.1;if(s.lent>36&&s.q>s.G.min){s.q=Math.max(s.G.min,s.q*.8);s.n=0;s.lent=0}}}      // trop lent : moins de points, jamais d'arrêt
  const L=s.cv.clientWidth,H=s.cv.clientHeight,D=Math.min(1.5,devicePixelRatio,Math.sqrt(s.G.max/(L*H)))*s.q,l=Math.max(1,Math.round(L*D)),h=Math.max(1,Math.round(H*D));if(s.l!=l||s.h!=h){s.cv.width=s.l=l;s.cv.height=s.h=h}
  s.p=p;s.sale=false;s.images=(s.images||0)+1;try{s.G.dessine(s.gl,s.u,s,s.t,p)}catch(e){console.warn('Espace :',e.message);s.boite.hidden=s.mort=true}}}
return{pret(){document.querySelectorAll('.ciel').forEach(b=>scenes.push(scene(b)));requestAnimationFrame(image)},repeindre(){for(const s of scenes)s.sale=true},scenes}})();
