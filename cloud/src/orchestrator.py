"""端到端编排。

三种模式：
  默认流水线：解析 -> 评估 -> 文档补全 -> 迭代提质 -> 报告
  自动查料流水线 --auto-supply：解析 -> 自动查料 -> 默认流水线（无凭证诚实降级）
  许愿模式 --wishful：解析 -> 13 专家按 DAG 整链运行 -> 汇总
命令行：
  python3 orchestrator.py <工程路径> [--report out.json] [--auto-supply | --wishful]
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from readers import read            # noqa: E402
from scoring import evaluate        # noqa: E402
from docgen import DocGenerator     # noqa: E402
from repair import RepairEngine     # noqa: E402
from experts import run_wishful     # noqa: E402
from lcsc import LCSCSupply         # noqa: E402
from partno import (load_verified_partno_map, inject_partno,
                    supply_from_verified_map)  # noqa: E402
from process_capability.rules import snapshot_info  # noqa: E402


def run_pipeline(path: str, supply: dict = None, diagnostics=None,
                 partno_map: dict = None, use_sidecar: bool = True) -> dict:
    """端到端流水线；supply=None 保持手动注入语义不变。

    diagnostics 可选：外部（如自动查料阶段）产生的诊断事件，合并进报告，
    使报告自带完整、可计数的诊断记录（不可删除、不改名既有字段）。
    """
    ir = read(path)
    if diagnostics is not None and diagnostics is not ir.diagnostics:
        for event in diagnostics.events:
            ir.diagnostics.record(event.code, event.message, event.source,
                                  event.line_no, event.context)

    # 003-高2 / 004-1：注入已核对的真实立创编号 sidecar + 指挥端显式审批单；
    # 未列入者保持无料号/unknown
    mapping = (partno_map if partno_map is not None
               else (load_verified_partno_map(path, ir.diagnostics)
                     if use_sidecar else {}))
    injected = inject_partno(ir, mapping, ir.diagnostics)
    if supply is None and mapping:
        supply = supply_from_verified_map(ir, mapping)

    initial = evaluate(ir, supply=supply)
    docs = DocGenerator().generate(ir)
    # D5：提质与评估同口径（supply 贯通）
    refinement = RepairEngine(supply=supply).refine(ir, supply=supply)
    final = evaluate(ir, supply=supply)

    report = {
        'project': ir.project.name,
        'capability_snapshot': snapshot_info(),
        'initial': initial.to_dict(),
        'generated_documents': docs,
        'refinement': refinement.to_dict(),
        'final': final.to_dict(),
        'diagnostics': ir.diagnostics.to_list(),
    }
    if mapping:
        report['partno'] = {
            'source': 'verified_sidecar_mcp_snapshot',
            'injected': injected,
            'mapped_total': len(mapping),
            'component_total': len(ir.components),
        }
    return report


def run_auto_supply_pipeline(path: str, supply_client=None) -> dict:
    """解析 -> 自动查料 -> 流水线；无可用凭证时诚实降级并记入诊断。"""
    ir = read(path)
    # 003-高2 / 004-1：先注入已核对的真实立创编号与显式审批，再按真实编号实时查料
    inject_partno(ir, load_verified_partno_map(path, ir.diagnostics),
                  ir.diagnostics)
    client = supply_client if supply_client is not None else LCSCSupply(
        diagnostics=ir.diagnostics)
    if not client.available():
        ir.diagnostics.record(
            'LCSC_SUPPLY_UNAVAILABLE',
            '自动查料降级：未配置 LCSC_MCP_TOKEN，供应链映射为空')
        supply = {}
    else:
        supply = client.build_supply_map(ir)
    return run_pipeline(path, supply=supply, diagnostics=ir.diagnostics)


def run_multiagent_pipeline(path: str, supply: dict = None,
                            context: dict = None, hitl=None,
                            approve_geometry: bool = False) -> dict:
    """D12 + 003-高1：多 Agent 生产入口；产出 dag_layers + trace + critic_independent。

    approve_geometry 仅显式批准结构化几何提案写入内存 BoardIR（不物化 .eprj3），
    仍须通过独立 Critic 与结构校验；默认安全策略 AutoDeny。
    """
    from multiagent.orchestrator import MultiAgentOrchestrator
    from mcp_gov.hitl import AutoApproveHITL
    ir = read(path)
    if hitl is None and approve_geometry:
        hitl = AutoApproveHITL()
    orch = MultiAgentOrchestrator(hitl=hitl)
    result = orch.refine(ir, context=context or {}, supply=supply)
    result['project'] = ir.project.name
    result['capability_snapshot'] = snapshot_info()
    result['geometry_approval'] = ('explicit:auto_approve_in_memory_ir'
                                   if approve_geometry else 'safety_default:auto_deny')
    result['initial'] = evaluate(ir, supply=supply).to_dict()
    result['final'] = evaluate(ir, supply=supply).to_dict()
    result['diagnostics'] = ir.diagnostics.to_list() + orch.diagnostics.to_list()
    return result


def run_wishful_pipeline(path: str, context: dict = None) -> dict:
    ir = read(path)
    summary = run_wishful(ir, context or {})
    # 附 RI 评估，体现"许愿板可复刻性兜底"
    summary['replicability'] = evaluate(ir).to_dict()
    return summary


def main():
    ap = argparse.ArgumentParser(description='芯活 ChipRevive 端到端流水线')
    ap.add_argument('project')
    ap.add_argument('--report', default=None)
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument('--wishful', action='store_true',
                      help='许愿模式：运行 13 专家 DAG 整链')
    mode.add_argument('--auto-supply', action='store_true',
                      help='自动查料：解析 -> 立创 MCP 查料 -> 流水线（无凭证诚实降级）')
    mode.add_argument('--multiagent', action='store_true',
                      help='多 Agent 编排：DAG + 独立 Critic + HITL + Trace')
    ap.add_argument('--approve-geometry', action='store_true',
                      help='显式批准结构化几何提案写入内存 IR（不物化 .eprj3，仍须 Critic 通过）')
    ap.add_argument('--current', type=float, default=2.0,
                    help='许愿模式假设的电源电流（A）')
    args = ap.parse_args()

    if args.wishful:
        report = run_wishful_pipeline(
            args.project,
            {'current_a': args.current, 'narrow_type': 'foc_drive',
             'specs': {'current_a': args.current}})
    elif args.multiagent:
        report = run_multiagent_pipeline(
            args.project, approve_geometry=args.approve_geometry)
    elif args.auto_supply:
        report = run_auto_supply_pipeline(args.project)
    else:
        report = run_pipeline(args.project)

    text = json.dumps(report, ensure_ascii=False, indent=2)
    if args.report:
        os.makedirs(os.path.dirname(args.report), exist_ok=True)
        with open(args.report, 'w', encoding='utf-8') as f:
            f.write(text)
        print('报告已写入:', args.report)
    else:
        print(text)

    if args.auto_supply:
        degraded = any(e['code'] == 'LCSC_SUPPLY_UNAVAILABLE'
                       for e in report['diagnostics'])
        print('查料状态:', '降级（未配置 LCSC_MCP_TOKEN，供应链映射为空）'
              if degraded else '自动查料已执行')
        print(f"RI: {report['initial']['ri']} -> "
              f"{report['final']['ri']}（{report['final']['grade']}）")
    elif not args.wishful:
        print(f"\nRI: {report['initial']['ri']} -> "
              f"{report['final']['ri']}（{report['final']['grade']}）")
    else:
        print(f"\n许愿模式：{report['expert_count']} 专家 | "
              f"critical {report['n_critical']} | "
              f"warning {report['n_warning']} | "
              f"RI {report['replicability']['ri']}")


if __name__ == '__main__':
    main()
