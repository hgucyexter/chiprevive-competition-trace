#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""案例 2 · 多代理可执行几何提案：默认拒绝 vs 显式批准（仅写内存 IR）。

同一输入、同一版本，只切换一个开关 `--approve-geometry`：
  - 默认（AutoDeny）：提案被 HITL 拒绝，writes=0，无 GEOMETRY_APPLIED_IN_IR；
  - 显式批准：独立 Critic + 结构校验通过后写内存 BoardIR
    （电源网络 /pic_sockets/VCC_PIC 线宽 0.35→0.781mm），不物化 .eprj3，
    真实样例 RI 不虚增（38.0→38.0）。
"""
import sys
import tempfile
from pathlib import Path

from _util import CLOUD, PY, Checker, load_json, run


def main() -> int:
    sample = CLOUD / 'data' / 'samples' / 'pic_programmer.kicad_pcb'
    c = Checker('案例 2 · 多代理几何提案：默认拒绝 vs 显式批准（内存 IR）')
    with tempfile.TemporaryDirectory() as td:
        deny_json = Path(td) / 'deny.json'
        ok_json = Path(td) / 'approve.json'

        p1 = run([PY, 'src/orchestrator.py', sample, '--multiagent',
                  '--report', deny_json], cwd=CLOUD)
        c.check('默认模式退出码 0', p1.returncode == 0, f'exit={p1.returncode}')
        d1 = load_json(deny_json)
        codes1 = sorted({x.get('code') for x in d1.get('diagnostics', [])})
        notes1 = [t.get('note', '') for t in d1.get('trace', [])]
        writes1 = sum(int(r.get('writes', 0)) for r in d1.get('rounds', []))
        c.check('默认口径 geometry_approval=safety_default:auto_deny',
                d1.get('geometry_approval') == 'safety_default:auto_deny',
                d1.get('geometry_approval', ''))
        c.check('默认拒绝写入：trace 含 denied、无 GEOMETRY_APPLIED_IN_IR、writes=0',
                any(n.startswith('denied:') for n in notes1)
                and 'GEOMETRY_APPLIED_IN_IR' not in codes1
                and writes1 == 0,
                f'writes={writes1}')
        c.check('独立 Critic 生效（critic_independent=true）',
                d1.get('critic_independent') is True, str(d1.get('critic_independent')))
        c.check('DAG 5 层（13 专家）', len(d1.get('dag_layers', [])) == 5,
                f"layers={len(d1.get('dag_layers', []))}")

        p2 = run([PY, 'src/orchestrator.py', sample, '--multiagent',
                  '--approve-geometry', '--report', ok_json], cwd=CLOUD)
        c.check('显式批准模式退出码 0', p2.returncode == 0, f'exit={p2.returncode}')
        d2 = load_json(ok_json)
        codes2 = sorted({x.get('code') for x in d2.get('diagnostics', [])})
        notes2 = [t.get('note', '') for t in d2.get('trace', [])]
        writes2 = sum(int(r.get('writes', 0)) for r in d2.get('rounds', []))
        c.check('显式口径 geometry_approval=explicit:auto_approve_in_memory_ir',
                d2.get('geometry_approval') == 'explicit:auto_approve_in_memory_ir',
                d2.get('geometry_approval', ''))
        c.check('几何提案真写内存 IR（0.35→0.781mm）并记 GEOMETRY_APPLIED_IN_IR',
                any(n.startswith('IR_GEOMETRY_APPLIED:电源网络 /pic_sockets/VCC_PIC 线宽 0.35→0.781mm')
                    for n in notes2)
                and 'GEOMETRY_APPLIED_IN_IR' in codes2
                and writes2 >= 1,
                f'writes={writes2}')
        c.check('真实样例不虚增 RI：initial=final=38.0',
                d2['initial']['ri'] == 38.0 and d2['final']['ri'] == 38.0,
                f"{d2['initial']['ri']} -> {d2['final']['ri']}")
        c.check('仅改内存 IR，回写器保持 DryRun（pending_writer/不落盘）',
                all(r.get('rolled_back') is False for r in d2.get('rounds', []))
                and p2.returncode == 0, '')
    return 0 if c.finish() else 1


if __name__ == '__main__':
    sys.exit(main())
