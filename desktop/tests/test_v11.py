"""v1.1 产品增强测试：CLI 自动查料（B1）与原生报告 diagnostics（B2）。

全部离线、零第三方依赖、用注入式桩隔离真实网络与真实 LLM。
运行：PYTHONDONTWRITEBYTECODE=1 python3 tests/test_v11.py
"""
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'core'))

import orchestrator                               # noqa: E402
from observability import Diagnostics             # noqa: E402
from mcp_client import MCPError                   # noqa: E402

DEMO = os.path.join(ROOT, 'tests', 'fixtures', 'demo_sensor.eprj3')
PIC = os.path.join(ROOT, 'data', 'samples', 'pic_programmer.kicad_pcb')

# 离线确定性：隔离真实 LLM 与 MCP 凭证
os.environ.pop('LLM_API_KEY', None)
os.environ.pop('LLM_BASE_URL', None)
os.environ.pop('LLM_MODEL', None)
os.environ.pop('LCSC_MCP_TOKEN', None)

_results = []


def check(name, cond, detail=''):
    _results.append((name, bool(cond), detail))
    print(('PASS' if cond else 'FAIL'), '-', name, detail)


class StubSupply:
    """注入式查料桩：不触达网络，可模拟成功/降级/单器件失败。"""

    def __init__(self, available=True, status='instock', fail=False):
        self.available_flag = available
        self.status = status
        self.fail = fail
        self.calls = 0

    def available(self):
        return self.available_flag

    def build_supply_map(self, ir):
        self.calls += 1
        if self.fail:
            ir.diagnostics.record('LCSC_PART_QUERY_FAILED',
                                  '模拟单器件查询失败', context='R1')
            return {c.ref: 'unknown' for c in ir.components}
        return {c.ref: self.status for c in ir.components}


def test_v1_diagnostics_field_exists_and_empty():
    r = orchestrator.run_pipeline(DEMO)
    check('V1 报告含 diagnostics 且无诊断时为空列表',
          'diagnostics' in r and r['diagnostics'] == [],
          f"len={len(r['diagnostics'])}")


def test_v2_diagnostics_matches_ir_events():
    orig_read = orchestrator.read

    def read_with_diag(path):
        ir = orig_read(path)
        ir.diagnostics.record('EPRJ3_BAD_PAD_COORD', '模拟坏焊盘坐标',
                              source='eprj3_reader', line_no=7, context='U1.1')
        ir.diagnostics.record('EPRJ3_BAD_NET_ID', '模拟非法网络 id',
                              source='eprj3_reader', line_no=9, context='N1')
        return ir

    orchestrator.read = read_with_diag
    try:
        r = orchestrator.run_pipeline(DEMO)
    finally:
        orchestrator.read = orig_read
    d = r['diagnostics']
    check('V2 diagnostics 与 ir.diagnostics 事件逐一对应',
          len(d) == 2 and [e['code'] for e in d] ==
          ['EPRJ3_BAD_PAD_COORD', 'EPRJ3_BAD_NET_ID']
          and d[0]['source'] == 'eprj3_reader' and d[0]['line_no'] == 7
          and d[1]['context'] == 'N1',
          f"count={len(d)}")


def test_v3_existing_fields_unchanged():
    r = orchestrator.run_pipeline(DEMO)
    keys = {'project', 'initial', 'generated_documents', 'refinement', 'final'}
    check('V3 既有报告字段不删不改',
          keys.issubset(r.keys()) and r['initial']['ri'] == 33.0
          and r['final']['ri'] == 58.0,
          f"RI {r['initial']['ri']}->{r['final']['ri']}")


def test_v4_auto_supply_with_stub():
    stub = StubSupply(status='instock')
    r = orchestrator.run_auto_supply_pipeline(DEMO, supply_client=stub)
    s_details = r['initial']['sub']['S']['details']
    check('V4 自动查料桩结果体现在 S 维',
          stub.calls == 1 and r['initial']['ri'] > 33.0
          and '现货 3' in ' '.join(s_details),
          f"RI={r['initial']['ri']} S={s_details}")


def test_v5_auto_supply_degraded_without_token():
    stub = StubSupply(available=False)
    r = orchestrator.run_auto_supply_pipeline(DEMO, supply_client=stub)
    codes = [e['code'] for e in r['diagnostics']]
    check('V5 无凭证自动查料诚实降级并记诊断',
          stub.calls == 0 and codes == ['LCSC_SUPPLY_UNAVAILABLE']
          and r['initial']['ri'] == 33.0,
          f"codes={codes} RI={r['initial']['ri']}")


def test_v6_auto_supply_partial_failure_diagnostic():
    stub = StubSupply(fail=True)
    r = orchestrator.run_auto_supply_pipeline(DEMO, supply_client=stub)
    codes = [e['code'] for e in r['diagnostics']]
    check('V6 自动查料单器件失败事件进报告',
          stub.calls == 1 and 'LCSC_PART_QUERY_FAILED' in codes
          and 'LCSC_SUPPLY_UNAVAILABLE' not in codes,
          f"codes={codes}")


def test_v7_manual_supply_semantics_unchanged():
    r = orchestrator.run_pipeline(DEMO)
    check('V7 supply=None 手动注入语义不变',
          r['diagnostics'] == [] and r['initial']['ri'] == 33.0,
          f"RI={r['initial']['ri']} diagnostics={len(r['diagnostics'])}")


def test_v8_cli_auto_supply_end_to_end():
    env = os.environ.copy()
    env['PYTHONDONTWRITEBYTECODE'] = '1'
    env['PYTHONPATH'] = os.path.join(ROOT, 'core')
    for k in ('LLM_API_KEY', 'LLM_BASE_URL', 'LLM_MODEL', 'LCSC_MCP_TOKEN'):
        env.pop(k, None)
    out = os.path.join(ROOT, 'tests', '_tmp_v11_cli_report.json')
    try:
        p = subprocess.run(
            [sys.executable, os.path.join(ROOT, 'core', 'orchestrator.py'),
             DEMO, '--auto-supply', '--report', out],
            capture_output=True, text=True, encoding='utf-8',
            errors='replace', env=env, timeout=120)
        ok = p.returncode == 0
        data = json.load(open(out, encoding='utf-8')) if ok else {}
        codes = [e['code'] for e in data.get('diagnostics', [])]
        check('V8 CLI --auto-supply 单命令降级路径',
              ok and '降级' in p.stdout
              and codes == ['LCSC_SUPPLY_UNAVAILABLE']
              and data.get('initial', {}).get('ri') == 33.0,
              f"exit={p.returncode} codes={codes}")
    finally:
        if os.path.exists(out):
            os.remove(out)


def test_v9_offline_determinism():
    a = json.dumps(orchestrator.run_pipeline(DEMO), ensure_ascii=False, sort_keys=True)
    b = json.dumps(orchestrator.run_pipeline(DEMO), ensure_ascii=False, sort_keys=True)
    check('V9 离线 FallbackLLM 报告逐字节一致', a == b, f"bytes={len(a)}")


def test_v10_cli_mode_mutual_exclusion():
    env = os.environ.copy()
    env['PYTHONDONTWRITEBYTECODE'] = '1'
    env['PYTHONPATH'] = os.path.join(ROOT, 'core')
    p = subprocess.run(
        [sys.executable, os.path.join(ROOT, 'core', 'orchestrator.py'),
         DEMO, '--auto-supply', '--wishful'],
        capture_output=True, text=True, encoding='utf-8',
        errors='replace', env=env, timeout=60)
    check('V10 CLI 互斥模式显式拒绝', p.returncode != 0
          and 'not allowed with argument' in p.stderr,
          f"exit={p.returncode}")


if __name__ == '__main__':
    for fn in (test_v1_diagnostics_field_exists_and_empty,
               test_v2_diagnostics_matches_ir_events,
               test_v3_existing_fields_unchanged,
               test_v4_auto_supply_with_stub,
               test_v5_auto_supply_degraded_without_token,
               test_v6_auto_supply_partial_failure_diagnostic,
               test_v7_manual_supply_semantics_unchanged,
               test_v8_cli_auto_supply_end_to_end,
               test_v9_offline_determinism,
               test_v10_cli_mode_mutual_exclusion):
        fn()
    failed = [n for n, ok, _ in _results if not ok]
    print(f"\nv1.1 测试：{len(_results) - len(failed)}/{len(_results)} 通过")
    if failed:
        print('失败:', failed)
        sys.exit(1)
