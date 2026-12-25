"""Faut-il ouvrir dès que le seuil est franchi, ou attendre la fin de la bougie de 4 h ? Réponse du test : attendre."""
import sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
import datetime as dt
from bot import historique as H, strategie as S
C=int(dt.datetime(2023,1,1,tzinfo=dt.UTC).timestamp());T=S.MARCHES['tout']
class P(S.Portefeuille):
    """entre des que le cours franchit le seuil pendant la bougie (haut/bas), au lieu d'attendre la cloture"""
    mode=0;I={}
    def tick(s,sym,prix,t,bas=None,ouverture=None,haut=None):
        r=super().tick(sym,prix,t,bas=bas,ouverture=ouverture,haut=haut)
        i=P.I.get(sym)
        if P.mode and i and i[0] and sym not in s.pos and s.etat=='actif' and not r and t>=s.repos_ecl.get(sym,0) and t>=s.repos.get(sym,0):
            _,up,dn,atr=i;R=P.R;sens=0
            if ouverture<up<=haut: sens,niv=1,up
            elif ouverture>dn>=bas: sens,niv=-1,dn
            if sens:
                d=R.ecl_stop*atr;s.prix[sym]=niv
                if s._ouvre(sym,niv,d,t,R.eclaireur*R.part(sym),'intra',R,sens,dict(agite=1,elan=0,actu=0,ecl=True)):
                    st=niv-sens*d
                    if (bas<=st if sens>0 else haut>=st): s._vend(sym,st,t,'stop touché')
                    elif P.mode==2 and (prix-niv)*sens<0: s._vend(sym,prix,t,'faux départ')
            s.prix[sym]=prix
        return r
    def decide(s,sym,ind,t,*a,**k):
        r=super().decide(sym,ind,t,*a,**k);R=P.R
        if ind.pret:
            n=R.ecl_n;b=sum(ind.c[-n+1:])/n;f=lambda c:(b+c*R.ecl_marge*ind.atr)*n/(n-1);P.I[sym]=(sym not in s.pos,f(1),f(-1),ind.atr)
        return r
def init():
    global D; D={s:{b[0]:b for b in H.charge(s)} for s in T}
def un(a):
    m,mg,k,av=a;P.mode=m;P.I={};H.Portefeuille=P;P.R=R=replace(S.NORMALE,risque=.01*k,arret=.1*k,ecl_marge=mg)
    pf,c,h,ar,ex=H.simule(None if av else C,jusqua=C if av else None,donnees=D,syms=T,regles=R)
    return dict(H.mesures(c),n=len(pf.trades)/((c[-1][0]-c[0][0])/2629800),ar=len(ar))
if __name__=='__main__':
    t=time.time();G=[(m,mg,k,av) for k in (1,2) for m in (0,1,2) for mg in (3,) for av in (True,False)]
    with ProcessPoolExecutor(4,initializer=init) as ex:R=dict(zip(G,ex.map(un,G)))
    for g in G:
        if g[3]: print(('attend la cloture','entre tout de suite','tout de suite, sort si faux depart')[g[0]],'marge',g[1],'mises x',g[2],*(f"{z['total']:+.0%} pire {z['pire']:.1%} S{z['sharpe']:.2f} {z['n']:.0f}/mois ar{z['ar']} |" for z in (R[g],R[(*g[:3],False)])))
    print(round(time.time()-t),'s')
