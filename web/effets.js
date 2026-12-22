/* Les effets : boutons aimantés, cartes inclinées, compteurs, ruban de bourse, sons, transitions. Tout s'éteint avec le réglage « Effets ». */
const Fx=(()=>{
const R=document.documentElement,on=()=>R.classList.contains('fx'),$=i=>document.getElementById(i),INCL='.mar button,.th button,.pal>div',PLAT='.el>button,summary,.ch';
let actif=null;const oublie=()=>{if(actif){for(const v of['--tx','--ty','--rx','--ry'])actif.style.removeProperty(v);actif=null}};
addEventListener('pointermove',e=>{if(!on()||e.pointerType=='touch')return;const b=e.target.closest?.('button:not(:disabled),nav a,.pal>div');if(b!=actif)oublie();if(!b)return;actif=b;const q=b.getBoundingClientRect(),x=(e.clientX-q.left)/q.width,y=(e.clientY-q.top)/q.height,s=b.style;s.setProperty('--mx',x*100+'%');s.setProperty('--my',y*100+'%');
 if(b.matches(INCL)){s.setProperty('--ry',(x-.5)*11+'deg');s.setProperty('--rx',(.5-y)*11+'deg')}else if(!b.matches(PLAT)){s.setProperty('--tx',(x-.5)*10+'px');s.setProperty('--ty',(y-.5)*8+'px')}},{passive:true});
document.addEventListener('pointerleave',oublie);
addEventListener('pointerdown',e=>{const b=e.target.closest?.('button:not(:disabled)');if(!b||!on())return;const q=b.getBoundingClientRect(),o=document.createElement('span'),z=b.offsetWidth/q.width;o.className='rond';o.style.left=(e.clientX-q.left)*z+'px';o.style.top=(e.clientY-q.top)*z+'px';o.onanimationend=()=>o.remove();b.append(o)},{passive:true});
addEventListener('click',e=>{if(e.target.closest?.('button,nav a,summary'))son('tic')});
/* sons, coupés au départ */
let ac;function son(k){if(!STYLE.son)return;try{ac||=new AudioContext();ac.resume();const n={tic:[[1250,0,.035,.03]],ordre:[[523,0,.25,.07],[784,.09,.35,.07]],gain:[[523,0,.2,.07],[659,.09,.2,.07],[784,.18,.2,.07],[1047,.27,.5,.08]],perte:[[392,0,.25,.06],[311,.12,.4,.06]]}[k];for(const[f,d,l,v]of n){const o=ac.createOscillator(),g=ac.createGain(),t=ac.currentTime+d;o.type=k=='tic'?'triangle':'sine';o.frequency.value=f;g.gain.setValueAtTime(v,t);g.gain.exponentialRampToValueAtTime(.0001,t+l);o.connect(g).connect(ac.destination);o.start(t);o.stop(t+l)}}catch{}}
/* un nombre qui roule jusqu'à sa nouvelle valeur */
const nb=new WeakMap();function compteur(el,v,f){const a=nb.get(el);if(a?.v===v)return;if(a)cancelAnimationFrame(a.id);const de=a?.vu??v,e={v,vu:de};nb.set(el,e);if(!on()||de==v||document.hidden){el.textContent=f(v);e.vu=v;return}
 el.classList.remove('monte','descend');void el.offsetWidth;el.classList.add(v>de?'monte':'descend');const t0=performance.now(),pas=t=>{const k=Math.min(1,Math.max(0,(t-t0)/900));e.vu=de+(v-de)*(1-(1-k)**4);el.textContent=f(e.vu);if(k<1)e.id=requestAnimationFrame(pas)};e.id=requestAnimationFrame(pas)}
const html=new WeakMap();function pose(el,h){if(html.get(el)===h)return false;html.set(el,h);el.innerHTML=h;return true}
/* met à jour une carte sans toucher à sa courbe ni à ce qui n'a pas changé */
function retouche(vieux,h){const t=document.createElement('template');t.innerHTML=h;const n=[...t.content.firstElementChild.children];[...vieux.children].forEach((a,i)=>{if(n[i]&&a.tagName!='svg'&&a.outerHTML!=n[i].outerHTML)a.replaceWith(n[i])})}
function passage(genre,fait,e){if(!on()||!document.startViewTransition||document.hidden)return fait();if(genre=='cercle'){const x=e?.clientX||innerWidth/2,y=e?.clientY||innerHeight/2;R.style.setProperty('--vx',x+'px');R.style.setProperty('--vy',y+'px');R.style.setProperty('--vr',Math.hypot(Math.max(x,innerWidth-x),Math.max(y,innerHeight-y))+'px')}
 R.dataset.vt=genre;const t=document.startViewTransition(fait);t.ready.catch(()=>{});t.finished.catch(()=>{}).finally(()=>delete R.dataset.vt)}
function curseur(){const a=document.querySelector('nav a[aria-current]'),g=$('gliss');if(!a)return;g.style.width=a.offsetWidth+'px';g.style.translate=a.offsetLeft+'px 0'}
new ResizeObserver(curseur).observe(document.querySelector('nav'));
let fin;function annonce(titre,texte,co){const a=$('annonce');a.innerHTML='';const b=document.createElement('b'),s=document.createElement('span');b.textContent=titre;s.textContent=texte;a.append(b,s);a.style.setProperty('--co',co);a.classList.add('la');clearTimeout(fin);fin=setTimeout(()=>a.classList.remove('la'),9000)}
return{on,son,compteur,pose,retouche,passage,curseur,annonce}})();
