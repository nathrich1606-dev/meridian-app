/* La Terre de Meridian. On la fait tourner au doigt ou à la souris. Le jour et la nuit sont ceux du moment.
   Les lunes sont les marchés du bot, les traits relient les bourses, une onde part à chaque ordre. */
const Globe=(()=>{
const cv=document.getElementById('globe'),cx=cv.getContext('2d'),r=Math.PI/180,fx=()=>document.documentElement.classList.contains('fx');
let W=0,H=0,X=0,Y=0,R=1,rot=-20,ti=18,vx=.006,vt=0,cible=null,repos=0,visible=true,dernier=0,lent=0,saute=false,sale=true,naissance=0,terre=[],pts=[],lunes=[],villes=[],zones=[],ondes=[],eclats=[],souris=null,prise=null,choisi=null,clic=()=>{};
const hasard=i=>{const x=Math.sin(i*127.1+3.7)*43758.5;return x-Math.floor(x)},etoiles=Array.from({length:150},(_,i)=>[hasard(i),hasard(i+500),hasard(i+900)]);
const vec=(la,lo)=>[Math.cos(la*r)*Math.sin(lo*r),Math.sin(la*r),Math.cos(la*r)*Math.cos(lo*r)];
let cr,sr,ct,st;const tourne=v=>{const x=v[0]*cr+v[2]*sr,z=v[2]*cr-v[0]*sr;return[x,v[1]*ct-z*st,v[1]*st+z*ct]};
const pix=(v,k=1)=>[X+v[0]*R*k,Y-v[1]*R*k];
function soleil(){const d=new Date(),n=(d-Date.UTC(d.getUTCFullYear(),0,1))/864e5,h=d.getUTCHours()+d.getUTCMinutes()/60;return vec(-23.44*Math.cos((n+10)/365.25*2*Math.PI),180-h*15)}
function taille(){const w=cv.clientWidth,h=cv.clientHeight,D=Math.min(w>900?1.5:2,devicePixelRatio);if(cv.width!=Math.round(w*D)||cv.height!=Math.round(h*D)){cv.width=Math.round(w*D);cv.height=Math.round(h*D);sale=true}
 W=w;H=h;if(w<760){R=Math.min(w*.33,180);X=w*.5;Y=Math.min(w*.37,200)+46}else{R=Math.min(w*.235,h*.4);X=w*.735;Y=h*.5}cx.setTransform(D,0,0,D,0,0)}
const arc=(a,b)=>{const w=Math.acos(Math.max(-1,Math.min(1,a[0]*b[0]+a[1]*b[1]+a[2]*b[2]))),s=Math.sin(w)||1,L=[];for(let i=0;i<=36;i++){const t=i/36,p=Math.sin((1-t)*w)/s,q=Math.sin(t*w)/s,h=1+Math.sin(Math.PI*t)*Math.min(.3,w*.16);L.push([h*(p*a[0]+q*b[0]),h*(p*a[1]+q*b[1]),h*(p*a[2]+q*b[2])])}return L};
let arcs=[];
const cache=p=>p[2]<0&&Math.hypot(p[0],p[1])<1;
function lune(l,i,ts){const a=ts/(15e3+i*6e3)*(i%2?-1:1)+i*2.1+.6,ro=1.2+i%3*.1+(i>2?.05:0),inc=(24+i*17)*r,rl=[-.38,.3,-.05][i%3],x=Math.cos(a)*ro,z=Math.sin(a)*ro*Math.cos(inc),y=Math.sin(a)*ro*Math.sin(inc);return[x*Math.cos(rl)-y*Math.sin(rl),x*Math.sin(rl)+y*Math.cos(rl),z]}
function orbite(l,i,devant){cx.strokeStyle=COUL.or+(devant?'50':'22');cx.lineWidth=1;cx.beginPath();let up=false;for(let k=0;k<=90;k++){const p=lune(l,i,k/90*2*Math.PI*(15e3+i*6e3));if((p[2]>=0)!=devant||cache(p)){up=false;continue}const q=pix(p);up?cx.lineTo(...q):cx.moveTo(...q);up=true}cx.stroke()}
function etiquette(t,x,y,co,gras){cx.font=`${gras?700:600} ${gras?15:14}px "${POLICES[STYLE.police].f}",system-ui`;const m=cx.measureText(t).width+18;if(x+m+14>W)x-=m+26;cx.fillStyle=COUL.bg+'e0';cx.beginPath();cx.roundRect(x+11,y-13,m,26,STYLE.coins=='droit'?0:8);cx.fill();if(gras){cx.strokeStyle=co+'88';cx.lineWidth=1;cx.stroke()}cx.fillStyle=COUL.ink;cx.fillText(t,x+20,y+5);return[x+11,m]}
function dessineLunes(ts,devant){const deja=[];lunes.forEach((l,i)=>{if(fx()||devant)orbite(l,i,devant);const p=lune(l,i,ts);if((p[2]>=0)!=devant||cache(p))return;const[x,y]=pix(p),k=(devant?1:.7)*Math.max(6,R*.036)*(l.flash&&ts-l.flash<1500?1+.8*(1-(ts-l.flash)/1500):1);
 if(fx())for(let j=14;j>0;j--){const q=lune(l,i,ts-j*70*(i%2?-1:1)*(i%2?-1:1));if(cache(q))continue;const[a,b]=pix(q);cx.globalAlpha=(1-j/15)*.35;cx.fillStyle=l.co;cx.beginPath();cx.arc(a,b,k*(1-j/22),0,7);cx.fill()}cx.globalAlpha=1;
 const g=cx.createRadialGradient(x-k*.4,y-k*.5,k*.1,x,y,k);g.addColorStop(0,mix(l.co,'#ffffff',.65));g.addColorStop(.55,l.co);g.addColorStop(1,mix(l.co,COUL.bg,.6));cx.fillStyle=g;cx.beginPath();cx.arc(x,y,k,0,7);cx.fill();
 if(devant){cx.font=`700 15px "${POLICES[STYLE.police].f}",system-ui`;const w=cx.measureText(l.n).width+40,x0=x+w>W?x-w:x;if(deja.some(z=>Math.abs(z[1]-y)<28&&x0<z[0]+z[2]&&z[0]<x0+w)){zones.push({x,y,k:24,o:l});return}deja.push([x0,y,w]);const[a,m]=etiquette(l.n,x+k-4,y,l.co,true);zones.push({x,y,k:24,o:l},{x:a+m/2,y,k:16,w:m/2,o:l})}})}
function dessin(ts){
 taille();if(!W||!H)return;const f=fx(),nu=lum(COUL.bg)>.4;cx.clearRect(0,0,W,H);zones=[];cr=Math.cos(rot*r);sr=Math.sin(rot*r);ct=Math.cos(ti*r);st=Math.sin(ti*r);
 const S=tourne(soleil()),nait=f?Math.min(1,(ts-naissance)/2200):1,px=f&&souris?(souris[0]-W/2)/W:0,py=f&&souris?(souris[1]-H/2)/H:0;
 if(!nu)for(const[a,b,c]of etoiles){const x=((a*W-rot*c*1.5-px*30*c)%W+W)%W,y=b*H-py*20*c;cx.globalAlpha=(.15+c*.5)*(f?.65+.35*Math.sin(ts/900+a*40):1);cx.fillStyle=COUL.ink;const k=.5+c*1.1;cx.fillRect(x,y,k,k)}cx.globalAlpha=1;
 let g=cx.createRadialGradient(X,Y,R*.96,X,Y,R*1.42);g.addColorStop(0,mix(COUL.lu,COUL.or,.45)+(nu?'66':'80'));g.addColorStop(.3,COUL.lu+'44');g.addColorStop(1,COUL.lu+'00');cx.globalAlpha=nait;cx.fillStyle=g;cx.beginPath();cx.arc(X,Y,R*1.42,0,7);cx.fill();cx.globalAlpha=1;
 dessineLunes(ts,false);
 const jourz=Math.max(0,S[2]*.5+.5);g=cx.createRadialGradient(X+S[0]*R*.75,Y-S[1]*R*.75,R*.05,X+S[0]*R*.3,Y-S[1]*R*.3,R*1.55);g.addColorStop(0,mix(COUL.g2,mix(COUL.g1,COUL.or,.2),.35+.65*jourz));g.addColorStop(.5,COUL.g2);g.addColorStop(1,mix(COUL.g3,nu?COUL.lu:COUL.bg,.55));
 cx.fillStyle=g;cx.beginPath();cx.arc(X,Y,R,0,7);cx.fill();cx.strokeStyle=COUL.or+'66';cx.lineWidth=1.5;cx.stroke();
 cx.strokeStyle=COUL.or+'1c';cx.lineWidth=1;for(let lo=0;lo<360;lo+=30){cx.beginPath();let up=false;for(let la=-80;la<=80;la+=8){const p=tourne(vec(la,lo));if(p[2]<0){up=false;continue}const q=pix(p);up?cx.lineTo(...q):cx.moveTo(...q);up=true}cx.stroke()}
 const lots=[[mix(COUL.g2,COUL.or,.38),[]],[mix(COUL.g2,COUL.or,.62),[]],[mix(COUL.or,COUL.g2,.12),[]],[mix(COUL.or,COUL.ink,.55),[]],[nu?COUL.or:'#ffdf9a',[]]];
 for(let i=0;i<terre.length;i++){const v=terre[i],p=tourne(v);if(p[2]<.02&&nait==1)continue;let k=1;if(nait<1){const d=Math.max(0,Math.min(1,nait*1.7-hasard(i)*.7)),e=1-(1-d)**3;k=1+(1-e)*(1.2+hasard(i+77)*2.4);if(p[2]<.02&&k<1.02)continue}
  const so=p[0]*S[0]+p[1]*S[1]+p[2]*S[2],q=pix(p,k),nuit=so<-.08;let t=R/340*(1.2+p[2]*1.05);if(souris&&!prise){const d=Math.hypot(q[0]-souris[0],q[1]-souris[1]);if(d<80)t*=1+1.5*(1-d/80)}
  const ville=nuit&&hasard(i+31)>.8;lots[ville?4:nuit?0:so<.15?1:so<.55?2:3][1].push(q[0]-t,q[1]-t,t*2*(ville&&f?.8+.4*Math.sin(ts/700+i):1))}
 for(const[co,l]of lots){cx.fillStyle=co;for(let i=0;i<l.length;i+=3)cx.fillRect(l[i],l[i+1],l[i+2],l[i+2])}
 if(nait==1)arcs.forEach((a,i)=>{const L=a.L.map(tourne),vit=a.vif?4200:7600,tete=(ts/vit+i*.37)%1;cx.lineWidth=1.2;cx.strokeStyle=a.vif?COUL.up+'77':COUL.or+'3c';cx.beginPath();let up=false;for(const p of L){if(cache(p)){up=false;continue}const q=pix(p);up?cx.lineTo(...q):cx.moveTo(...q);up=true}cx.stroke();
  if(f&&a.vif)for(let j=0;j<9;j++){const t=(tete-j*.018)*36;if(t<0)continue;const k=Math.floor(t),u=t-k,p=L[k],n=L[Math.min(36,k+1)],m=[0,1,2].map(z=>p[z]+(n[z]-p[z])*u);if(cache(m))continue;const q=pix(m);cx.globalAlpha=1-j/9;cx.fillStyle=mix(COUL.up,COUL.ink,.4);cx.beginPath();cx.arc(q[0],q[1],2.8-j*.22,0,7);cx.fill()}cx.globalAlpha=1});
 const pris=[];lunes.forEach((l,i)=>{const p=lune(l,i,ts);if(p[2]<0)return;const q=pix(p);cx.font=`700 15px "${POLICES[STYLE.police].f}",system-ui`;const m=cx.measureText(l.n).width+36,k=q[0]+m+14>W?q[0]-m-6:q[0]-22;pris.push([k,q[1],m+12])});
 for(const l of [...pts].sort((a,b)=>(b.n==choisi)-(a.n==choisi))){const p=tourne(vec(l.la,l.lo));if(p[2]<.12||nait<1)continue;const q=pix(p),co=l.ch?COUL.down:l.ok?COUL.up:COUL.mut;cx.fillStyle=co;cx.beginPath();cx.arc(q[0],q[1],l.ch?5:4,0,7);cx.fill();zones.push({x:q[0],y:q[1],k:20,o:l});
  if(f&&(l.ch||l.ok))for(const d of l.ch?[0,.5]:[0]){const k=((ts/1800+l.lo/60+d)%1+1)%1;cx.globalAlpha=1-k;cx.strokeStyle=co;cx.lineWidth=1.5;cx.beginPath();cx.arc(q[0],q[1],5+k*(l.ch?28:16),0,7);cx.stroke()}cx.globalAlpha=1;
  cx.font=`600 14px "${POLICES[STYLE.police].f}",system-ui`;const m=cx.measureText(l.n).width+18,x=q[0]+m+14>W?q[0]-m-26:q[0];if(l.n==choisi){cx.strokeStyle=COUL.ink;cx.lineWidth=2;cx.beginPath();cx.arc(q[0],q[1],10,0,7);cx.stroke()}if(p[2]<.36||pris.some(z=>Math.abs(z[1]-q[1])<27&&x<z[0]+z[2]+8&&z[0]<x+m+8))continue;pris.push([x,q[1],m]);etiquette(l.n,q[0],q[1],co);zones.push({x:x+11+m/2,y:q[1],k:16,w:m/2,o:l})}
 dessineLunes(ts,true);
 ondes=ondes.filter(o=>ts-o.t<1900);for(const o of ondes)for(const d of[0,170,340]){const k=(ts-o.t-d)/1500;if(k<0||k>1)continue;cx.globalAlpha=(1-k)*.8;cx.strokeStyle=o.co;cx.lineWidth=3*(1-k)+.5;cx.beginPath();cx.arc(X,Y,R*(1+(1-(1-k)**3)*.75),0,7);cx.stroke()}
 eclats=eclats.filter(e=>ts-e.t<1700);for(const e of eclats){const k=(ts-e.t)/1700;cx.globalAlpha=1-k;cx.fillStyle=e.co;const s=e.k*(1-k*.6);cx.fillRect(X+e.x*(1-(1-k)**2),Y+e.y*(1-(1-k)**2)+k*k*90,s,s)}cx.globalAlpha=1}
function boucle(ts){requestAnimationFrame(boucle);if(!visible||document.hidden||!STYLE.globe)return;const f=fx();if(lent>14&&(saute=!saute))return;const dt=Math.min(60,ts-dernier);dernier=ts;
 if(cible){const k=f?1-Math.exp(-dt/240):1,d=((cible[0]-rot)%360+540)%360-180;rot+=d*k;ti+=(cible[1]-ti)*k;sale=true;if(Math.abs(d)<.05&&Math.abs(cible[1]-ti)<.05)cible=null;vx=0;repos=ts+9e3}
 else if(!prise&&f){const base=ts<repos?0:.006;vx+=(base-vx)*Math.min(1,dt/900);rot+=vx*dt;ti+=vt*dt;vt*=Math.exp(-dt/300);if(ts>repos)ti+=(18-ti)*dt/4e3;ti=Math.max(-65,Math.min(65,ti))}
 if(!f&&!sale)return;sale=false;const t=performance.now();dessin(ts);lent+=(performance.now()-t-lent)*.05}
const lieu=e=>{const b=cv.getBoundingClientRect(),z=cv.clientWidth/b.width;return[(e.clientX-b.left)*z,(e.clientY-b.top)*z]},vise=p=>[...zones].reverse().find(z=>Math.abs(p[1]-z.y)<=z.k&&Math.abs(p[0]-z.x)<=(z.w||z.k))?.o,dedans=p=>Math.hypot(p[0]-X,p[1]-Y)<R*1.05;
cv.onpointerdown=e=>{const p=lieu(e);if(!dedans(p)&&!vise(p))return;prise={x:p[0],y:p[1],rot,ti,t:performance.now(),d:0,px:p[0],py:p[1]};cible=null;vx=vt=0;cv.setPointerCapture(e.pointerId)};
cv.onpointermove=e=>{const p=lieu(e);souris=e.pointerType=='touch'?null:p;if(prise){const n=performance.now(),dt=Math.max(1,n-prise.t);prise.d=Math.max(prise.d,Math.hypot(p[0]-prise.x,p[1]-prise.y));rot=prise.rot+(p[0]-prise.x)/R*57;ti=Math.max(-65,Math.min(65,prise.ti+(p[1]-prise.y)/R*57));vx=vx*.6+(p[0]-prise.px)/R*57/dt*.4;vt=vt*.6+(p[1]-prise.py)/R*57/dt*.4;prise.t=n;prise.px=p[0];prise.py=p[1]}
 cv.style.cursor=prise?'grabbing':vise(p)?'pointer':dedans(p)?'grab':'';sale=true};
const lache=e=>{if(!prise)return;const c=prise.d<7;if(performance.now()-prise.t>90)vx=vt=0;prise=null;repos=dernier+2500;if(c&&e.type=='pointerup'){const o=vise(lieu(e));if(o)clic(o)}sale=true};
cv.onpointerup=cv.onpointercancel=lache;cv.onpointerleave=()=>{souris=null;sale=true};
new IntersectionObserver(e=>visible=e[0].isIntersecting).observe(cv);new ResizeObserver(()=>sale=true).observe(cv);
return{
 pret(monde,surClic){for(let i=0;i<monde.length;i+=2)terre.push(vec(monde[i],monde[i+1]));clic=surClic;naissance=performance.now();requestAnimationFrame(boucle)},
 lieux(l){pts=l;const v=l.filter(p=>!p.ch).sort((a,b)=>a.lo-b.lo);arcs=v.map((p,i)=>{const n=v[(i+1)%v.length];return{L:arc(vec(p.la,p.lo),vec(n.la,n.lo)),vif:p.ok||n.ok}});sale=true},
 marches(l){lunes=l.map((x,i)=>({...lunes[i],...x}));sale=true},
 vers(la,lo,n){choisi=n;cible=[-lo,Math.max(-50,Math.min(50,la*.8))];sale=true},
 onde(co,sym){if(!fx())return;const t=performance.now();ondes.push({t,co});const l=lunes.find(x=>x.sym==sym);if(l)l.flash=t},
 fete(){if(!fx())return;const t=performance.now();for(let i=0;i<70;i++){const a=hasard(i+t)*7,d=R*(.7+hasard(i*3+t));eclats.push({t,co:i%3?COUL.or:COUL.up,x:Math.cos(a)*d,y:Math.sin(a)*d,k:3+hasard(i+9)*5})}},
 oublie(){choisi=null;sale=true},
 repeindre(){sale=true}}})();
