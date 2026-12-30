"""已核对立创编号 sidecar 注入（003-高2）。

sidecar 与工程同名、后缀 .lcsc_map.json，只含经真实立创 MCP 按
「型号/参数 + 封装 + 现货」三项核对过的 product_code，不得手写臆造。
注入写入 Component.lcsc / Component.mpn，供 supply_by_ref 统一访问器取状态；
未列入 sidecar 的器件保持无料号，S 维诚实记 unknown，不虚增现货率。
"""
import json
import os
from typing import Dict, Optional


def sidecar_path(project_path: str) -> str:
    """工程文件同目录下的 <stem>.lcsc_map.json。"""
    base, _ = os.path.splitext(project_path)
    return base + '.lcsc_map.json'


def load_partno_map(project_path: str) -> Dict[str, dict]:
    """只读加载 sidecar；不存在或格式非法时返回空字典。"""
    path = sidecar_path(project_path)
    if not os.path.exists(path):
        return {}
    try:
        with open(path, encoding='utf-8') as f:
            data = json.load(f)
        refs = data.get('refs') if isinstance(data, dict) else None
        if not isinstance(refs, dict):
            return {}
        return {str(k): v for k, v in refs.items()
                if isinstance(v, dict) and isinstance(v.get('product_code'), str)
                and v['product_code'].startswith('C')}
    except (OSError, ValueError):
        return {}


def inject_partno(ir, mapping: Optional[Dict[str, dict]],
                  diagnostics=None) -> int:
    """把核对过的立创编号写入 IR 器件，返回实际注入条数。"""
    if not mapping:
        return 0
    injected = 0
    for c in ir.components:
        rec = mapping.get(c.ref)
        if not isinstance(rec, dict):
            continue
        code = rec.get('product_code')
        if not isinstance(code, str) or not code.startswith('C'):
            continue
        c.lcsc = code
        if rec.get('model'):
            c.mpn = rec['model']
        injected += 1
        if diagnostics is not None:
            diagnostics.record(
                'PARTNO_INJECTED_FROM_VERIFIED_MAP',
                f'{c.ref} -> {code} ({rec.get("model", "")})',
                context=c.ref)
    return injected


def supply_from_verified_map(ir, mapping: Dict[str, dict]) -> Dict[str, str]:
    """依据已核对快照中的现货状态构造 supply（键为真实立创编号）。

    只采纳有明确 stock_status 且 stock_number>0 的条目；其余不写入，
    由 scoring.supply_by_ref 披露 unknown，绝不把未核对器件算作现货。
    """
    out = {}
    for c in ir.components:
        rec = mapping.get(c.ref)
        if not isinstance(rec, dict):
            continue
        code = rec.get('product_code')
        try:
            stock = int(rec.get('stock_number') or 0)
        except (TypeError, ValueError):
            stock = 0
        if (isinstance(code, str) and code.startswith('C')
                and stock > 0
                and rec.get('stock_status') in ('有货', '充足', 'instock')):
            out[code] = 'instock'
    return out
