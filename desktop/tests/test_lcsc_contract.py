"""src/lcsc.py 真实 MCP 契约桩回归（离线、零第三方依赖）。

用静态假 MCP client 模拟线上真实工具列表、请求 schema 与响应形状，
覆盖 v1.1 三处契约补丁及 C8/C9/C7 治理与诊断边界。
运行：PYTHONDONTWRITEBYTECODE=1 python3 tests/test_lcsc_contract.py
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'core'))

from lcsc import LCSCSupply, INSTOCK, ALT, UNKNOWN     # noqa: E402
from mcp_client import MCPError                        # noqa: E402
from mcp_gov import ArgumentValidationError            # noqa: E402
from observability import Diagnostics                  # noqa: E402

TOOLS = [
    {'name': 'search_channel_products',
     'inputSchema': {'type': 'object', 'properties': {'keyword': {'type': 'string'}},
                     'required': ['keyword'], 'additionalProperties': False}},
    {'name': 'search_components',
     'inputSchema': {'type': 'object',
                     'properties': {'keyword': {'type': 'string', 'minLength': 2},
                                    'page_size': {'type': 'integer', 'minimum': 1, 'maximum': 50}},
                     'required': ['keyword'], 'additionalProperties': False}},
    {'name': 'find_alternatives',
     'inputSchema': {'type': 'object',
                     'properties': {'product_code': {'type': 'string'}, 'limit': {'type': 'integer'}},
                     'required': ['product_code'], 'additionalProperties': False}},
]

_results = []


def check(name, cond):
    _results.append((name, bool(cond)))
    print(('PASS' if cond else 'FAIL'), '-', name)


def _resp(payload):
    return {'content': [{'type': 'text', 'text': json.dumps(payload, ensure_ascii=False)}]}


def _product(code, model, status):
    return {'productVO': {'productCode': code, 'productModel': model,
                          'stockStatus': status.encode('gbk').decode('latin1')}}


class FakeMCP:
    def __init__(self, rows=None, alt=None, fail=False):
        self.token = 'stub'
        self.rows = rows or []
        self.alt = alt or {}
        self.fail = fail
        self.calls = []

    def list_tools(self):
        return TOOLS

    def call_tool(self, name, arguments):
        self.calls.append((name, arguments))
        if self.fail:
            raise MCPError('模拟网络故障')
        if name == 'search_components':
            return _resp({'code': 200, 'result': {
                'searchResult': {'productRecordList': self.rows}}})
        if name == 'find_alternatives':
            return _resp({'code': 200, 'result': self.alt})
        raise MCPError('unexpected tool ' + name)


def make(diag=None):
    return LCSCSupply(token='stub', diagnostics=diag or Diagnostics())


def _ir(value='10k'):
    c = type('C', (), {'ref': 'R1', 'lcsc': 'C2906982', 'mpn': '', 'value': value})()
    return type('IR', (), {'components': [c]})()


def main():
    s = make()
    s.client = FakeMCP()
    cal = s._ensure_calibration()
    check('C1 校准选中 search_components', cal.search_tool == 'search_components')
    check('C2 替代工具校准', cal.alternative_tool == 'find_alternatives')

    fake = FakeMCP([_product('C2906982', 'FRC0603F1002TS', '充足')])
    s = make()
    s.client = fake
    check('C3 精确料号现货 instock', s.check_part('C2906982') == INSTOCK)
    check('C4 search 参数含 keyword/page_size',
          fake.calls[0] == ('search_components', {'keyword': 'C2906982', 'page_size': 5}))

    fake = FakeMCP([_product('C8734', 'STM32F103C8T6', '有货')])
    s = make()
    s.client = fake
    check('C5 精确型号现货 instock', s.check_part('STM32F103C8T6') == INSTOCK)

    fake = FakeMCP([_product('C2906982', 'FRC0603F1002TS', '充足')])
    s = make()
    s.client = fake
    check('C6 模糊命中计 alt', s.check_part('10k') == ALT)

    fake = FakeMCP([_product('C3034831', 'BC237', '无货')],
                   alt={'domestic': [{'productCode': 'C3201662'}]})
    s = make()
    s.client = fake
    check('C7 精确无货有替代 alt', s.check_part('BC237') == ALT)
    check('C8 find_alternatives 用 product_code',
          fake.calls[1] == ('find_alternatives', {'product_code': 'C3034831', 'limit': 5}))

    fake = FakeMCP([_product('C3034831', 'BC237', '无货')], alt={})
    s = make()
    s.client = fake
    check('C9 无货无替代 unknown 而非 EOL', s.check_part('BC237') == UNKNOWN)

    diag = Diagnostics()
    s = make(diag)
    s.client = FakeMCP(fail=True)
    check('C10 查询失败返回空映射', s.build_supply_map(_ir()) == {})
    check('C11 诊断记录 LCSC_PART_QUERY_FAILED',
          any(e.code == 'LCSC_PART_QUERY_FAILED' for e in diag.events))

    diag = Diagnostics()
    s = make(diag)
    s.client = FakeMCP()
    s._validated_call = lambda *a, **kw: (_ for _ in ()).throw(
        ArgumentValidationError('模拟参数校验拒绝'))
    check('C12 治理拒绝返回空映射', s.build_supply_map(_ir()) == {})
    check('C13 诊断记录 LCSC_GOVERNANCE_REJECTED',
          any(e.code == 'LCSC_GOVERNANCE_REJECTED' for e in diag.events))

    check('C14 无 token available=False', LCSCSupply().available() is False)

    failed = [n for n, ok in _results if not ok]
    print(f"\nlcsc 契约桩：{len(_results) - len(failed)}/{len(_results)} 通过")
    if failed:
        print('失败:', failed)
        sys.exit(1)


if __name__ == '__main__':
    main()
