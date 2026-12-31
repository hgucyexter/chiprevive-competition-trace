"""芯活专家库入口。

用法：
  from experts import build_registry, run_wishful, get
  build_registry()
  summary = run_wishful(ir, context)
"""
from .base import Expert, ExpertResult, Finding, Proposal   # noqa: F401
from .registry import (build_registry, get, names, by_stage,  # noqa: F402
                       ordered, STAGE_ORDER)


def run_wishful(ir, context: dict = None) -> dict:
    """按许愿 DAG 顺序运行全部专家，返回结构化汇总。"""
    context = context or {}
    experts = build_registry()
    results = []
    n_critical = n_warning = 0

    for expert in experts:
        res = expert.analyze(ir, context)
        results.append(res.to_dict())
        n_critical += sum(1 for f in res.findings
                          if f.severity == "critical")
        n_warning += sum(1 for f in res.findings
                         if f.severity == "warning")

    return {
        "project": ir.project.name,
        "stages": STAGE_ORDER,
        "expert_count": len(experts),
        "n_critical": n_critical,
        "n_warning": n_warning,
        "results": results,
    }
