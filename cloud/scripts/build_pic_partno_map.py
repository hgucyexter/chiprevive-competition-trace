"""为 pic_programmer 样例补真实立创编号（003-高2，严格核对、不臆造）。

口径：
  - 只用真实立创 MCP 查询候选（本机 OAuth 凭据文件，不硬编码/不回显 token）；
  - 只采纳「型号/参数 + THT 封装 + 现货」三项全部核对一致的候选；
  - 型号含糊（PIC_8_PINS / 24Cxx / SUPP40 / 0 等）、封装不匹配或库存为 0
    一律不写入映射，留待指挥端确认，记入证据文件 unresolved；
  - 输出 sidecar 映射 data/samples/pic_programmer.lcsc_map.json 与
    完整证据 reports/pic_programmer_partno_evidence.json。
"""
import json
import os
import re
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'src'))
from mcp_client import MCPClient  # noqa: E402
from readers import read  # noqa: E402

CRED = os.path.join(os.environ.get('LOCALAPPDATA', ''), 'ChipRevive',
                    'lcsc_oauth.json')
SAMPLE = os.path.join(ROOT, 'data', 'samples', 'pic_programmer.kicad_pcb')
MAP_OUT = os.path.join(ROOT, 'data', 'samples', 'pic_programmer.lcsc_map.json')
EVIDENCE_OUT = os.path.join(ROOT, 'reports',
                            'pic_programmer_partno_evidence.json')


def _parse(raw):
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


def _items(raw):
    res = _parse(raw)
    try:
        return [x.get('productVO', x)
                for x in res['result']['searchResult']['items']]
    except (KeyError, TypeError):
        return []


def _stock(vo):
    try:
        return int(vo.get('stockNumber') or 0)
    except (TypeError, ValueError):
        return 0


def _instock(vo):
    return _stock(vo) > 0 and vo.get('stockStatus') in ('有货', '充足')


def _norm(s):
    return str(s or '').replace('µ', 'u').replace(',', '.').lower()


def _ohm(value):
    """把 10K / 5,1K / 220 / 6.2K 归一为 kΩ 数值。"""
    s = _norm(value).replace('ω', '').replace('k', 'k')
    m = re.fullmatch(r'([0-9.]+)(k)?', s)
    if not m:
        return None
    return float(m.group(1)) * (1000 if m.group(2) else 1)


def _cap_uf(value):
    """把 100nF / 10nF / 22uF/25V / 100µF 归一为 nF。"""
    s = _norm(value).split('/')[0]
    m = re.fullmatch(r'([0-9.]+)(u|n|p)f?', s)
    if not m:
        return None
    v = float(m.group(1))
    return v * {'u': 1000, 'n': 1, 'p': 0.001}[m.group(2)]


def _qa_plan(c):
    """按器件类别返回 (query, matcher_name, reason_if_unresolved)。"""
    v, fp = c.value, getattr(c, 'footprint', '') or ''
    vq = _norm(v)
    if 'Resistor_THT:R_Axial_DIN0207' in fp:
        ohm = _ohm(v)
        if ohm is None:
            return None, None, '电阻值无法解析'
        return f'{vq} 插件 电阻 1/4W', ('axial_resistor', ohm), ''
    if 'Capacitor_THT:C_Disc_D5.1mm' in fp:
        nf = _cap_uf(v)
        if nf is None:
            return None, None, '电容值无法解析（如 C4=0 无明确容量）'
        return f'{int(nf) if nf == int(nf) else nf}nF 瓷片电容 插件 P=5mm', (
            'disc_capacitor', nf), ''
    if 'Capacitor_THT:CP_Axial' in fp or 'Capacitor_THT:C_Axial' in fp:
        nf = _cap_uf(v)
        if nf is None:
            return None, None, '电解电容值无法解析'
        uf = nf / 1000.0
        return f'{int(uf) if uf == int(uf) else uf}uF 电解电容 插件', (
            'electrolytic', nf), ''
    if 'Inductor_THT:L_Radial' in fp:
        return ('22uH 插件 D7.8 P5.0mm', ('inductor', 22.0),
                '原封装 D7.8mm/P5.00mm，候选封装尺寸不一致则不采纳')
    if c.ref == 'D1' and v == '1N4004':
        return '1N4004', ('model_exact', '1N4004', ('DO-41', 'DO-35')), ''
    if v == 'BAT43':
        return 'BAT43 DO-35', ('model_exact', 'BAT43', ('DO-204AH', 'DO-35')), (
            '精确 DO-35 无现货，不以 SOD-123/323 贴片冒充')
    if c.ref == 'U3' and v == '7805':
        return 'L7805CV TO-220', ('model_prefix', '7805', ('TO-220',)), ''
    if c.ref == 'U4' and v == 'LT1373':
        return 'LT1373 DIP-8', ('model_prefix', 'LT1373', ('PDIP-8', 'DIP-8')), ''
    if c.ref == 'U2' and v == '74HC125':
        return '74HC125N', ('model_prefix', '74HC125', ('DIP-14', 'PDIP-14')), ''
    if v == 'BC237':
        return 'BC237 TO-92', ('model_exact', 'BC237', ('TO-92',)), ''
    if v == 'BC307':
        return 'BC307 TO-92', ('model_exact', 'BC307', ('TO-92',)), ''
    if v == 'RED-LED':
        return 'LED 直插 5mm 红色', ('led', '红'), ''
    if v == 'GREEN-LED':
        return 'LED 直插 5mm 绿色', ('led', '绿'), ''
    if v == 'YELLOW-LED':
        return 'LED 直插 5mm 黄色', ('led', '黄'), ''
    if v == 'DB9-FEMAL':
        return 'DB9 母头 直插 焊板', ('db9',), ''
    if v == 'SUPP28' and 'DIP-28' in fp:
        return 'DIP-28 插座', ('socket', '28P'), ''
    if v == 'SUPP40':
        return 'DIP-40 插座', ('socket', '40P'), ''
    if v == 'CONN_2':
        return 'KF301-2P 5.0mm 接线端子', ('terminal', '2P'), ''
    return None, None, ('型号/规格含糊，需指挥端确认具体料号: ' + v)


def _match_axial_resistor(vo, ohm):
    if '插件电阻' not in str(vo.get('productType', '')):
        return False
    pkg = str(vo.get('encapsulationModel', ''))
    if '插件' not in pkg or 'SMD' in pkg:
        return False
    p = vo.get('paramLinkedMap') or {}
    r = _norm(p.get('阻值'))
    m = re.fullmatch(r'([0-9.]+)(k)?ω', r)
    if not m:
        return False
    val = float(m.group(1)) * (1000 if m.group(2) else 1)
    return abs(val - ohm) < 1e-6


def _match_disc_capacitor(vo, nf):
    pkg = str(vo.get('encapsulationModel', ''))
    if '插件' not in pkg or 'P=5mm' not in pkg:
        return False
    name = _norm(vo.get('productName'))
    m = re.search(r'([0-9.]+)(u|n|p)f', name)
    if not m:
        return False
    val = float(m.group(1)) * {'u': 1000, 'n': 1, 'p': 0.001}[m.group(2)]
    return abs(val - nf) < 1e-6


def _match_electrolytic(vo, nf):
    if '电解' not in str(vo.get('productType', '')):
        return False
    pkg = str(vo.get('encapsulationModel', ''))
    if '插件' not in pkg:
        return False
    name = _norm(vo.get('productName', ''))
    m = re.search(r'([0-9.]+)uf', name)
    if not m:
        return False
    return abs(float(m.group(1)) * 1000 - nf) < 1e-6


def _select(vo, spec):
    if not _instock(vo):
        return False
    kind = spec[0]
    if kind == 'axial_resistor':
        return _match_axial_resistor(vo, spec[1])
    if kind == 'disc_capacitor':
        return _match_disc_capacitor(vo, spec[1])
    if kind == 'electrolytic':
        return _match_electrolytic(vo, spec[1])
    if kind == 'inductor':
        pkg = str(vo.get('encapsulationModel', ''))
        return ('插件' in pkg and '22uh' in _norm(vo.get('productName'))
                and ('d7.5' in pkg.lower() or 'd8' in pkg.lower()
                     or 'p5' in pkg.lower()))
    model = str(vo.get('productModel', ''))
    pkg = str(vo.get('encapsulationModel', ''))
    if kind == 'model_exact':
        return (model.lower() == spec[1].lower()
                and any(p.lower() in pkg.lower() for p in spec[2]))
    if kind == 'model_prefix':
        return (spec[1].lower() in model.lower()
                and any(p.lower() in pkg.lower() for p in spec[2]))
    if kind == 'led':
        name = str(vo.get('productName', ''))
        return ('发光二极管/LED' in str(vo.get('productType', ''))
                and ('d=5mm' in pkg.lower() or 'p=2.54mm' in pkg.lower())
                and spec[1] in name and '双色' not in name)
    if kind == 'db9':
        name = str(vo.get('productName', ''))
        return (str(vo.get('productType', '')) == 'D-Sub/VGA连接器'
                and 'D-Sub 母' in name and '9P' in name and '公' not in name
                and '插件' in pkg)
    if kind == 'socket':
        return ('插座' in str(vo.get('productType', ''))
                and spec[1] in str(vo.get('productName', ''))
                and pkg.upper().startswith('DIP-'))
    if kind == 'terminal':
        return '接线端子' in str(vo.get('productType', '')) and spec[1] in pkg
    return False


def main():
    cred = json.load(open(CRED, encoding='utf-8'))
    client = MCPClient('https://agent.szlcsc.com/mcp',
                       token=cred['access_token'])
    client.initialize()
    ir = read(SAMPLE)
    mapping, evidence = {}, {}
    for c in ir.components:
        query, spec, note = _qa_plan(c)
        if not query:
            evidence[c.ref] = {'value': c.value, 'footprint': getattr(c, 'footprint', ''),
                               'query': '', 'status': 'unresolved',
                               'reason': note or spec}
            continue
        raw = client.call_tool('search_components',
                               {'keyword': query, 'page_size': 10})
        time.sleep(0.12)
        vos = _items(raw)
        chosen = next((vo for vo in vos if _select(vo, spec)), None)
        if chosen is None:
            evidence[c.ref] = {
                'value': c.value, 'footprint': getattr(c, 'footprint', ''),
                'query': query, 'status': 'unresolved',
                'reason': note or '候选中无同时满足型号/参数、THT 封装与现货的料号',
                'candidates': [{'product_code': v.get('productCode'),
                                'model': v.get('productModel'),
                                'package': v.get('encapsulationModel'),
                                'stock_status': v.get('stockStatus'),
                                'stock_number': _stock(v)}
                               for v in vos[:5]]}
            continue
        rec = {
            'value': c.value,
            'footprint': getattr(c, 'footprint', ''),
            'query': query,
            'product_code': chosen.get('productCode'),
            'model': chosen.get('productModel'),
            'package': chosen.get('encapsulationModel'),
            'stock_status': chosen.get('stockStatus'),
            'stock_number': _stock(chosen),
            'brand': chosen.get('brandName'),
            'product_url': chosen.get('productUrl'),
            'basis': f'真 MCP search_components({query}) 核对型号/参数+THT封装+现货',
        }
        mapping[c.ref] = rec
        evidence[c.ref] = dict(rec, status='instock')

    out = {
        'sample': 'pic_programmer.kicad_pcb',
        'source': '立创商城自营 MCP search_components 真实查询',
        'policy': '仅采纳型号/参数 + THT 封装 + 现货三项全部一致的候选；含糊/不匹配不写入',
        'component_count': len(ir.components),
        'mapped_count': len(mapping),
        'refs': mapping,
    }
    os.makedirs(os.path.dirname(MAP_OUT), exist_ok=True)
    with open(MAP_OUT, 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    with open(EVIDENCE_OUT, 'w', encoding='utf-8') as f:
        json.dump({'sample': 'pic_programmer.kicad_pcb',
                   'mapped_count': len(mapping),
                   'unresolved_count': len(evidence) - len(mapping),
                   'evidence': evidence}, f, ensure_ascii=False, indent=2)
    print(f'真实核对映射: {len(mapping)}/{len(ir.components)}')
    print('未核对（诚实留空）:')
    for ref, ev in evidence.items():
        if ev['status'] != 'instock':
            print(f"  {ref}: {ev['value']} -> {ev['reason']}")
    print('映射:', MAP_OUT)
    print('证据:', EVIDENCE_OUT)


if __name__ == '__main__':
    main()
