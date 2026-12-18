"""Synthetic reference plant for the accompanying ROM specification. SI except deg C.
Requires numpy and scipy. Run directly to reproduce reference cases and residuals.
No calibration or external simulator validation is implied.
Infeasible means rejected by the declared domain/root-search policy, not a global certificate.
"""
from dataclasses import dataclass, replace
import numpy as np
from scipy.optimize import brentq, minimize_scalar
from scipy.integrate import quad
from rom_dynamics import solute_step

CA, CW, RHO, PATM = 1006., 4180., 1000., 101325.
UA0, KA0 = 700000., 1800. # W/K; kg dry air/s (effective transfer coefficient times area)
DT, V, CM, C0, TM = 3600.,150.,.1,.4,20.
TOL=1e-9
class Infeasible(ValueError): pass
class NumericalFailure(RuntimeError): pass
@dataclass(frozen=True)
class Case:
    p0: float=1e7; tsa: float=24.; ts: float=12.; tc: float=29.
    ratio: float=1.05; n: int=3; mcw: float=600.; tdb: float=32.; twb: float=25.
    blow: float=5. # m3/h

def root(fn,lo,hi,name):
    a,b=fn(lo),fn(hi)
    if not np.isfinite(a) or not np.isfinite(b): raise Infeasible(f"{name}: unsupported bracket endpoints")
    if a*b>0: raise Infeasible(f'{name}: no bracketed root on [{lo}, {hi}]')
    return brentq(fn,lo,hi,xtol=1e-10,rtol=1e-13)
def ck(condition,label):
    if not condition: raise Infeasible(label)
def eps(ua,ca,cb):
    cmin,cmax=sorted([ca,cb]); ntu=ua/cmin; cr=cmin/cmax
    if abs(1-cr)<1e-9: return ntu/(1+ntu)
    e=np.exp(-ntu*(1-cr)); return -np.expm1(-ntu*(1-cr))/(1-cr*e)
def ws(t):
    ps=610.94*np.exp(17.625*t/(t+243.04)); return .62198*ps/(PATM-ps)
def h(t,w): return 1006*t+w*(2501000+1860*t)
def hs(t): return h(t,ws(t))
def hl(t): return CW*t

def solve(c, *, concentration=C0, dt=DT, makeup_concentration=CM):
    ck(np.isfinite(dt) and dt>0 and np.isfinite(concentration) and 0<=concentration<=.5 and np.isfinite(makeup_concentration) and makeup_concentration>=0, "initial chemistry/time domain")
    p0,tsa,ts,tc,r,n,mcw,tdb,twb,b=c.p0,c.tsa,c.ts,c.tc,c.ratio,c.n,c.mcw,c.tdb,c.twb,c.blow/3600
    ck(6e6<=p0<=1e7 and 20<=tsa<=26 and 10<=ts<=16 and 20<=tc<=34 and .95<=r<=1.2 and n in (1,2,3) and 150<=mcw<=600 and 150<=mcw/n<=250 and 15<=tdb<=38 and 10<=twb<=30 and twb<=tdb and 0<=b<=10/3600,'input domain')
    def flowfac(t): return 1+.03*(t-24)
    def itp(t): return p0*(1+.04*(flowfac(t)**3-1)+.001*(t-24))
    def itm(t): return 830*(p0/1e7)*flowfac(t)
    tin=tsa if r>=1 else root(lambda t:t-tsa-(1-r)/r*itp(t)/(itm(t)*CA),tsa,27,'server inlet')
    pit=itp(tin); mit=itm(tin); qit=pit; ma=r*mit; rec=max(mit-ma,0); byp=max(ma-mit,0)
    tex=tin+qit/(mit*CA); tra=((mit-rec)*tex+byp*tsa)/ma
    pfa=5e5*(ma/871.5)**3; tci=tra+pfa/(ma*CA); qcoil=ma*CA*(tci-tsa)
    ck(20<=tin<=27 and 400<=ma<=1100 and pfa<=1e6 and ts>=9,'air/coil caps')
    def coil(m):
        ua=UA0/(.75*(ma/871.5)**(-.65)+.25*(m/420)**(-.8))
        return eps(ua,ma*CA,m*CW)*min(ma*CA,m*CW)*(tci-ts)
    mchw=root(lambda m:coil(m)-qcoil,100,600,'CRAH coil')
    tco=ts+qcoil/(mchw*CW)
    head=250000+1.1e6*(mchw/RHO)**2; pchw=(mchw/RHO)*head/.8; hchw=.8*pchw
    tr=tco+hchw/(mchw*CW); qch=mchw*CW*(tr-ts); pl=qch/(4e6*n)
    ck(head<=700000 and pchw<=6e5 and .25<=pl<=1 and 100<=mchw/n<=220,'CHW pump/chiller caps')
    def chp(t): return qch/6.5*(t+6-ts)/28*(1+.3*(pl-.9)**2)
    tcond=root(lambda t:tc+(qch+chp(t))/(mcw*CW)-t,tc,42,'condenser')
    pch=chp(tcond); qcond=qch+pch; pcw=(mcw/RHO)*200000/.8; hcw=.8*pcw
    qrej=qcond+hcw; tcr=tc+qrej/(mcw*CW)
    ck(10<=tcond+6-ts<=40 and 20<=tcond<=42 and pcw<=2e5 and tc>twb and 0<tc<tcr<50,'CW/lift/tower caps')
    win=(hs(twb)-ws(twb)*hl(twb)-CA*tdb)/(2501000+1860*tdb-hl(twb)); hin=h(tdb,win)
    drift=1e-5*mcw/RHO; f=b+drift
    ck(0<=win<=ws(tdb)+1e-12,'inlet humidity')
    def tower(s,strict=True):
        mda=800*s
        def evap(t): return mda*(ws(t)-win)/RHO
        def balance(t): return mda*(hs(t)-hin)-qrej-RHO*((evap(t)+f)*hl(TM)-f*hl(tc))
        # Saturated exit solve over declared property range; infeasible pinch handled below.
        try:
            tout=root(balance,0.001,49.999,'tower outlet')
        except Infeasible:
            if strict: raise
            return np.inf,None
        e=evap(tout); makeup=e+f; qa=mda*(hs(tout)-hin)
        def drive(x): return hs(tc+x*(tcr-tc))-(hin+x*qa/mda)
        opt=minimize_scalar(drive,bounds=(0,1),method='bounded',options={'xatol':1e-12})
        pinch=min(drive(0),drive(1),opt.fun)
        # Nonpositive driving potential cannot transmit positive duty; use sign for bracketing only.
        if pinch<=0 or qa<=0:
            if strict: raise Infeasible('tower enthalpy pinch')
            return np.inf,None
        required=qa*quad(lambda x:1/drive(x),0,1,epsabs=1e-12,epsrel=1e-10)[0]
        available=KA0*s**.8*(mcw/600)**.2
        return required-available,(mda,tout,e,makeup,qa,pinch,required,available)
    # Scan to find feasible sign change: infinite residual means thermally infeasible low airflow.
    grid=np.linspace(.2,1,161); prev=grid[0]; prevval=tower(prev,False)[0]; st=None
    if abs(prevval)<1e-7: st=prev
    for ss in grid[1:]:
        if st is not None: break
        val=tower(ss,False)[0]
        if np.isfinite(val) and val<=0 and prevval>=0:
            if not np.isfinite(prevval):
                # Approach the support boundary from a finite point; never pass
                # an infinite endpoint into Brent or invent a penalty residual.
                bad,good=prev,ss
                for _ in range(30):
                    mid=(bad+good)/2
                    rmid=tower(mid,False)[0]
                    if not np.isfinite(rmid): bad=mid
                    elif rmid>=0:
                        prev,prevval=mid,rmid
                        break
                    else: good=mid
                if not np.isfinite(prevval): raise Infeasible("tower fan: no finite sign bracket found")
            def finite_residual(x):
                val=tower(x,False)[0]
                if not np.isfinite(val): raise NumericalFailure('tower: unsupported point inside finite bracket')
                return val
            st=brentq(finite_residual,prev,ss,xtol=1e-12,rtol=1e-13); break
        prev,prevval=ss,val
    if st is None: raise Infeasible('tower fan: no supported setpoint root')
    _,(mda,tout,e,makeup,qa,pinch,req,avail)=tower(st); ptf=150000*st**3
    ck(twb<=tout<=tcr and e>=0 and 0<=makeup<=40/3600,'tower air/water caps')
    c1,cmean,removed=solute_step(concentration,V,makeup_concentration,makeup,f,dt)
    ck(0<=c1<=.5,'chemistry cap')
    pd=1e5+.02*pit+3e-9*pit**2; pg=pit+pd+pfa+pchw+pcw+pch+ptf+1e5
    ck(pg<=16e6,'service cap')
    # Evaluate the listed scalar defining equations using full-precision solved values. Residual scales are fixed SI magnitudes.
    rows=[]
    def res(name,lhs,rhs,scale): rows.append((name,lhs-rhs,abs(lhs-rhs)/scale))
    res('A1 IT power',pit,itp(tin),1e7);res('A2 server airflow',mit,itm(tin),1e3);res('A3 IT heat',qit,pit,1e7)
    res('B1 CRAH airflow',ma,r*mit,1e3);res('B2 recirculation',rec,max(mit-ma,0),1e3);res('B3 bypass',byp,max(ma-mit,0),1e3)
    res('B4 inlet mixing',mit*tin,(mit-rec)*tsa+rec*tex,1e4);res('B5 exhaust',tex,tin+qit/(mit*CA),10);res('B6 return',tra,((mit-rec)*tex+byp*tsa)/ma,10);res('B7 fan power',pfa,5e5*(ma/871.5)**3,1e6);res('B8 coil inlet',tci,tra+pfa/(ma*CA),10)
    res('C1 air duty',qcoil,ma*CA*(tci-tsa),1e7);res('C2 HX duty',qcoil,coil(mchw),1e7);res('C3 coil water outlet',tco,ts+qcoil/(mchw*CW),10)
    res('D1 CHW pump',pchw,(mchw/RHO)*(250000+1.1e6*(mchw/RHO)**2)/.8,1e6);res('D2 CHW pump heat',hchw,.8*pchw,1e6);res('D3 return',tr,tco+hchw/(mchw*CW),10)
    res('E1 evaporator duty',qch,mchw*CW*(tr-ts),1e7);res('E2 PLR',pl,qch/(4e6*n),1);res('E3 chiller power',pch,chp(tcond),1e7);res('E4 condenser duty',qcond,qch+pch,1e7);res('E5 condenser outlet',tcond,tc+qcond/(mcw*CW),10)
    res('F1 CW pump',pcw,(mcw/RHO)*200000/.8,1e6);res('F2 CW pump heat',hcw,.8*pcw,1e6);res('F3 rejection',qrej,qcond+hcw,1e7);res('F4 tower inlet',tcr,tc+qrej/(mcw*CW),10)
    res('G1 tower transfer',req,avail,1e3);res('G2 dry-air flow',mda,800*st,1e3);res('G3 tower fan',ptf,150000*st**3,1e6)
    res('H1 inlet humidity',win,(hs(twb)-ws(twb)*hl(twb)-CA*tdb)/(2501000+1860*tdb-hl(twb)),.02);res('H2 inlet enthalpy',hin,h(tdb,win),1e5);res('H3 drift',drift,1e-5*mcw/RHO,.01);res('H4 liquid discharge',f,b+drift,.01);res('H5 makeup',makeup,e+f,.01);res('H6 air energy',qa,qrej+RHO*(makeup*hl(TM)-f*hl(tc)),1e7);res('H7 evaporation',e,mda*(ws(tout)-win)/RHO,.01)
    res('I1 solute',c1,concentration*np.exp(-f*dt/V)+makeup_concentration*makeup/f*(-np.expm1(-f*dt/V)) if f>0 else concentration+dt*makeup_concentration*makeup/V,1)
    res('J1 distribution',pd,1e5+.02*pit+3e-9*pit**2,1e6);res('J2 grid',pg,pit+pd+pfa+pchw+pcw+pch+ptf+1e5,1e7)
    if len(rows)!=39 or not all(np.isfinite(row[2]) and row[2]<TOL for row in rows):
        raise NumericalFailure("equation residual audit failed")
    res('K1 independent air balance',qcoil,pit+pfa,1e7);res('K2 independent CHW balance',qch,qcoil+hchw,1e7);res('K3 independent total thermal balance',qrej,pit+pfa+hchw+pch+hcw,1e7)
    res("K4 water level",makeup,e+f,.01)
    res("K5 integrated solute",V*(c1-concentration),dt*makeup_concentration*makeup-removed,V)
    if not all(np.isfinite(row[2]) and row[2]<TOL for row in rows):
        raise NumericalFailure("balance residual audit failed")
    return dict(pit=pit,mit=mit,ma=ma,tin=tin,tex=tex,tra=tra,tci=tci,qcoil=qcoil,mchw=mchw,tr=tr,pchw=pchw,hchw=hchw,qch=qch,pl=pl,pch=pch,pcw=pcw,hcw=hcw,tcond=tcond,tcr=tcr,qrej=qrej,st=st,ptf=ptf,mda=mda,win=win,tout=tout,e=e*3600,drift=drift*3600,b=b*3600,makeup=makeup*3600,c1=c1,pd=pd,pg=pg,pue=pg/pit,wue=makeup*3.6e9/pit,qa=qa,pinch=pinch,latent=RHO*e*(2501000-2320*tout)/qrej),rows

CASES={'design':Case(),'recirculation':replace(Case(),ratio=.95),'cool_part_load':Case(p0=6.5e6,n=2,mcw=400,tdb=20,twb=14,tc=24,ts=13),'infeasible':replace(Case(),ts=16)}
if __name__=='__main__':
    for name,c in CASES.items():
        print('\n',name)
        try:
            out,rows=solve(c)
            if name=='infeasible': raise AssertionError('expected rejection')
            for k,v in out.items(): print(f'{k:10s} {v:.10g}')
            print('max scaled residual',max(x[2] for x in rows))
            for name2,raw,scaled in rows: print(f'{name2:30s} {raw: .3e} {scaled:.3e}')
        except Infeasible as e:
            if name!='infeasible': raise
            print('Expected rejection:',e)
