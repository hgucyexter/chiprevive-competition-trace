#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""案例 3 · 许愿模式：13 专家按 5 阶段 DAG 整链运行。

预期输出：退出码 0；`--wishful` 报告含 expert_count=13、results 13 条、
stages=['design','simulate','layout','review','transform']、
n_critical=1、n_warning=4、replicability.ri=38.0；
命令行摘要为「许愿模式：13 专家 | critical 1 | warning 4 | RI 38.0」。
"""
import sys
import tempfile
from pathlib import Path

from _util import CLOUD, PY, Checker, load_json, run


def main() -> int:
    sample = CLOUD / 'data' / 'samples' / 'pic_programmer.kicad_pcb'
    c = Checker('案例 3 · 许愿模式：13 专家 5 阶段 DAG 整链')
    with tempfile.TemporaryDirectory() as td:
        rp = Path(td) / 'wishful.json'
        p = run([PY, 'src/orchestrator.py', sample, '--wishful',
                 '--report', rp], cwd=CLOUD, timeout=300)
        c.check('退出码 0', p.returncode == 0, f'exit={p.returncode}')
        d = load_json(rp)
        stages = ['design', 'simulate', 'layout', 'review', 'transform']
        c.check('13 个专家全部产出结果',
                d.get('expert_count') == 13 and len(d.get('results', [])) == 13,
                f"expert_count={d.get('expert_count')} results={len(d.get('results', []))}")
        c.check('5 阶段顺序为 design→simulate→layout→review→transform',
                d.get('stages') == stages, str(d.get('stages')))
        c.check('findings 统计 critical=1 / warning=4',
                d.get('n_critical') == 1 and d.get('n_warning') == 4,
                f"critical={d.get('n_critical')} warning={d.get('n_warning')}")
        rep = d.get('replicability', {})
        c.check('可复刻性兜底 RI=38.0（M=25.0 / C=13）',
                rep.get('ri') == 38.0
                and rep.get('sub', {}).get('M', {}).get('score') == 25.0
                and rep.get('sub', {}).get('C', {}).get('score') == 13,
                f"RI={rep.get('ri')}")
        c.check('命令行摘要与报告一致',
                '许愿模式：13 专家 | critical 1 | warning 4 | RI 38.0' in p.stdout,
                [ln for ln in p.stdout.splitlines() if '许愿模式' in ln][-1:] or '')
    return 0 if c.finish() else 1


if __name__ == '__main__':
    sys.exit(main())
