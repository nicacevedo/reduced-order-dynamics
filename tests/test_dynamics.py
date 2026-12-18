"""Independent analytic/quadrature checks; no fitted facility parameters."""
import math
import unittest
import numpy as np
from scipy.integrate import quad, solve_ivp
from rom_dynamics import (lag_step, thermal_step, inventory_lag_step, delay_weights,
                          pending_energy, fir_step, fopdt_step, solute_step, PlugFlowPipe)

class DynamicsTests(unittest.TestCase):
    def close(self, actual, expected, scale=1, tol=2e-10):
        self.assertLessEqual(abs(actual-expected)/max(scale,abs(expected)),tol,
                             f"{actual} != {expected}")

    def test_lag_against_quadrature(self):
        for dt in (300.,1800.,3600.):
            r0,v,tau=2.,7.,520.
            endpoint,mean=lag_step(r0,v,tau,dt)
            r=lambda t:v+(r0-v)*math.exp(-t/tau)
            self.close(endpoint,r(dt))
            self.close(mean,quad(r,0,dt)[0]/dt)

    def test_scalar_thermal_against_ivp(self):
        for G in (0.,1e-8,1e5):
            C,T,Tin,H,dt=2e8,25.,13.,2e6,1800.
            actual,mean=thermal_step(T,C,G,Tin,H,dt)
            ode=solve_ivp(lambda t,y:[(G*(Tin-y[0])+H)/C,y[0]],(0,dt),[T,0],
                          rtol=1e-11,atol=1e-12)
            self.close(actual,ode.y[0,-1])
            self.close(mean,ode.y[1,-1]/dt)
            self.close(C*(actual-T)/dt,G*(Tin-mean)+H,1e6)

    def test_backward_euler_limit_counterexample(self):
        end,_=lag_step(20,25,1,2)
        be=(20+2*25)/3
        self.assertLess(be,24)
        self.assertGreater(end,24)

    def test_inventory_time_constant_switch_and_stagnation(self):
        S=8e6
        for v,tau,dt in [(1e5,200,300),(2e5,math.inf,100),(0,80,500),(0,1000,3600)]:
            old=S
            S,q=inventory_lag_step(S,v,tau,dt)
            self.close(S-old,dt*(v-q),1e8)
            self.assertGreaterEqual(S,0)
            self.assertGreaterEqual(q,0)
            if math.isinf(tau):
                self.assertEqual(q,0)
            else:
                expected=old*math.exp(-dt/tau)+tau*v*(-math.expm1(-dt/tau))
                self.close(S,expected,1e8)

    def test_fractional_delay_against_explicit_overlap(self):
        v=[2,5,11,13,17,29]
        for dt in (300,1800,3600):
            for d in (0.,450.,7200.):
                w=delay_weights(d,dt)
                history=(1.,)*(len(w)-1)
                old=pending_energy(w,history,dt)
                for k,value in enumerate(v):
                    def held(t):
                        i=math.floor(t/dt)
                        return 1. if i<0 else v[i]
                    a=k*dt-d; b=(k+1)*dt-d
                    cuts=[a]+[n*dt for n in range(math.floor(a/dt)+1,math.ceil(b/dt)) if a<n*dt<b]+[b]
                    expected=sum((r-l)*held((l+r)/2) for l,r in zip(cuts,cuts[1:]))/dt
                    history,mean,S=fir_step(w,history,value,dt)
                    self.close(mean,expected)
                    self.close(S-old,dt*(value-mean),dt*max(v))
                    old=S

    def test_fir_pulse_tail_and_initialization(self):
        w=(.2,.1,.4,.3); hist=(5.,3.,2.); dt=300.
        old=pending_energy(w,hist,dt)
        self.close(old,dt*(.1*5+.4*(5+3)+.3*(5+3+2)))
        total_out=0.
        inputs=[20.,0.,0.,0.,0.]
        for v in inputs:
            hist,out,S=fir_step(w,hist,v,dt)
            total_out+=dt*out
        self.close(S,0.)
        self.close(total_out,old+dt*sum(inputs))

    def test_fopdt_same_physics_at_three_decision_steps(self):
        # Input steps at t=0; physical delay 450 s and lag 520 s; same final time.
        d,tau,H=450.,520.,7200.
        exact_final=1-math.exp(-(H-d)/tau)
        exact_integral=(H-d)-tau*(1-math.exp(-(H-d)/tau))
        for dt in (300.,1800.,3600.):
            n=math.floor(d/dt); alpha=d/dt-n
            r=0.; area=0.
            for k in range(int(H/dt)):
                older=float(k-n-1>=0); newer=float(k-n>=0)
                r,q=fopdt_step(r,older,newer,alpha,tau,dt)
                area+=q*dt
            self.close(r,exact_final)
            self.close(area,exact_integral)
            self.close(H-area,d+tau*r,H)  # pipe + lag pending energy

    def test_variable_flow_parcels(self):
        pipe=PlugFlowPipe(5.,10.)
        for flow,h,dt,expected in [(1.,30.,2.,20.),(0.,99.,9.,0.),
                                  (1.,50.,2.,20.),(1.,70.,2.,40.),
                                  (2.,90.,5.,800.)]:
            # Explicit displaced volumes independently calculated below.
            old=pipe.energy
            q,new=pipe.step(flow,h,dt)
            self.close(new-old,dt*(flow*h-q),1000.)
            self.close(sum(v for v,_ in pipe.parcels),5.)
            if flow==0:
                self.assertEqual(new,old)
            if (flow,h,dt)==(2.,90.,5.):
                # Before flush: 1 m3 at 30, 2 at 50, 2 at 70; five new m3 pass through.
                expected=30+100+140+450
            self.close(q*dt,expected,1000.)

    def test_chemistry_against_ivp(self):
        for F in (0.,1e-12,5/3600):
            V,c,cM,M,dt=150.,.4,.1,30/3600,3600.
            end,mean,removed=solute_step(c,V,cM,M,F,dt)
            ode=solve_ivp(lambda t,y:[(cM*M-F*y[0])/V,F*y[0]],(0,dt),[c,0.],
                          rtol=1e-11,atol=1e-12)
            self.close(end,ode.y[0,-1])
            self.close(removed,ode.y[1,-1])
            self.close(V*(end-c),dt*cM*M-removed,10)
            self.assertGreaterEqual(mean,min(c,end)-1e-12)
            self.assertLessEqual(mean,max(c,end)+1e-12)

    def test_invalid_inputs(self):
        for fn,args in [(delay_weights,(-1,10)),(lag_step,(1,2,0,10)),
                        (fir_step,((.5,.4),(1,),2,1)),(solute_step,(.4,0,.1,1,1,1))]:
            with self.assertRaises(ValueError):
                fn(*args)
        with self.assertRaises(ValueError):
            PlugFlowPipe(1,1).step(-1,2,1)

if __name__ == '__main__':
    unittest.main(verbosity=2)
