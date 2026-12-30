"""用真实立创 MCP 查询 pic_programmer 样例器件候选（只查料、不写映射）。

读取本机 OAuth 凭据文件（不硬编码/不回显 token），按 (value, footprint)
去重查询 search_components，把原始候选落盘供逐条人工核对。
"""
import json
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'src'))
from mcp_client import MCPClient  # noqa: E402
from readers import read  # noqa: E402

CRED = os.path.join(os.environ.get('LOCALAPPDATA', ''), 'ChipRevive',
                    'lcsc_oauth.json')
SAMPLE = os.path.join(ROOT, 'data', 'samples', 'pic_programmer.kicad_pcb')
OUT = os.path.join(ROOT, 'reports', 'pic_programmer_candidates.json')


def keywords(ir):
    """按 value + footprint 归类，生成最小查询集。"""
    groups = {}
    for c in ir.components:
        fp = getattr(c, 'footprint', '') or ''
        key = (c.value, fp)
        groups.setdefault(key, []).append(c.ref)
    return groups


def _parse(raw):
    """兼容 MCP content[0].text 包装与直接 result 结构。"""
    if not isinstance(raw, dict):
        return {}
    if isinstance(raw.get('content'), list) and raw['content']:
        txt = raw['content'][0].get('text')
        if isinstance(txt, str):
            try:
                return json.loads(txt)
            except ValueError:
                return {}
    return raw


def main():
    cred = json.load(open(CRED, encoding='utf-8'))
    client = MCPClient('https://agent.szlcsc.com/mcp',
                       token=cred['access_token'])
    client.initialize()
    ir = read(SAMPLE)
    groups = keywords(ir)

    # 查询词映射：优先明确型号，阻容按数值+封装族
    rows = []
    for (value, fp), refs in sorted(groups.items()):
        q = value.replace('µ', 'u')
        if 'MountingHole' in fp:
            q = ''
        elif q.lower() in ('conn_1', 'conn_2', 'jumper', '0'):
            q = ''
        elif q == '24Cxx':
            q = '24C02'
        elif q in ('PIC_8_PINS', 'PIC_18_PINS', 'SUPP40', 'SUPP28'):
            q = ''
        raw = None
        if q:
            try:
                raw = client.call_tool(
                    'search_components', {'keyword': q, 'page_size': 10})
            except Exception as e:
                raw = {'error': f'{type(e).__name__}: {e}'}
            time.sleep(0.15)
        rows.append({'value': value, 'footprint': fp, 'refs': refs,
                     'query': q, 'raw': raw})

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, 'w', encoding='utf-8') as f:
        json.dump(rows, f, ensure_ascii=False, indent=2)
    print(f'已落盘 {len(rows)} 组候选 -> {OUT}')
    for r in rows:
        res = _parse(r['raw'])
        items = []
        try:
            items = res['result']['searchResult']['items']
        except (KeyError, TypeError):
            pass
        print(f"\n[{','.join(r['refs'][:4])}{'...' if len(r['refs'])>4 else ''}] "
              f"value={r['value']} q={r['query']} fp={r['footprint'][:60]}")
        for it in items[:5]:
            vo = it.get('productVO', {})
            print(f"   {vo.get('productCode')} | {vo.get('productModel')} | "
                  f"{vo.get('encapsulationModel')} | {vo.get('stockStatus')} | "
                  f"{vo.get('stockNumber')} | {vo.get('productName')}")
        if not items:
            print('   (无候选 / 未查询)')


if __name__ == '__main__':
    main()
