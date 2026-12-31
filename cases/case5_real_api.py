#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""案例 5 · 真 API 端到端（可选，需自备凭证；Windows 桌面后端）。

真实调用 DeepSeek（OpenAI 兼容）与立创商城 MCP，真实落盘报告与 5 个生产文档。
需要环境变量：
  LLM_BASE_URL / LLM_API_KEY / LLM_MODEL（本仓库实测：DeepSeek，deepseek-chat）
  LCSC_MCP_TOKEN（或 %LOCALAPPDATA%\\ChipRevive\\lcsc_oauth.json 有效 OAuth 缓存）
预期结果（2026-12-30 实测口径，样例 pic_programmer）：
  real_api={'llm': True, 'lcsc': True}；56/56 BOM 采购件 instock；
  RI 73.0（initial）→ 98.0（final）= D25 + S35.0 + M25.0 + C13；
  落盘 5 个文档（README/BOM/FAB/ASSEMBLY/TEST.md），DOC_FACT_MISMATCH=0。
说明：会真实调用外部 API（消耗少量额度），不自动下单、不付费。
"""
import os
import sys
import tempfile
from pathlib import Path

from _util import DESKTOP, ROOT, Checker


def main() -> int:
    c = Checker('案例 5 · 真 API 端到端（DeepSeek + 立创 MCP，需自备凭证）')
    missing = [k for k in ('LLM_BASE_URL', 'LLM_API_KEY', 'LLM_MODEL')
               if not os.environ.get(k)]
    has_lcsc = bool(os.environ.get('LCSC_MCP_TOKEN')) or bool(
        os.environ.get('LOCALAPPDATA') and os.path.exists(
            os.path.join(os.environ['LOCALAPPDATA'], 'ChipRevive', 'lcsc_oauth.json')))
    if missing or not has_lcsc:
        print('[SKIP] 案例 5 需要真实凭证：'
              + ('缺少 ' + ', '.join(missing) if missing else '')
              + ('' if missing or has_lcsc else '缺少 LCSC_MCP_TOKEN / lcsc_oauth.json'))
        print('       离线可复现的 4 个案例请运行：python cases/run_cases.py')
        print('       已归档的真 API 实测证据：evidence/real_api/20261230_195509_pic_programmer.json')
        return 2
    if sys.platform != 'win32':
        print('[SKIP] 案例 5 使用 Windows 桌面后端（desktop/app/backend.py）；'
              '非 Windows 请运行离线案例 1–4 或查看已归档实测证据。')
        return 2

    sys.path.insert(0, str(DESKTOP / 'app'))
    import backend  # noqa: E402

    sample = DESKTOP / 'samples' / 'pic_programmer.kicad_pcb'
    with tempfile.TemporaryDirectory() as td:
        backend.REPORTS = td  # 报告写入临时目录，不污染仓库
        res = backend.run_project(str(sample), log=lambda m: None)
        rep = res['report']
        c.check('real_api 双真：llm=True, lcsc=True',
                rep.get('real_api') == {'llm': True, 'lcsc': True},
                str(rep.get('real_api')))
        fin = rep.get('final', {})
        sub = fin.get('sub', {})
        c.check('终态 RI=98.0 = D25 + S35.0 + M25.0 + C13',
                fin.get('ri') == 98.0
                and sub.get('D', {}).get('score') == 25
                and sub.get('S', {}).get('score') == 35.0
                and sub.get('M', {}).get('score') == 25.0
                and sub.get('C', {}).get('score') == 13,
                f"RI={fin.get('ri')} sub="
                + str({k: v.get('score') for k, v in sub.items()}))
        c.check('initial RI=73.0（文档落盘前 D=0）',
                rep.get('initial', {}).get('ri') == 73.0,
                f"initial={rep.get('initial', {}).get('ri')}")
        sm = rep.get('supply_map', {})
        instock = sum(1 for v in sm.values() if v == 'instock')
        c.check('56/56 BOM 采购件实时 instock',
                len(sm) == 56 and instock == 56, f'{instock}/{len(sm)}')
        persisted = rep.get('documents_persisted', [])
        docs = [os.path.basename(x) for x in persisted]
        c.check('5 个生产文档真实落盘',
                sorted(docs) == ['ASSEMBLY.md', 'BOM.md', 'FAB.md', 'README.md', 'TEST.md']
                and all(os.path.isfile(x) for x in persisted),
                ', '.join(sorted(docs)))
        partno = rep.get('partno') or {}
        c.check('sidecar 39 + 显式审批 17 = 56 条注入（63 器件中 7 非采购件）',
                partno.get('injected') == 56 and partno.get('component_total') == 63,
                str(partno))
        c.check('独立 Critic 生效', rep.get('refinement', {}).get('critic_independent') is True,
                str(rep.get('refinement', {}).get('critic_independent')))
        codes = [x.get('code') for x in rep.get('diagnostics', [])]
        c.check('DOC_FACT_MISMATCH=0 且无 UNRESOLVED_NO_PARTNO 未解',
                'DOC_FACT_MISMATCH' not in codes
                and codes.count('UNRESOLVED_NO_PARTNO') == 7,
                f"diag={len(codes)} 条")
    return 0 if c.finish() else 1


if __name__ == '__main__':
    sys.exit(main())
