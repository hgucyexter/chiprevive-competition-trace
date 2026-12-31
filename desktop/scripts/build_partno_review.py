"""生成 pic_programmer 待确认器件审批清单（004-1，真 MCP 候选、不臆造）。

对 sidecar 未覆盖的器件分组列出真实立创 MCP 候选（product_code/型号/封装/
库存均来自实时查询）。脚本只生成「候选 + 授权类型」，绝不自动写入审批单；
必须经指挥端显式批准（--approved-by + reason）后才可应用。
"""
import json
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'src'))
from mcp_client import MCPClient  # noqa: E402
from readers import read  # noqa: E402
from scoring import is_procurement_component  # noqa: E402

CRED = os.path.join(os.environ.get('LOCALAPPDATA', ''), 'ChipRevive',
                    'lcsc_oauth.json')
SAMPLE = os.path.join(ROOT, 'data', 'samples', 'pic_programmer.kicad_pcb')
MAP_FILE = os.path.join(ROOT, 'data', 'samples', 'pic_programmer.lcsc_map.json')
JSON_OUT = os.path.join(ROOT, 'reports', 'pic_programmer_partno_review.json')
MD_OUT = os.path.join(ROOT, 'docs', 'pic_programmer_partno_review.md')

# 每组：授权类型 + 实时查询关键词 + 期望候选 product_code（均来自真实 MCP）
GROUPS = (
    {'id': 'A', 'title': '封装变更授权：BAT43 DO-35 → SOD-123',
     'authorization_type': 'package_change',
     'reason': '精确 DO-35（DO-204AH）全无现货，指挥端接受改为 SOD-123 贴片 BAT43W',
     'refs': ['D2', 'D3', 'D4', 'D5', 'D6', 'D7', 'D11'],
     'query': 'BAT43 直插', 'candidate_code': 'C19167'},
    {'id': 'B1', 'title': '等效替代授权：BC237 TO-92 → BC337 TO-92-3',
     'authorization_type': 'equivalent_substitute',
     'reason': 'BC237 精确型号无现货，指挥端确认以 BC337 NPN 替代',
     'refs': ['Q1'], 'query': 'BC337 TO-92', 'candidate_code': 'C328602'},
    {'id': 'B2', 'title': '等效替代授权：BC307 TO-92 → BC327 TO-92',
     'authorization_type': 'equivalent_substitute',
     'reason': 'BC307 精确型号无现货/无结果，指挥端确认以 BC327 PNP 替代',
     'refs': ['Q2', 'Q3'], 'query': 'BC327 TO-92', 'candidate_code': 'C47089394'},
    {'id': 'C1', 'title': '型号确认：U1 24Cxx → AT24C16N DIP-8',
     'authorization_type': 'model_confirmation',
     'reason': '原图仅标 24Cxx，指挥端确认具体型号为 24C16N',
     'refs': ['U1'], 'query': '24C16 DIP-8', 'candidate_code': 'C2688460'},
    {'id': 'C2', 'title': '型号确认：U5 PIC_18_PINS → PIC16F84A-04I/P PDIP-18',
     'authorization_type': 'model_confirmation',
     'reason': '原图仅标 18 脚 PIC，指挥端确认具体型号为 PIC16F84A-04I/P',
     'refs': ['U5'], 'query': 'PIC16F84A DIP-18', 'candidate_code': 'C646934'},
    {'id': 'C3', 'title': '型号确认：U6 PIC_8_PINS → PIC12F629-I/P DIP-8',
     'authorization_type': 'model_confirmation',
     'reason': '原图仅标 8 脚 PIC，指挥端确认具体型号为 PIC12F629-I/P',
     'refs': ['U6'], 'query': 'PIC12F629 DIP-8', 'candidate_code': 'C9785'},
    {'id': 'C4', 'title': '型号确认：RV1 1K 电位器 → 3296W-1-102 直插',
     'authorization_type': 'model_confirmation',
     'reason': '原图仅标 1K，指挥端确认采用 3296W 1kΩ 直插电位器',
     'refs': ['RV1'], 'query': '1K 电位器 直插 3296', 'candidate_code': 'C48997938'},
    {'id': 'C5', 'title': '封装差异授权：P1 CONN_2 → KF301-5.0-2P',
     'authorization_type': 'package_change',
     'reason': '原封装 Altech AK300 45° 弯插无现货，指挥端接受 2P P=5mm 直插 KF301-5.0-2P',
     'refs': ['P1'], 'query': 'KF301-2P 5.0mm 接线端子', 'candidate_code': 'C474881'},
    {'id': 'C6', 'title': '规格确认：C4=0 瓷片电容（需指定容量）',
     'authorization_type': 'model_confirmation',
     'reason': 'C4 标值为 0（未指定容量），需指挥端给出明确容量；默认不填',
     'refs': ['C4'], 'query': '', 'candidate_code': None},
    {'id': 'C7', 'title': '型号确认：D10 SCHOTTKY DO-35（需指定型号）',
     'authorization_type': 'model_confirmation',
     'reason': 'D10 仅标 SCHOTTKY，需指挥端明确型号/可接受封装；默认不填',
     'refs': ['D10'], 'query': '', 'candidate_code': None},
)


def _items(raw):
    try:
        obj = json.loads(raw['content'][0]['text'])
        return [x.get('productVO', x)
                for x in obj['result']['searchResult']['items']]
    except (KeyError, TypeError, ValueError, IndexError):
        return []


def _stock(vo):
    try:
        return int(vo.get('stockNumber') or 0)
    except (TypeError, ValueError):
        return 0


def main():
    cred = json.load(open(CRED, encoding='utf-8'))
    client = MCPClient('https://agent.szlcsc.com/mcp',
                       token=cred['access_token'])
    client.initialize()
    ir = read(SAMPLE)
    sidecar = json.load(open(MAP_FILE, encoding='utf-8'))['refs']
    by_ref = {c.ref: c for c in ir.components}
    mapped = set(sidecar)
    non_proc = sorted(c.ref for c in ir.components
                      if not is_procurement_component(c))
    review_groups = []
    for g in GROUPS:
        cand = None
        if g['query'] and g['candidate_code']:
            raw = client.call_tool('search_components',
                                   {'keyword': g['query'], 'page_size': 12})
            time.sleep(0.12)
            hit = next((v for v in _items(raw)
                        if v.get('productCode') == g['candidate_code']), None)
            if hit and _stock(hit) > 0 and hit.get('stockStatus') in (
                    '有货', '充足'):
                cand = {'product_code': hit['productCode'],
                        'model': hit.get('productModel', ''),
                        'package': hit.get('encapsulationModel', ''),
                        'stock_status': hit.get('stockStatus', ''),
                        'stock_number': _stock(hit),
                        'query': g['query'],
                        'basis': f'真 MCP search_components({g["query"]}) 现货核对'}
        refs = [r for r in g['refs'] if r in by_ref and r not in mapped]
        review_groups.append({
            'group_id': g['id'], 'title': g['title'],
            'authorization_type': g['authorization_type'],
            'reason': g['reason'], 'refs': refs, 'candidate': cand,
            'status': ('ready' if cand and refs else 'needs_input'),
        })

    covered = set(non_proc)
    for g in review_groups:
        covered.update(g['refs'])
    uncovered = sorted(c.ref for c in ir.components
                       if is_procurement_component(c)
                       and c.ref not in mapped and c.ref not in covered)

    data = {
        'sample': 'pic_programmer.kicad_pcb',
        'policy': '候选均来自真实立创 MCP；仅在指挥端显式 approved_by + reason 后由 '
                  '<stem>.lcsc_approval.json 注入，脚本绝不自动批准',
        'component_total': len(ir.components),
        'sidecar_mapped': len(mapped),
        'non_procurement_excluded': non_proc,
        'procurement_total': sum(1 for c in ir.components
                                 if is_procurement_component(c)),
        'groups': review_groups,
        'uncovered': uncovered,
    }
    with open(JSON_OUT, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    lines = ['# pic_programmer 待确认器件审批清单（004-1）', '',
             '> 所有候选均由真实立创商城 MCP 查得并核对库存；本清单**不自动注入**。',
             '> 指挥端确认某组后，运行：',
             '> `python3 scripts/apply_partno_approval.py --groups A,B1,B2,C1,C2,C3,C4,C5 '
             '--approved-by "指挥端"`，生成 `<stem>.lcsc_approval.json` 后重跑评测。', '',
             f"- 总器件 {data['component_total']}，sidecar 已核对现货 {data['sidecar_mapped']}，"
             f"BOM 采购件 {data['procurement_total']}",
             f"- 非采购件（安装孔/焊盘跳线，已从 S 维分母排除）："
             f"{', '.join(non_proc) or '无'}", '']
    for g in review_groups:
        lines.append(f"## {g['group_id']}｜{g['title']}")
        lines.append(f"- 位号：{', '.join(g['refs']) or '无'}")
        lines.append(f"- 授权类型：`{g['authorization_type']}`｜状态：`{g['status']}`")
        if g['candidate']:
            c = g['candidate']
            lines.append(f"- 真 MCP 候选：`{c['product_code']}` {c['model']}｜"
                         f"封装 {c['package']}｜{c['stock_status']} {c['stock_number']}")
        else:
            lines.append('- 真 MCP 候选：无（需指挥端给出明确型号/容量）')
        lines.append(f"- 需确认：{g['reason']}")
        lines.append('')
    if uncovered:
        lines.append('## 未覆盖器件：' + ', '.join(uncovered))
    with open(MD_OUT, 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines) + '\n')
    print('审批清单已生成:', JSON_OUT, MD_OUT)
    print('ready 分组:', [g['group_id'] for g in review_groups
                        if g['status'] == 'ready'])
    print('needs_input 分组:', [g['group_id'] for g in review_groups
                             if g['status'] == 'needs_input'])
    print('uncovered:', uncovered)


if __name__ == '__main__':
    main()
