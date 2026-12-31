#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""一键运行 ChipRevive 赛事测试案例。

默认运行 4 个离线案例（无需任何凭证、确定性、跨平台）：
  1. 离线全量护栏（14 套件 290/290）
  2. 多代理几何提案：默认拒绝 vs 显式批准（内存 IR）
  3. 许愿模式：13 专家 5 阶段 DAG
  4. 异常处理：无凭证自动查料诚实降级
加 `--real` 追加可选案例 5（真 API 端到端，需自备凭证，Windows）。

用法：
  python cases/run_cases.py          # 离线 4 案例
  python cases/run_cases.py --real   # 离线 4 案例 + 真 API 案例（需凭证）
"""
import argparse
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
OFFLINE = [
    ('case1_guardrail.py', '离线全量护栏（14 套件 290/290）'),
    ('case2_geometry_approval.py', '多代理几何提案：默认拒绝 vs 显式批准'),
    ('case3_wishful_experts.py', '许愿模式：13 专家 5 阶段 DAG'),
    ('case4_supply_degradation.py', '异常处理：无凭证自动查料诚实降级'),
]
REAL = [('case5_real_api.py', '真 API 端到端（需自备凭证）')]


def main() -> int:
    ap = argparse.ArgumentParser(description='ChipRevive 赛事测试案例一键运行')
    ap.add_argument('--real', action='store_true', help='追加真 API 端到端案例（需凭证）')
    args = ap.parse_args()

    cases = OFFLINE + (REAL if args.real else [])
    results = []
    print('=' * 64)
    print('ChipRevive 赛事测试案例' + ('（含真 API 案例）' if args.real else '（离线、无需凭证）'))
    print('=' * 64)
    for idx, (script, title) in enumerate(cases, 1):
        print(f'\n>>> 案例 {idx}/{len(cases)}：{title}')
        t0 = time.time()
        p = subprocess.run([sys.executable, str(HERE / script)], cwd=str(HERE.parent))
        dt = time.time() - t0
        results.append((title, p.returncode, dt))

    print('\n' + '=' * 64)
    print('汇总')
    print('=' * 64)
    for title, rc, dt in results:
        if rc == 0:
            state = 'PASS'
        elif rc == 2:
            state = 'SKIP'
        else:
            state = 'FAIL'
        print(f'  [{state}] {title}（{dt:.1f}s）')
    failed = [t for t, rc, _ in results if rc not in (0, 2)]
    if failed:
        print('\n存在失败案例：' + '；'.join(failed))
        return 1
    print('\n全部案例通过。')
    return 0


if __name__ == '__main__':
    sys.exit(main())
