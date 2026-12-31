#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""案例 1 · 离线全量护栏：14 套件 290/290（凭证隔离、确定性）。

预期输出：退出码 0；标准输出含
「全部 14 个 Python 套件通过，预期用例累计：290」。
"""
import sys
from _util import CLOUD, PY, Checker, run


def main() -> int:
    p = run([PY, 'tests/run_all.py'], cwd=CLOUD, timeout=600)
    tail = [ln.strip() for ln in p.stdout.splitlines() if ln.strip()][-4:]
    c = Checker('案例 1 · 离线全量护栏（cloud/tests/run_all.py）')
    c.check('退出码为 0', p.returncode == 0, f'exit={p.returncode}')
    c.check('全部 14 套件 290 用例通过',
            '全部 14 个 Python 套件通过，预期用例累计：290' in p.stdout,
            tail[-1] if tail else '')
    if p.returncode != 0:
        print('--- stderr tail ---')
        print('\n'.join(p.stderr.splitlines()[-15:]))
    return 0 if c.finish() else 1


if __name__ == '__main__':
    sys.exit(main())
