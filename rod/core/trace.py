"""Evaluation trace: record what each component received, returned and checked.

Every plant solve can append one Evaluation per component call, so the
intermediate steps of a facility calculation can be printed or exported
row by row (see experiments/skeleton_trace.py).

status vocabulary (one word per evaluation):
  ok           inside the declared validity domain, command attained
  limited      solved, but an attained value differs from its command
               (capacity, saturation or a control floor was reached)
  unsupported  input or state outside the component's validity domain
  failed       numerical failure (no claim about physical feasibility)
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

STATUSES = ("ok", "limited", "unsupported", "failed")


@dataclass(frozen=True)
class Evaluation:
    subsystem: str                        # e.g. "tower"
    option: str                           # model option id, e.g. "WT1-sat"
    inputs: dict
    outputs: dict
    balances: dict = field(default_factory=dict)   # signed residuals, SI units
    limits: tuple = ()                    # violated validity limits (names)
    status: str = "ok"
    note: str = ""

    def __post_init__(self):
        if self.status not in STATUSES:
            raise ValueError(f"unknown status {self.status!r}")


class Trace(list):
    """Ordered list of Evaluations with plain-text and row exports."""

    def add(self, subsystem, option, inputs, outputs, *, balances=None, limits=(),
            status="ok", note=""):
        ev = Evaluation(subsystem, option, dict(inputs), dict(outputs), dict(balances or {}),
                        tuple(limits), status, note)
        self.append(ev)
        return ev

    @property
    def status(self):
        """Worst status over the trace (failed > unsupported > limited > ok)."""
        order = {s: i for i, s in enumerate(STATUSES)}
        return max((e.status for e in self), key=order.get, default="ok")

    def rows(self):
        """Long-format rows: (subsystem, option, kind, name, value)."""
        out = []
        for e in self:
            for kind, d in (("in", e.inputs), ("out", e.outputs), ("balance", e.balances)):
                for k, v in d.items():
                    out.append((e.subsystem, e.option, kind, k, v))
        return out

    def text(self, fmt="{:.6g}"):
        lines = []
        for e in self:
            head = f"[{e.subsystem} | {e.option} | {e.status}]"
            if e.limits:
                head += " limits: " + ", ".join(e.limits)
            lines.append(head)
            for kind, d in (("in ", e.inputs), ("out", e.outputs), ("bal", e.balances)):
                if d:
                    lines.append(f"  {kind}: " + "  ".join(
                        f"{k}={fmt.format(v) if isinstance(v, (int, float)) and math.isfinite(v) else v}"
                        for k, v in d.items()))
            if e.note:
                lines.append(f"  note: {e.note}")
        return "\n".join(lines)
