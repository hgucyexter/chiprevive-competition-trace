# -*- coding: utf-8 -*-
"""赛事测试案例公共工具：路径、凭证隔离子进程、断言输出。"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLOUD = ROOT / 'cloud'
DESKTOP = ROOT / 'desktop'
PY = sys.executable

CRED_VARS = (
    'LLM_API_KEY', 'LLM_BASE_URL', 'LLM_MODEL',
    'LCSC_MCP_TOKEN', 'LCSC_MCP_REFRESH_TOKEN',
    'CHIPREVIVE_ALLOW_REAL_WRITE',
)


def clean_env() -> dict:
    """返回去掉全部真实凭证的环境，确保离线案例确定、可复现。"""
    env = os.environ.copy()
    for k in CRED_VARS:
        env.pop(k, None)
    env['PYTHONDONTWRITEBYTECODE'] = '1'
    env['PYTHONIOENCODING'] = 'utf-8'
    env['PYTHONUTF8'] = '1'
    return env


def run(cmd, cwd, env=None, timeout=600):
    return subprocess.run(
        [str(c) for c in cmd], cwd=str(cwd),
        env=env if env is not None else clean_env(),
        capture_output=True, text=True, encoding='utf-8',
        errors='replace', timeout=timeout)


def load_json(path):
    with open(path, encoding='utf-8') as f:
        return json.load(f)


class Checker:
    def __init__(self, name: str):
        self.name = name
        self.rows = []

    def check(self, desc: str, ok, detail: str = ''):
        self.rows.append((desc, bool(ok), str(detail)))

    def finish(self) -> bool:
        ok = all(r[1] for r in self.rows)
        print(f"[{'PASS' if ok else 'FAIL'}] {self.name}")
        for desc, passed, detail in self.rows:
            print(f"  [{'OK' if passed else 'FAIL'}] {desc}" + (f"：{detail}" if detail else ''))
        return ok
