"""Integrated synthetic F1 tests; not external equipment validation."""
import unittest
from dataclasses import replace
import math
from dc_plant import Inputs,Commands,Params,plant_point,check_point,Infeasible
from dc_simulator import Unit,Interval,initial_state,step,run,summarize,commitment,blowdown_command
from verify_dc_reference import CASES,solve
from rom_dynamics import solute_step


def convert(c):
    return Inputs(c.p0,c.tdb,c.twb),Commands(c.tsa,c.ts,c.tc,c.ratio,c.n,c.mcw,c.blow/3600)


def on_units(n=3):
    return tuple(Unit(j<n,3600.) for j in range(3))


def dynamic_params():
    # Synthetic disjoint inventories, total open CW volume 150 m3.
    return Params(v_chw_supply=50,v_chw_return=50,v_cw_supply=75,v_cw_return=75,
                  c_solid=1e8,g_solid=1e5,chw_min_flow_bypass=True)


class SimulatorTests(unittest.TestCase):
    def test_legacy_regression(self):
        # Multiple independent ports and resources, not just aggregate P.
        for name in ('design','recirculation','cool_part_load'):
            with self.subTest(case=name):
                c=CASES[name];inp,cmd=convert(c);p=Params()
                pt=plant_point(inp,cmd,p);ref,_=solve(c)
                self.assertFalse(check_point(pt,inp,cmd,p))
                for a,b in [('pg','pg'),('pit','pit'),('qcoil','qcoil'),('qch','qch'),
                            ('mc','mchw'),('tin','tin'),('t_cond_out','tcond'),('q_tower','qrej')]:
                    self.assertTrue(math.isclose(pt[a],ref[b],rel_tol=1e-7,abs_tol=1e-8),(a,pt[a],ref[b]))
                self.assertAlmostEqual(pt['m']*3600,ref['makeup'],places=7)
                self.assertAlmostEqual(pt['e']*3600,ref['e'],places=7)
                self.assertAlmostEqual(pt['tower']['s'],ref['st'],places=7)

    def test_control_branches(self):
        # Hot wet-bulb above target: attainable condenser supply at maximum fan.
        i=Inputs(1e7,34,28);c=Commands(tcws=27)
        q=plant_point(i,c,Params())
        self.assertEqual(q['tower']['branch'],'max_fan')
        self.assertGreater(q['t_cw_supply'],i.twb)
        self.assertAlmostEqual(q['t_cw_supply'],q['tower']['t_mix'],places=6)
        i=Inputs(6.5e6,20,14);c=Commands(tchws=13,tcws=25,n_on=2,m_cw=400)
        q=plant_point(i,c,Params(tower_bypass_max=.5))
        self.assertEqual(q['tower']['branch'],'min_fan_bypass')
        self.assertGreater(q['tower']['bypass'],0)
        self.assertAlmostEqual(q['t_cw_supply'],25,places=6)
        self.assertAlmostEqual(q['q_tower'],q['tower']['q_w'],places=3)
        q=plant_point(i,c,Params())
        self.assertEqual(q['tower']['bypass'],0)
        self.assertEqual(q['tower']['branch'],'min_fan_overcool')
        i,c=convert(CASES['infeasible'])
        q=plant_point(i,c,Params())
        self.assertTrue(q['air_saturated'])
        self.assertGreater(q['tsa'],c.tsa)
        self.assertLessEqual(q['tin'],27)
        self.assertAlmostEqual(q['qcoil'],q['pit']+q['pfa'],places=3)

    def test_installed_min_flow_bypass(self):
        i=Inputs(6.5e6,26,20);c=Commands(tchws=11,tcws=28,n_on=3,m_cw=450)
        with self.assertRaisesRegex(Infeasible,"evaporator flow"):
            plant_point(i,c,Params())
        q=plant_point(i,c,Params(chw_min_flow_bypass=True))
        self.assertGreater(q['mb'],0)
        self.assertEqual(q['mp'],300.)
        self.assertAlmostEqual(q['qch'],q['qcoil']+q['hchw'],places=4)

    def test_commitments(self):
        P=Params()
        u=(Unit(True,100),Unit(True,1800),Unit(False,100))
        new,n,clip=commitment(u,3,P)
        self.assertEqual(n,2);self.assertTrue(clip)
        new,n,clip=commitment(u,1,P)
        self.assertEqual(n,1);self.assertFalse(clip)
        self.assertTrue(new[0].on);self.assertFalse(new[1].on)
        self.assertEqual(new[1].elapsed_s,0.)
        new,n,clip=commitment((Unit(True,1800),Unit(False,900),Unit(False,100)),2,P)
        self.assertEqual(n,2);self.assertFalse(clip);self.assertTrue(new[1].on)

    def test_algebraic_chronology(self):
        p=Params();i,c=convert(CASES["design"])
        initial=initial_state(i,c,p,concentration=.4,units=on_units())
        rs=run(initial,[Interval(i,c,300),Interval(i,c,1500)],p)
        ref,_=solve(CASES["design"],dt=1800)
        self.assertAlmostEqual(rs[-1].state.concentration,ref["c1"],places=12)
        self.assertAlmostEqual(summarize(rs)["facility_kWh"],ref["pg"]*1800/3.6e6,places=6)
        self.assertTrue(all(max(r.scaled_residuals.values())<1e-6 for r in rs))

    def test_dynamic_steady_and_shortfall(self):
        p=dynamic_params();i,c=convert(CASES["design"])
        x=initial_state(i,c,p,concentration=.4,units=on_units())
        r=step(x,Interval(i,c,300),p)
        for a,b in zip(x.chw+x.cw+(x.solid,),r.state.chw+r.state.cw+(r.state.solid,)):
            self.assertAlmostEqual(a,b,places=7)
        self.assertLess(max(r.scaled_residuals.values()),1e-6)
        # Use a supported initial 8.5 MW point with sufficient flow when one
        # chiller is stopped. Only the short transient is expected admissible.
        p=Params(v_chw_supply=50,v_chw_return=50,chw_min_flow_bypass=True)
        i=Inputs(8.5e6,32,25);c=Commands()
        x=initial_state(i,c,p,concentration=.4,units=on_units())
        shut=replace(c,n_on=2,m_cw=400)
        with self.assertRaisesRegex(Infeasible,"commanded algebraic CHW"):
            plant_point(i,shut,p)
        r=step(x,Interval(i,shut,30),p)
        self.assertGreater(r.state.chw[0],x.chw[0])
        self.assertAlmostEqual(r.start_point['qch'],8e6,places=4)
        self.assertIn("track:evaporator_outlet",r.flags)
        self.assertLess(max(r.scaled_residuals.values()),1e-6)

    def test_dynamic_resolution_after_real_step(self):
        p=dynamic_params();i,c=convert(CASES["design"])
        initial=initial_state(i,c,p,concentration=.4,units=on_units())
        i1=replace(i,p_it=9e6,tdb=31,twb=24)
        c1=replace(c,tsa=25.)
        end_equilibrium=plant_point(i1,c1,p)
        outputs=[]
        for dt in (300.,1800.,3600.):
            rs=run(initial,[Interval(i1,c1,dt)]*int(3600/dt),p,max_step_s=300,rtol=1e-6)
            end=rs[-1].state
            outputs.append((end,summarize(rs)))
            self.assertTrue(all(max(r.scaled_residuals.values())<1e-6 for r in rs))
            self.assertGreater(abs(end.solid-initial.solid),.1)
            self.assertTrue(abs(end.chw[1]-end_equilibrium["t_chw_return"])<.02)
        for end,meters in outputs[1:]:
            baseline,base=outputs[0]
            for a,b in zip(end.chw+end.cw+(end.solid,),baseline.chw+baseline.cw+(baseline.solid,)):
                self.assertAlmostEqual(a,b,delta=1e-4)
            self.assertAlmostEqual(end.concentration,baseline.concentration,delta=1e-6)
            for k in ("facility_kWh","makeup_m3"):
                self.assertTrue(math.isclose(meters[k],base[k],rel_tol=1e-5))
        # Same commands but algebraic plant omits transient storage: not assumed exact.
        pa=Params(chw_min_flow_bypass=True)
        xa=initial_state(i,c,pa,concentration=.4,units=on_units())
        ar=step(xa,Interval(i1,c1,3600.),pa)
        self.assertGreater(abs(summarize([ar])['facility_kWh']-outputs[0][1]['facility_kWh']),.01)

    def test_blowdown_policy_and_factorization(self):
        # Exact only for a held decoupled evaporation and drift model.
        E=.005;D=.00001;target=.45;cM=.1;V=150.;dt=1800.
        B=blowdown_command(concentration=target,target=target,makeup_concentration=cM,
                           evaporation=E,drift=D,volume=V,response_s=3600.,maximum=.003)
        F=B+D;M=E+F
        cnew,_,_=solute_step(target,V,cM,M,F,dt)
        self.assertAlmostEqual(cnew,target,places=12)
        for F in (0.,D,.002):
            x=F*dt/V; a=math.exp(-x); phi=-math.expm1(-x)/x if x else 1.
            exact=a*.4+cM*dt*phi/V*(E+F)
            cnew,_,_=solute_step(.4,V,cM,E+F,F,dt)
            self.assertAlmostEqual(exact,cnew,places=12)

    def test_unsupported_map_and_state(self):
        i,c=convert(CASES["design"])
        with self.assertRaisesRegex(ValueError,"header pair"):
            Params(v_chw_supply=50)
        with self.assertRaisesRegex(Infeasible,"dew-point"):
            plant_point(replace(i,t_dew_room=13),c,Params())
        with self.assertRaises(Infeasible):
            plant_point(i,replace(c,tcws=math.nan),Params())

if __name__=="__main__":
    unittest.main(verbosity=2)
