#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""案例 4 · 异常/降级路径：无凭证时自动查料诚实降级，不伪造现货。

在清除全部凭证的环境下运行 `--auto-supply`：
  - 命令行打印「查料状态: 降级（未配置 LCSC_MCP_TOKEN，供应链映射为空）」；
  - 报告 final.sub.S.score=0.0（不是假现货）、诊断含 LCSC_SUPPLY_UNAVAILABLE；
  - D 维文档仍可生成（D=25），终值 RI 38.0→63.0（需补全/替代），如实反映降级。
"""
import sys
import tempfile
from pathlib import Path

from _util import CLOUD, PY, Checker, load_json, run


def main() -> int:
    sample = CLOUD / 'data' / 'samples' / 'pic_programmer.kicad_pcb'
    c = Checker('案例 4 · 异常处理：无凭证时自动查料诚实降级')
    with tempfile.TemporaryDirectory() as td:
        rp = Path(td) / 'degraded.json'
        p = run([PY, 'src/orchestrator.py', sample, '--auto-supply',
                 '--report', rp], cwd=CLOUD, timeout=300)
        c.check('退出码 0（降级不崩溃）', p.returncode == 0, f'exit={p.returncode}')
        d = load_json(rp)
        codes = [x.get('code') for x in d.get('diagnostics', [])]
        c.check('诊断含 LCSC_SUPPLY_UNAVAILABLE', 'LCSC_SUPPLY_UNAVAILABLE' in codes,
                f'diagnostics={len(codes)} 条')
        fin = d.get('final', {})
        sub = fin.get('sub', {})
        c.check('S 维诚实记 0（不伪造现货）', sub.get('S', {}).get('score') == 0.0,
                f"S={sub.get('S', {}).get('score')}")
        c.check('D 维文档仍生成（25），终值 RI=63.0（initial 38.0）',
                sub.get('D', {}).get('score') == 25
                and sub.get('M', {}).get('score') == 25.0
                and sub.get('C', {}).get('score') == 13
                and d['initial']['ri'] == 38.0 and fin.get('ri') == 63.0,
                f"{d['initial']['ri']} -> {fin.get('ri')}")
        c.check('命令行明确打印降级原因',
                '降级（未配置 LCSC_MCP_TOKEN，供应链映射为空）' in p.stdout, '')
    return 0 if c.finish() else 1


if __name__ == '__main__':
    sys.exit(main())
