"""已核对立创编号 sidecar 注入（003-高2）+ 指挥端显式审批（004-1）。

两类来源，均不得手写臆造：
  1. sidecar `<stem>.lcsc_map.json`：经真实立创 MCP 按「型号/参数 + 封装 +
     现货」三项核对一致的候选（无型号/封装变更）；
  2. 审批单 `<stem>.lcsc_approval.json`：当器件型号含糊、精确封装无现货或
     需封装/型号替代时，必须逐项写明 status='approved'、approved_by、
     reason，且 product_code 经真实 MCP 核对为现货，才允许注入。

未列入两者的器件保持无料号，S 维诚实记 unknown，不虚增现货率。
"""
import json
import os
from typing import Dict, Optional


def sidecar_path(project_path: str) -> str:
    """工程文件同目录下的 <stem>.lcsc_map.json。"""
    base, _ = os.path.splitext(project_path)
    return base + '.lcsc_map.json'


def approval_path(project_path: str) -> str:
    """工程文件同目录下的 <stem>.lcsc_approval.json（指挥端显式审批）。"""
    base, _ = os.path.splitext(project_path)
    return base + '.lcsc_approval.json'


def _valid_code(v) -> bool:
    return isinstance(v, str) and v.startswith('C') and v[1:].isdigit()


def _read_json(path: str) -> dict:
    if not os.path.exists(path):
        return {}
    try:
        with open(path, encoding='utf-8') as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def load_partno_map(project_path: str) -> Dict[str, dict]:
    """只读加载 sidecar；不存在或格式非法时返回空字典。"""
    refs = _read_json(sidecar_path(project_path)).get('refs')
    if not isinstance(refs, dict):
        return {}
    return {str(k): v for k, v in refs.items()
            if isinstance(v, dict) and _valid_code(v.get('product_code'))}


def load_partno_approval(project_path: str,
                         diagnostics=None) -> Dict[str, dict]:
    """只读加载指挥端显式审批单；拒绝任何字段缺失或未批准条目。

    审批必须同时满足：status=='approved'、approved_by 非空、reason 非空、
    product_code 为真实立创编号（C+数字）、stock_number>0 且 stock_status
    为现货状态。任一条件不满足即拒绝该条并记诊断，绝不静默采纳。
    """
    data = _read_json(approval_path(project_path))
    refs = data.get('refs')
    if not isinstance(refs, dict):
        return {}
    out = {}
    for ref, rec in refs.items():
        if not isinstance(rec, dict):
            continue
        why = None
        if rec.get('status') != 'approved':
            why = 'status 非 approved'
        elif not str(rec.get('approved_by') or '').strip():
            why = '缺少 approved_by'
        elif not str(rec.get('reason') or '').strip():
            why = '缺少 reason'
        elif not _valid_code(rec.get('product_code')):
            why = 'product_code 非法'
        else:
            try:
                stock = int(rec.get('stock_number') or 0)
            except (TypeError, ValueError):
                stock = 0
            if stock <= 0 or rec.get('stock_status') not in (
                    '有货', '充足', 'instock'):
                why = '非现货或库存未知'
        if why:
            if diagnostics is not None:
                diagnostics.record('PARTNO_APPROVAL_REJECTED',
                                   f'{ref} 审批未采纳：{why}',
                                   context=ref)
            continue
        out[str(ref)] = dict(rec, basis=rec.get('basis')
                             or f'真 MCP 核对 + 指挥端显式批准（{rec["reason"]}）')
        if diagnostics is not None:
            diagnostics.record('PARTNO_APPROVAL_APPLIED',
                               f'{ref} -> {rec["product_code"]} '
                               f'({rec["reason"]})',
                               context=ref)
    return out


def load_verified_partno_map(project_path: str,
                             diagnostics=None) -> Dict[str, dict]:
    """合并 sidecar 与指挥端显式审批单（审批单优先覆盖同 ref）。"""
    merged = load_partno_map(project_path)
    merged.update(load_partno_approval(project_path, diagnostics))
    return merged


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
