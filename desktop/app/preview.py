"""ChipRevive 桌面版预览数据层（从工程文件真实解析，不用假图）。

load_preview(path) 返回可绘制的图元列表：
  kind='schematic'：解析 .eprj3 工程的 sch/*.esch2（SCH_PAGE 段），
      取 COMPONENT（真实坐标）与 LINE/WIRE（真实导线与网络名）；
      符号外形用统一示意框（源文件不含可缩放符号位图），坐标与连线是真实的。
  kind='pcb'：用 ChipRevive 自己的 readers 解析出 BoardIR，画板框、
      器件外框（焊盘包围盒）与逐焊盘（含网络名）。
所有坐标统一换算为 mm（原理图源码单位 ×0.254，即 1 单位=10mil）。
"""
import glob
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CORE = os.path.join(ROOT, 'core')
if CORE not in sys.path:
    sys.path.insert(0, CORE)

SCH_UNIT_MM = 0.254          # 嘉立创 EDA 原理图源码 1 单位 = 10 mil


def _fit_bbox(items):
    xs, ys = [], []
    for it in items:
        k = it[0]
        if k == 'wire':
            _, x1, y1, x2, y2, _n = it
            xs += [x1, x2]
            ys += [y1, y2]
        elif k == 'comp':
            _, x, y, w, h, _ref, _v = it
            xs += [x - w / 2, x + w / 2]
            ys += [y - h / 2, y + h / 2]
        elif k == 'pad':
            xs.append(it[1])
            ys.append(it[2])
        elif k == 'outline':
            _, w, h = it
            xs += [0, w]
            ys += [0, h]
    if not xs:
        return (0.0, 0.0, 10.0, 10.0)
    return (min(xs), min(ys), max(xs), max(ys))


def _load_schematic(proj_dir):
    """解析 .eprj3 的 sch/**/*.esch2 → 每页图元（真实坐标/连线，mm）。"""
    try:
        import eprj3
        from eprj3 import model as emodel
    except ImportError:
        return None
    pages = []
    files = sorted(glob.glob(os.path.join(proj_dir, 'sch', '*', '*.esch2')) +
                   glob.glob(os.path.join(proj_dir, 'sch', '*.esch2')))
    for f in files:
        try:
            src = eprj3.parse_file(f)
        except Exception:
            continue
        for seg in src.segments:
            if seg.doc_type != 'SCH_PAGE':
                continue
            page_name = ''
            items = []
            for rec in seg.resolve().values():
                p = rec.payload or {}
                if rec.type == 'META':
                    page_name = str(p.get('title') or p.get('schematic') or '')
                elif rec.type == 'COMPONENT':
                    try:
                        x = float(p.get('x', 0)) * SCH_UNIT_MM
                        y = float(p.get('y', 0)) * SCH_UNIT_MM
                    except (TypeError, ValueError):
                        continue
                    am = emodel.attr_map(seg, rec.id)
                    ref = am.get(emodel.K_DESIGNATOR, '')
                    val = am.get(emodel.K_VALUE, '')
                    items.append(('comp', x, y, 20 * SCH_UNIT_MM,
                                  8 * SCH_UNIT_MM, ref, val))
                elif rec.type == 'LINE':
                    g = str(p.get('lineGroup', ''))
                    try:
                        items.append(('wire', float(p['startX']) * SCH_UNIT_MM,
                                      float(p['startY']) * SCH_UNIT_MM,
                                      float(p['endX']) * SCH_UNIT_MM,
                                      float(p['endY']) * SCH_UNIT_MM, g))
                    except (KeyError, TypeError, ValueError):
                        continue
            nets = {}
            for rec in seg.resolve().values():
                if rec.type != 'WIRE' or not rec.payload:
                    continue
                am = emodel.attr_map(seg, rec.id)
                if am.get('NET'):
                    nets[rec.id] = am['NET']
            for i, it in enumerate(items):
                if it[0] == 'wire' and it[5] in nets:
                    items[i] = ('wire', it[1], it[2], it[3], it[4], nets[it[5]])
            if items:
                pages.append({'name': page_name or os.path.basename(f),
                              'items': items,
                              'bbox': _fit_bbox(items)})
    if not pages:
        return None
    return {'pages': pages, 'unit_note': '原理图源码 1 单位=10mil，已换算 mm；符号为示意框，坐标/连线为真实解析'}


def _load_pcb(path):
    """readers.read → BoardIR → 板框/器件/焊盘图元（mm，真实坐标）。"""
    try:
        from readers import read
    except ImportError:
        return None
    try:
        ir = read(path)
    except Exception:
        return None
    items = []
    for c in ir.components:
        for p in c.pads:
            if p.x is None or p.y is None:
                continue
            items.append(('pad', float(p.x), float(p.y), p.net or ''))
    for c in ir.components:
        pts = [(p.x, p.y) for p in c.pads if p.x is not None and p.y is not None]
        if pts:
            xs = [q[0] for q in pts]
            ys = [q[1] for q in pts]
            w = max(1.2, (max(xs) - min(xs)) + 1.2)
            h = max(0.8, (max(ys) - min(ys)) + 1.0)
            cx, cy = (max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2
        else:
            w, h, cx, cy = 2.0, 1.2, float(c.x or 0.0), float(c.y or 0.0)
        items.append(('comp', cx, cy, w, h, c.ref, c.value))
    ow = float(getattr(ir, 'board', None) and ir.board.width_mm or 0)
    oh = float(getattr(ir, 'board', None) and ir.board.height_mm or 0)
    if ow > 0 and oh > 0:
        items.append(('outline', ow, oh))
    if not items:
        return None
    return {'items': items, 'bbox': _fit_bbox(items),
            'unit_note': f"{ir.project.format or '工程'} 真实坐标（mm）；板框 "
                         f"{ow:.1f}×{oh:.1f} mm" if (ow > 0) else
                         "器件/焊盘真实坐标（mm）；源文件未给出板框"}


def load_preview(path):
    """返回 {'schem':…|None, 'pcb':…|None, 'name':…}；全部来自真实解析。"""
    path = os.path.abspath(path)
    name = os.path.basename(path.rstrip('\\/'))
    out = {'schem': None, 'pcb': None, 'name': name}
    if os.path.isdir(path):
        schem = _load_schematic(path)
        pcb = _load_pcb(path)
        out['schem'] = schem
        out['pcb'] = pcb
    elif path.endswith('.kicad_pcb'):
        out['pcb'] = _load_pcb(path)
    elif path.endswith(('.esch2', '.epcb2')):
        try:
            import eprj3
            src = eprj3.parse_file(path)
            items = []
            for seg in src.segments:
                if seg.doc_type not in ('SCH_PAGE', 'PCB'):
                    continue
                for rec in seg.resolve().values():
                    p = rec.payload or {}
                    if rec.type == 'COMPONENT':
                        try:
                            items.append(('comp', float(p.get('x', 0)) * SCH_UNIT_MM,
                                          float(p.get('y', 0)) * SCH_UNIT_MM,
                                          20 * SCH_UNIT_MM, 8 * SCH_UNIT_MM,
                                          '', ''))
                        except (TypeError, ValueError):
                            pass
            if items:
                out['schem'] = {'pages': [{'name': name, 'items': items,
                                           'bbox': _fit_bbox(items)}],
                                'unit_note': '单文件直接解析'}
        except Exception:
            pass
    return out
