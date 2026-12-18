"""Thin swappable wet plant: one steady hour, every component call traced.

Chain (water-cooled chillers, wet tower, open recirculating basin):

  IT-input -> AS0 capture -> CHW0 loop -> chiller (CH0 | CH1 | CH2)
           -> CW pump (P0) -> tower (WT0 | WT1-sat | WT1-braun | WT2-poppe)
           -> basin (WC0) -> electrical (E0)

Coupling: the tower holds the condenser-water supply setpoint
T_cws = max(twb + approach_ctl, t_cws_min) (or a fixed setpoint) with its
fan. If the fan reaches a limit the supply temperature floats; then for CH1
(whose power depends on T_cws) the loop is closed by a 1-D fixed point
T_cws = tower outlet(Q_rej(T_cws)) at the limiting airflow.

Every closure is calibrated to the same rating (rod.components.tower
.TowerRating): design rejection, range at the design CW flow, approach at
design wet bulb, L/G and the conductance law. Parameters default to the v6
10 MW reference plant where it defines them (CRAH fan share, CHW supply,
chillers 3 x 4 MW, CW flow 600 kg/s, design air 800 kg/s, tower fan 150 kW,
distribution loss, auxiliaries). It is not the v6 reference plant: the v6
plant (dc_plant.py) keeps its own air side, CHW hydraulics and tower law and
remains the regression configuration.

Site energy balance checked every hour: electricity in = heat to tower water
+ tower fan + heat released elsewhere (distribution, auxiliaries, pump
heat not entering water).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import dc_plant as dp
from rod.components import tower as T
from rod.components.air_side import capture_fixed_fan
from rod.components.basin import wc0_fixed_coc
from rod.components.chiller import ch0_fixed_cop, ch2_eir, chiller_evaporator, chiller_power, load_eir_records
from rod.components.chw_loop import chw_fixed
from rod.components.electrical import distribution_loss, facility_power
from rod.components.it_load import it_input
from rod.components.pumps import pump_fixed
from rod.core.numerics import Infeasible, NumericalFailure
from rod.core.properties import CW, RHO, inlet_air
from rod.core.trace import Trace
from scipy.optimize import brentq

TOWERS = ("WT0", "WT1-sat", "WT1-braun", "WT2-poppe")
CHILLERS = ("CH0", "CH1", "CH2")


@dataclass(frozen=True)
class Options:
    tower: str = "WT1-sat"
    chiller: str = "CH1"
    it: str = "IT-input"
    air: str = "AS0"
    chw: str = "CHW0"
    pump: str = "P0"
    basin: str = "WC0"
    elec: str = "E0"

    def label(self):
        return f"{self.tower}+{self.chiller}"


@dataclass(frozen=True)
class SkeletonParams:
    p_it_design: float = 10e6
    crah_fan_frac: float = 0.05        # v6 p_fan_ref / p_it_ref
    t_chws: float = 12.0               # v6 Commands.tchws
    dt_chw: float = 6.0
    chw_head: float = 450e3            # v6 system curve at design flow (250 kPa + kh v^2)
    chw_eta: float = 0.8
    chw_heat_frac: float = 0.8
    cop_ch0: float = 6.5               # v6 cop_ref
    ch2_record: str = "C3-006"         # McQuay WSC 816 kW (CHW 7.2-12.8 C, condenser 12.8-26.7 C)
    n_units: int = 3
    q_unit: float = 4e6
    m_cw: float = 600.0                # kg/s, v6 Commands.m_cw
    cw_head: float = 200e3
    cw_eta: float = 0.8
    cw_heat_frac: float = 0.8
    approach_ctl: float = 4.0          # K, tower setpoint = twb + approach_ctl ...
    t_cws_min: float = 20.0            # C, ... but not below the v6 chiller map floor
    t_cws_fixed: float | None = None   # C, fixed setpoint instead (v6 Commands.tcws = 29)
    q_rej_design: float = 12.5e6       # W
    design_tdb: float = 35.0
    design_twb: float = 24.0
    design_approach: float = 4.0
    design_m_da: float = 800.0         # kg/s, v6 m_da_ref
    tower_fan_design: float = 150e3    # W, v6 p_tower_fan_ref
    s_min: float = 0.2                 # v6 s_min
    wt0_f_latent: float = 1.0
    coc: float = 4.0
    drift_frac: float = 1e-5           # of circulating flow
    a0: float = 100e3
    a1: float = 0.02
    a2: float = 3e-9
    p_aux: float = 100e3

    def rating(self, p=101325.0):
        rng = self.q_rej_design / (self.m_cw * CW)
        return T.TowerRating(q=self.q_rej_design, range_k=rng, approach=self.design_approach,
                             tdb=self.design_tdb, twb=self.design_twb,
                             l_over_g=self.m_cw / self.design_m_da, p=p,
                             fan_power=self.tower_fan_design, s_min=self.s_min)


@dataclass
class HourResult:
    values: dict
    trace: Trace = field(default_factory=Trace)

    @property
    def status(self):
        return self.trace.status


class SkeletonPlant:
    """Calibrate the tower once; then solve any hour with solve()."""

    def __init__(self, options: Options = Options(), params: SkeletonParams = SkeletonParams()):
        if options.tower not in TOWERS or options.chiller not in CHILLERS:
            raise ValueError(f"unknown option {options}")
        self.o, self.p = options, params
        self.R = params.rating()
        self.k = T.rate(options.tower, self.R) if options.tower in T.CLOSURES else math.nan
        self.v6 = dp.Params()
        self.eir = load_eir_records()[params.ch2_record] if options.chiller == "CH2" else None

    # ------------------------------------------------------------ components
    def _chiller(self, q_evap, m_chw, t_return, t_cs, n_on=None):
        p = self.p
        if self.o.chiller == "CH0":          # all units available; power independent of T_cws
            r = ch0_fixed_cop(q_evap, p.cop_ch0, p.n_units * p.q_unit)
            return dict(p=r["p"], q_cond=r["q_cond"], plr=r["plr"], t_co=t_cs + r["q_cond"] / (p.m_cw * CW),
                        cop=r["cop"])
        if self.o.chiller == "CH2":          # equipment EIR curves; depends on T_cws
            r = ch2_eir(q_evap, p.t_chws, t_cs, self.eir, p.q_unit, p.n_units, n_on)
            return dict(p=r["p"], q_cond=r["q_cond"], plr=r["plr"], t_co=t_cs + r["q_cond"] / (p.m_cw * CW),
                        cop=r["cop"], n_on=r["n_on"], limits=r["limits"])
        # CH1: v6 lift map for the units on; staging = fewest units that carry the
        # load (CW flow held); no low-lift or cycling branch (PLR >= v6 plr_min)
        n_on = min(p.n_units, max(1, math.ceil(q_evap / p.q_unit - 1e-12)))
        evap = chiller_evaporator(t_return, m_chw, p.t_chws, n_on, self.v6)
        if evap["saturated"]:
            raise Infeasible("CH1: chiller capacity below load at the CHW setpoint")
        pch, t_co, _ = chiller_power(evap, t_cs, p.m_cw, self.v6)
        return dict(p=pch, q_cond=evap["q"] + pch, plr=evap["plr"], t_co=t_co, cop=evap["q"] / pch, n_on=n_on)

    def _tower(self, q_rej, t_set, tdb, twb, p_atm, m_da=None):
        R = T.TowerRating(**{**vars(self.R), "p": p_atm})
        if self.o.tower == "WT0":
            return T.wt0_setpoint(R, q_rej, self.p.m_cw, t_set, twb, f_latent=self.p.wt0_f_latent)
        if m_da is None:
            return T.tower_setpoint(self.o.tower, self.k, R, q_rej, self.p.m_cw, t_set, tdb, twb, p_atm)
        w_in, h_in = inlet_air(tdb, twb, p_atm)
        t = T.outlet_at_airflow(self.o.tower, self.k, R, q_rej, self.p.m_cw, m_da, twb, w_in, h_in, p_atm)
        st = T.outlet_state(self.o.tower, t + q_rej / (self.p.m_cw * CW), t, self.p.m_cw, m_da, w_in, h_in,
                            p_atm)
        s = m_da / R.m_da
        return dict(st, option=self.o.tower, m_da=m_da, s=s, t_out=t, t_in=t + q_rej / (self.p.m_cw * CW),
                    q=q_rej, m_w=self.p.m_cw, p_fan=R.fan_power * s ** 3, status="limited",
                    note="fan at limit; CW supply floats", ka=R.conductance(self.k, m_da, self.p.m_cw))

    # ------------------------------------------------------------------ hour
    def solve(self, p_it, tdb, twb, p_atm=101325.0) -> HourResult:
        tr = Trace()
        res = HourResult({}, tr)
        stage = "it"
        try:
            self._solve(p_it, tdb, twb, p_atm, tr, res.values)
        except Infeasible as exc:
            stage = tr[-1].subsystem if tr else stage
            tr.add("plant", self.o.label(), dict(p_it=p_it, tdb=tdb, twb=twb, p_atm=p_atm), {},
                   status="unsupported", note=f"after {stage}: {exc}")
        except (NumericalFailure, ValueError, ZeroDivisionError) as exc:
            tr.add("plant", self.o.label(), dict(p_it=p_it, tdb=tdb, twb=twb, p_atm=p_atm), {},
                   status="failed", note=f"{type(exc).__name__}: {exc}")
        return res

    def _solve(self, p_it, tdb, twb, p_atm, tr, out):
        p, o = self.p, self.o
        it = it_input(p_it)
        tr.add("it", o.it, dict(p_it=p_it), dict(q_it=it["q_it"]))

        a = capture_fixed_fan(it["q_it"], p.crah_fan_frac)
        tr.add("air_side", o.air, dict(q_it=it["q_it"], fan_fraction=p.crah_fan_frac),
               dict(p_fan=a["p_fan"], q_coil=a["q_coil"]),
               balances=dict(energy=a["q_coil"] - it["q_it"] - a["p_fan"]))

        c = chw_fixed(a["q_coil"], p.t_chws, p.dt_chw, p.chw_head, p.chw_eta, p.chw_heat_frac)
        q_evap = a["q_coil"] + c["q_pump_heat"]
        tr.add("chw_loop", o.chw, dict(q_coil=a["q_coil"], t_supply=p.t_chws, dt_design=p.dt_chw),
               dict(m_chw=c["m"], t_return=c["t_return"], p_pump=c["p_pump"], q_evap=q_evap),
               balances=dict(energy=c["m"] * CW * (c["t_return"] - p.t_chws) - q_evap))

        cw = pump_fixed(p.m_cw, p.cw_head, p.cw_eta, p.cw_heat_frac)
        tr.add("cw_pump", o.pump, dict(m=p.m_cw, head=p.cw_head, eta=p.cw_eta),
               dict(p=cw["p"], q_heat=cw["q_heat"]))

        t_set = p.t_cws_fixed if p.t_cws_fixed is not None else max(twb + p.approach_ctl, p.t_cws_min)

        stage = {}

        def loop(t_cs, m_da=None):
            ch = self._chiller(q_evap, c["m"], c["t_return"], t_cs, stage.get("n_on"))
            q_rej = ch["q_cond"] + cw["q_heat"]
            return ch, q_rej, self._tower(q_rej, t_cs, tdb, twb, p_atm, m_da)

        if o.tower == "WT0":     # prescribed approach: outlet known before the duty
            t_cs = max(t_set, twb + self.R.approach)
            ch, q_rej, tw = loop(t_cs)
            if t_cs > t_set + 1e-12:
                tw = dict(tw, status="limited", note="approach floor above setpoint")
        else:
            ch, q_rej, tw = loop(t_set)
            if tw["status"] != "ok" and o.chiller in ("CH1", "CH2"):   # chiller power depends on T_cws
                if o.chiller == "CH2":                 # stage held while the CW supply floats
                    stage["n_on"] = ch["n_on"]
                m_lim = tw["m_da"]
                gap = lambda t: t - loop(t, m_lim)[2]["t_out"]   # noqa: E731
                floor = self.v6.t_cond_in_min if o.chiller == "CH1" else self.eir.t_cond_range[0]   # map floors
                lo, hi = max(twb + 0.05, floor), 45.0
                while hi > lo:                       # top of the chiller map at this load and stage
                    try:
                        self._chiller(q_evap, c["m"], c["t_return"], hi, stage.get("n_on"))
                        break
                    except Infeasible:
                        hi -= 0.25
                if gap(lo) > 0:
                    raise Infeasible(f"CW supply below the {o.chiller} map floor at minimum fan (no tower bypass)")
                if hi <= lo or gap(hi) < 0:
                    raise Infeasible(f"CW supply above the {o.chiller} map at maximum fan")
                t_fp = brentq(gap, lo, hi, xtol=1e-10)
                ch, q_rej, tw = loop(t_fp, m_lim)
                tw["note"] = "fan at limit; CW supply floats (loop closed by fixed point)"
        t_cs = tw["t_out"]
        ch = self._chiller(q_evap, c["m"], c["t_return"], t_cs, stage.get("n_on"))   # at the attained CW supply
        tr.add("chiller", o.chiller, dict(q_evap=q_evap, t_cond_in=t_cs, m_cw=p.m_cw),
               dict(p=ch["p"], cop=ch["cop"], plr=ch["plr"], q_cond=ch["q_cond"], t_cond_out=ch["t_co"]),
               balances=dict(energy=ch["q_cond"] - q_evap - ch["p"]), limits=ch.get("limits", ()),
               status="unsupported" if ch.get("limits") else "ok",
               note="EIR curve extrapolated outside the record domain" if ch.get("limits") else "")
        t_tower_in = ch["t_co"] + cw["q_heat"] / (p.m_cw * CW)
        tr.add("tower", o.tower, dict(q_rej=q_rej, m_w=p.m_cw, t_set=t_set, tdb=tdb, twb=twb, p_atm=p_atm),
               dict(t_out=tw["t_out"], t_in=tw["t_in"], s=tw["s"], m_da=tw["m_da"], e_m3h=tw["e"] * 3600,
                    t_air_out=tw["t_air_out"], p_fan=tw["p_fan"], q_air=tw["q_air"]),
               balances=dict(cw_loop_temperature=tw["t_in"] - t_tower_in,
                             water_side=p.m_cw * CW * (tw["t_in"] - tw["t_out"]) - q_rej),
               limits=(tw["note"],) if tw["status"] != "ok" else (), status=tw["status"])
        if tdb < 0.0:      # the tower closures have no icing, plume or fan-off model
            tr.add("tower_domain", o.tower, dict(tdb=tdb), {}, limits=("sub-freezing inlet air",),
                   status="unsupported", note="icing/plume/fan-off not modeled; values extrapolated")

        drift = p.drift_frac * p.m_cw / RHO
        b = wc0_fixed_coc(tw["e"], drift, p.coc)
        tr.add("basin", o.basin, dict(e=tw["e"], drift=drift, coc=p.coc),
               dict(makeup=b["makeup"], blowdown=b["blowdown"], coc_attained=b["coc"]),
               balances=dict(water=b["makeup"] - tw["e"] - drift - b["blowdown"],
                             tracer=b["makeup"] - b["coc"] * (b["blowdown"] + drift)),
               status="limited" if b["limited"] else "ok")

        pd_ = distribution_loss(p_it, p.a0, p.a1, p.a2)
        loads = dict(it=p_it, distribution=pd_, crah_fan=a["p_fan"], chw_pump=c["p_pump"], chiller=ch["p"],
                     cw_pump=cw["p"], tower_fan=tw["p_fan"], aux=p.p_aux)
        p_fac = facility_power(**loads)
        heat_out = (q_rej + tw["p_fan"] + pd_ + p.p_aux + (1 - p.chw_heat_frac) * c["p_pump"]
                    + (1 - p.cw_heat_frac) * cw["p"])
        tr.add("electrical", o.elec, dict(p_it=p_it), dict(**loads, facility=p_fac),
               balances=dict(site_energy=heat_out - p_fac))
        out.update(loads, p_facility=p_fac, pue=p_fac / p_it, q_rej=q_rej, t_cws=t_cs, t_set=t_set,
                   fan_s=tw["s"], e=tw["e"], drift=drift, makeup=b["makeup"], blowdown=b["blowdown"],
                   wue_consumption=(tw["e"] + drift) * 1000 * 3600 / (p_it / 1000),   # L/kWh_IT
                   wue_withdrawal=b["makeup"] * 1000 * 3600 / (p_it / 1000),
                   evap_per_kwh_rej=tw["e"] * 1000 * 3600 / (q_rej / 1000))
