import unittest
import csv
from pathlib import Path
from dataclasses import replace
from itertools import product
import numpy as np
from dc_plant import Params, Inputs, Commands, Infeasible
from dc_simulator import Unit, Interval, initial_state, summarize
from dc_catalog import Candidate, Stage, build_candidates, solve_catalog, replay, replay_limits
from dc_analysis import compare_policies, heat_meter_uncertainty, reconcile_linear
from rom_dynamics import solute_step


class CatalogTests(unittest.TestCase):
    def test_real_catalog_and_replay(self):
        p=Params();i=Inputs(1e7,32,25);cmd=Commands()
        cand,rejected=build_candidates(i,[cmd,replace(cmd,blowdown=7/3600),replace(cmd,tsa=40)],p)
        self.assertEqual(len(cand),2)
        self.assertEqual(len(rejected),1)
        s=(Stage(i,1800,cand,.1,2.,.5),Stage(i,3600,cand,.15,2.,.5))
        sol=solve_catalog(s,p,c0=.4,terminal_max=.402)
        # Independent enumeration including terminal constraint.
        costs=[]
        for seq in product(*[x.candidates for x in s]):
            c=.4;cost=0.;valid=True
            for st,q in zip(s,seq):
                c,_,_=solute_step(c,p.volume,st.inputs.c_makeup,q.makeup_m3_s,q.liquid_m3_s,st.dt_s)
                valid &= c<=p.c_max
                cost+=st.dt_s*(q.power_W/3.6e6*st.electricity_per_kWh+q.makeup_m3_s*st.makeup_per_m3+
                               q.command.blowdown*st.blowdown_per_m3)
            if valid and c<=.402: costs.append(cost)
        self.assertAlmostEqual(sol.cost,min(costs),places=7)
        x=initial_state(i,cmd,p,concentration=.4,units=tuple(Unit(True,3600) for _ in range(3)))
        r=replay(sol,x,p)
        self.assertAlmostEqual(summarize(r)["facility_kWh"],sol.facility_kWh,places=7)
        self.assertAlmostEqual(r[-1].state.concentration,sol.concentration[-1],places=10)
        self.assertEqual(replay_limits(sol,r),())
        cap=replace(sol,water_max_m3=0.,peak_max_kW=1.,terminal_max=.1)
        self.assertEqual(replay_limits(cap,r),("terminal_concentration","horizon_makeup","row_mean_power"))
        with self.assertRaisesRegex(Infeasible,"horizon constraints"):
            replay(cap,x,p)
        with self.assertRaises(Infeasible): solve_catalog(s,p,c0=.4,terminal_max=.1)
        with self.assertRaises(Infeasible): solve_catalog(s,p,c0=.4,water_max_m3=0.)
        with self.assertRaises(Infeasible): solve_catalog(s,p,c0=.4,peak_max_kW=1.)
        mixed=replace(cand[0],command=replace(cmd,n_on=2))
        with self.assertRaisesRegex(ValueError,"fixed positive staging"):
            solve_catalog([replace(s[0],candidates=(cand[0],mixed))],p,c0=.4)
        pair=compare_policies(x,sol.intervals,sol.intervals,p)
        self.assertTrue(all(v==0. for v in pair["difference"].values()))
        with self.assertRaises(ValueError):
            compare_policies(x,sol.intervals,[Interval(i,cmd,1)],p)

    def test_zero_liquid_rate(self):
        p=Params();i=Inputs(1e7,32,25);cmd=Commands(blowdown=0.)
        q=Candidate(cmd,1e6,0.001,0.001,0.)
        sol=solve_catalog([Stage(i,1800,(q,),.1)],p,c0=.4)
        self.assertAlmostEqual(sol.concentration[-1],.4+i.c_makeup*.001*1800/p.volume)


class AnalysisTests(unittest.TestCase):
    def test_registry_matches_defaults(self):
        from examples.parameter_registry import records
        with (Path(__file__).resolve().parents[1]/"data/f1_parameters.csv").open() as f:
            stored=list(csv.reader(f))[1:]
        self.assertEqual(stored,[[str(v) for v in row] for row in records()])

    def test_heat_meter_covariance(self):
        q,s=heat_meter_uncertainty(100,4180,17,12,np.diag([2**2,0.,.2**2,.2**2]))
        self.assertAlmostEqual(s/q,.06)
        cov=np.diag([0.,0.,.04,.04]);cov[2,3]=cov[3,2]=.04
        _,s=heat_meter_uncertainty(100,4180,17,12,cov)
        self.assertAlmostEqual(s,0.)
        with self.assertRaises(ValueError): heat_meter_uncertainty(100,4180,17,12,-np.eye(4))

    def test_reconciliation(self):
        A=np.array([[1.,-1.,-1.]])
        y,R,raw=reconcile_linear([10.,6.,3.],np.eye(3),A,[0.])
        np.testing.assert_allclose(A@y,[0.],atol=1e-12)
        np.testing.assert_allclose(A@R,0.,atol=1e-12)
        np.testing.assert_allclose(raw,[1.])
        with self.assertRaises(ValueError): reconcile_linear([1],[[1]],[[1],[2]],[1,2])


if __name__=="__main__": unittest.main()
