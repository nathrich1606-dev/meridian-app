/* Thèmes de Meridian. Trois couleurs suffisent : fond, accent, lueur. Le reste est calculé pour rester lisible. */
const THEMES={
 bordeaux:{n:'Bordeaux',bg:'#16080d',acc:'#ffb38a',lu:'#7a2838'},
 lingot:{n:'Lingot',bg:'#14100a',acc:'#f3c65a',lu:'#7a5714'},
 abysse:{n:'Abysse',bg:'#04161c',acc:'#6fe3e1',lu:'#0d5563'},
 emeraude:{n:'Émeraude',bg:'#07150f',acc:'#c9ee8a',lu:'#17573d'},
 orchidee:{n:'Orchidée',bg:'#160a1a',acc:'#ff9ed2',lu:'#6a2470'},
 onyx:{n:'Onyx',bg:'#000000',acc:'#ffffff',lu:'#3c3c40'},
 ivoire:{n:'Ivoire',bg:'#fbf8f1',acc:'#8c5a08',lu:'#ecd9ab'},
 glacier:{n:'Glacier',bg:'#ffffff',acc:'#1646c9',lu:'#b9d3ff'}};
const POLICES={
 archivo:{n:'Archivo',f:'Archivo',u:'Archivo:wdth,wght@62..125,300..800',k:1},
 sora:{n:'Sora',f:'Sora',u:'Sora:wght@300..800',k:.9},
 manrope:{n:'Manrope',f:'Manrope',u:'Manrope:wght@300..800',k:1},
 outfit:{n:'Outfit',f:'Outfit',u:'Outfit:wght@300..800',k:1.02},
 playfair:{n:'Playfair',f:'Playfair Display',u:'Playfair+Display:wght@400..800',k:1},
 orbitron:{n:'Orbitron',f:'Orbitron',u:'Orbitron:wght@400..800',k:.78},
 mono:{n:'JetBrains Mono',f:'JetBrains Mono',u:'JetBrains+Mono:wght@300..800',k:.82}};
const DEFAUT={theme:'bordeaux',perso:{bg:'#101820',acc:'#ffcf6e',lu:'#2c5a78'},police:'archivo',taille:'1',coins:'doux',globe:true,espace:'auto',effets:true,son:false};
const STYLE=(()=>{let s={};try{s=JSON.parse(localStorage.getItem('meridian-style'))||{}}catch{}
 const r={...DEFAUT,...s,perso:{...DEFAUT.perso,...s.perso}};for(const k in r.perso)if(!/^#[0-9a-f]{6}$/i.test(r.perso[k]))r.perso[k]=DEFAUT.perso[k];
 if(!THEMES[r.theme]&&r.theme!='perso')r.theme='bordeaux';if(!POLICES[r.police])r.police='archivo';return r})();
const rvb=h=>[1,3,5].map(i=>parseInt(h.slice(i,i+2),16)),hex=a=>'#'+a.map(x=>Math.round(x).toString(16).padStart(2,'0')).join('');
const mix=(a,b,p)=>{a=rvb(a);b=rvb(b);return hex(a.map((x,i)=>x+(b[i]-x)*p))};
const lum=h=>{const[r,g,b]=rvb(h).map(x=>(x/=255)<=.04045?x/12.92:((x+.055)/1.055)**2.4);return .2126*r+.7152*g+.0722*b};
const ctr=(a,b)=>{a=lum(a);b=lum(b);return(Math.max(a,b)+.05)/(Math.min(a,b)+.05)};
const lisible=(c,bg,ink,min)=>{for(let i=0;i<20&&ctr(c,bg)<min;i++)c=mix(c,ink,.12);return c};
let COUL={};
function police(k){const id='f-'+k;if(!document.getElementById(id)){const l=document.createElement('link');l.id=id;l.rel='stylesheet';l.href='https://fonts.googleapis.com/css2?family='+POLICES[k].u+'&display=swap';document.head.append(l)}}
function applique(){const t=STYLE.theme=='perso'?STYLE.perso:THEMES[STYLE.theme],clair=ctr(t.bg,'#000000')>ctr(t.bg,'#ffffff'),base=clair?'#17110d':'#fffaf5',ink=mix(base,t.acc,.05);
 const bg2=mix(t.bg,t.acc,clair?.05:.045),bg3=mix(t.bg,t.lu,clair?.4:.42),pire=clair?(lum(bg3)<lum(t.bg)?bg3:t.bg):(lum(bg3)>lum(t.bg)?bg3:t.bg),acc=lisible(t.acc,pire,ink,4.5);
 COUL={bg:t.bg,bg2,bg3,ink:lisible(ink,pire,clair?'#000000':'#ffffff',7),mut:lisible(mix(ink,t.bg,.38),pire,ink,4.6),line:mix(t.bg,acc,.26),or:acc,sur:ctr(acc,'#140a06')>ctr(acc,'#ffffff')?'#140a06':'#ffffff',bot:acc,hold:lisible(mix(ink,t.bg,.5),pire,ink,3.2),
  up:lisible(clair?'#0b7a4b':'#6fe0b0',pire,ink,4.5),down:lisible(clair?'#c01f35':'#ff7d88',pire,ink,4.5),lu:t.lu,g1:mix(t.lu,clair?'#ffffff':acc,.08),g2:mix(t.bg,t.lu,.55),g3:mix(t.bg,t.lu,.22)};
 const R=document.documentElement;for(const k in COUL)R.style.setProperty('--'+k,COUL[k]);R.style.colorScheme=clair?'light':'dark';
 const p=POLICES[STYLE.police];police(STYLE.police);R.style.setProperty('--police',`"${p.f}"`);R.style.setProperty('--k',p.k);
 R.style.setProperty('--r',{droit:'0px',doux:'14px',rond:'26px'}[STYLE.coins]||'14px');R.style.setProperty('--rb',{droit:'0px',doux:'99px',rond:'99px'}[STYLE.coins]||'99px');R.style.setProperty('--z',STYLE.taille);
 R.classList.toggle('sans-globe',!STYLE.globe);R.classList.toggle('fx',STYLE.effets&&!matchMedia('(prefers-reduced-motion:reduce)').matches);document.querySelector('meta[name=theme-color]')?.setAttribute('content',t.bg)}
function garde(){try{localStorage.setItem('meridian-style',JSON.stringify(STYLE))}catch{}}
applique();
