"""KiCad .kicad_pcb reader。

S 表达式解析核心迁移自此前已验证的解析器，扩展了封装名、贴装类型、
LCSC 编号、层叠等提取，并把结果归一为 BoardIR。
"""
import re
import math
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from board_ir import (BoardIR, Component, Pad, Net,
                      ProjectInfo, Stackup, Documents, BoardOutline)
from process_capability import ManufacturingFeaturesBuilder
from observability import Diagnostics


# ---------- S 表达式解析（已验证）----------
def tokenize(s):
    s = re.sub(r';[^\n]*', '', s)
    toks, i, n = [], 0, len(s)
    while i < n:
        c = s[i]
        if c in '()':
            toks.append(c); i += 1
        elif c == '"':
            j, buf = i + 1, []
            while j < n and s[j] != '"':
                if s[j] == '\\' and j + 1 < n:
                    buf.append(s[j + 1]); j += 2; continue
                buf.append(s[j]); j += 1
            toks.append('"' + ''.join(buf) + '"'); i = j + 1
        elif c.isspace():
            i += 1
        else:
            j = i
            while j < n and (not s[j].isspace()) and s[j] not in '()"':
                j += 1
            toks.append(s[i:j]); i = j
    return toks


def parse(tokens):
    it = iter(tokens)

    def walk():
        node = []
        for t in it:
            if t == '(':
                node.append(walk())
            elif t == ')':
                return node
            else:
                node.append(t)
        return node

    root = []
    for t in it:
        if t == '(':
            root.append(walk())
    return root[0] if root else []


def get(node, key):
    for c in node:
        if isinstance(c, list) and c and c[0] == key:
            return c
    return None


def unq(x):
    return x.strip('"') if isinstance(x, str) else x


def rot_pt(x, y, deg):
    r = math.radians(deg)
    c, s_ = math.cos(r), math.sin(r)
    return x * c - y * s_, x * s_ + y * c


# ---------- 业务提取 ----------
def _count_cu_layers(root):
    layers = get(root, 'layers')
    if not layers:
        return 0
    return sum(1 for c in layers
               if isinstance(c, list) and len(c) > 1 and '.Cu' in str(c[1]))


def _mount_type(fp, diagnostics=None, ref=''):
    """D29：属性无法判定时记 unknown 与诊断，不再一律猜 THT。"""
    attr = get(fp, 'attr')
    if attr and len(attr) > 1:
        a = str(attr[1]).lower()
        if 'smd' in a:
            return 'smt'
        if 'through' in a:
            return 'tht'
    if diagnostics is not None:
        diagnostics.record('KICAD_UNKNOWN_MOUNT',
                           '封装属性无法判定 smd/through，标为 unknown（不猜 THT）',
                           context=ref)
    return 'unknown'


def _component(fp, diagnostics=None):
    at = get(fp, 'at')
    fx, fy, frot = (float(at[1]), float(at[2]),
                    float(at[3]) if at and len(at) > 3 else 0.0) if at else (0, 0, 0)

    ref = val = lcsc = ''
    for p in fp:
        if isinstance(p, list) and p and p[0] == 'property' and len(p) >= 3:
            key = unq(p[1])
            if key == 'Reference':
                ref = unq(p[2])
            elif key == 'Value':
                val = unq(p[2])
            elif key in ('LCSC', 'JLCPCB Part Number', 'JLCPCB'):
                lcsc = unq(p[2])

    footprint_name = unq(fp[1]) if len(fp) > 1 else ''
    pads = []
    for pd in fp:
        if not (isinstance(pd, list) and pd and pd[0] == 'pad'):
            continue
        num = unq(pd[1]) if len(pd) > 1 else ''
        pat = get(pd, 'at')
        if not pat:
            continue
        ax, ay = rot_pt(float(pat[1]), float(pat[2]), frot)
        net = get(pd, 'net')
        netname = unq(net[1]) if net and len(net) > 1 else ''
        pads.append(Pad(num=num, x=round(fx + ax, 3),
                        y=round(fy + ay, 3), net=netname))

    return Component(ref=ref, value=val, footprint=footprint_name,
                     lcsc=lcsc, mount=_mount_type(fp, diagnostics, ref),
                     x=fx, y=fy, pads=pads)


# ---------- 可制造性几何提取（真实图元，确定性）----------
def _as_float(node, index, diagnostics, ctx):
    try:
        return float(node[index])
    except (TypeError, ValueError, IndexError):
        diagnostics.record('KICAD_BAD_NUMBER',
                           f'数值无法解析: {node}', context=ctx)
        return None


def _walk_clearance(node, design_rules, diagnostics):
    """D15：递归收集数值型 (clearance X) 设计规则，单独存放不与实测混算。"""
    if isinstance(node, list):
        if node and node[0] == 'clearance' and len(node) > 1:
            val = _as_float(node, 1, diagnostics, 'clearance')
            if val is not None:
                design_rules.append(val)
        for child in node:
            _walk_clearance(child, design_rules, diagnostics)


def _measured_pad_clearances(pad_boxes, max_samples: int = 400,
                             window: int = 30):
    """D15：按焊盘 AABB 计算同层不同网络最近间距（近似，确定性抽样）。"""
    boxes = sorted(pad_boxes, key=lambda b: (b[0], b[1]))
    out = []
    for i, (x1, y1, hw1, hh1, net1, lay1) in enumerate(boxes):
        for j in range(i + 1, min(i + window, len(boxes))):
            x2, y2, hw2, hh2, net2, lay2 = boxes[j]
            if net1 and net1 == net2:
                continue
            if lay1 != lay2:
                continue
            if x2 - x1 > hw1 + hw2 + 5.0:
                break
            dx = max(0.0, abs(x1 - x2) - (hw1 + hw2))
            dy = max(0.0, abs(y1 - y2) - (hh1 + hh2))
            gap = round(math.hypot(dx, dy), 4)
            out.append(gap)
            if len(out) >= max_samples:
                return out
    return out


def _extract_manufacturing(root, diagnostics):
    """返回 (ManufacturingFeatures, 逐网络最小线宽)；含 D4/D15 实测几何。"""
    builder = ManufacturingFeaturesBuilder()
    design_rules = []
    net_widths = {}
    pad_boxes = []
    for node in root:
        if not (isinstance(node, list) and node):
            continue
        head = node[0]
        if head in ('segment', 'gr_line'):
            w = get(node, 'width')
            if w and len(w) > 1:
                val = _as_float(w, 1, diagnostics, head)
                if val is not None:
                    builder.add_trace_width(val)
                    if head == 'segment':
                        net_n = get(node, 'net')
                        if net_n and len(net_n) > 1:
                            name = unq(net_n[1])
                            if name:
                                net_widths[name] = min(net_widths.get(name, val), val)
        elif head == 'via':
            size_n = get(node, 'size')
            drill_n = get(node, 'drill')
            if drill_n and len(drill_n) > 1:
                d = _as_float(drill_n, 1, diagnostics, 'via drill')
                if d is not None:
                    builder.add_hole(d)
                    if size_n and len(size_n) > 1:
                        s = _as_float(size_n, 1, diagnostics, 'via size')
                        if s is not None and s > d:
                            builder.add_annular_ring(
                                builder.annular_from_pad(s, d))
        elif head == 'footprint':
            for pd in node:
                if not (isinstance(pd, list) and pd and pd[0] == 'pad'):
                    continue
                pat = get(pd, 'at')
                size_n = get(pd, 'size')
                lay_n = get(pd, 'layers')
                net_n = get(pd, 'net')
                px, py = (float(pat[1]), float(pat[2])) if pat and len(pat) > 2 else (0.0, 0.0)
                if size_n and len(size_n) > 2:
                    try:
                        sx, sy = float(size_n[1]), float(size_n[2])
                        pad_boxes.append((px, py, sx / 2.0, sy / 2.0,
                                          unq(net_n[1]) if net_n and len(net_n) > 1 else '',
                                          tuple(unq(x) for x in lay_n[1:]) if lay_n else ('F.Cu',)))
                    except (TypeError, ValueError):
                        pass
                drill_n = get(pd, 'drill')
                if drill_n and len(drill_n) > 1:
                    d = _as_float(drill_n, 1, diagnostics, 'pad drill')
                    if d is not None:
                        builder.add_hole(d)
                        if size_n and len(size_n) > 1:
                            s = _as_float(size_n, 1, diagnostics, 'pad size')
                            if s is not None and s > d:
                                builder.add_annular_ring(
                                    builder.annular_from_pad(s, d))
    _walk_clearance(root, design_rules, diagnostics)
    for gap in _measured_pad_clearances(pad_boxes):
        builder.add_clearance(gap)
    feat = builder.build()
    feat.design_rule_clearances_mm = sorted(set(round(v, 6) for v in design_rules))
    return feat, net_widths


def read(path, diagnostics=None) -> BoardIR:
    diagnostics = diagnostics or Diagnostics()
    text = open(path, encoding='utf-8', errors='ignore').read()
    root = parse(tokenize(text))

    ver = get(root, 'version')
    version = str(ver[1]) if ver and len(ver) > 1 else ''
    name = os.path.splitext(os.path.basename(path))[0]

    feat, net_widths = _extract_manufacturing(root, diagnostics)
    ir = BoardIR(
        project=ProjectInfo(name=name, format='kicad', version=version),
        stackup=Stackup(layers=_count_cu_layers(root)),
        documents=Documents(),
        board=BoardOutline(),
        manufacturing=feat,
    )

    for fp in root:
        if isinstance(fp, list) and fp and fp[0] == 'footprint':
            ir.components.append(_component(fp, diagnostics))

    # 汇总网络及成员 + D4 逐网络最小线宽
    net_map = {}
    for comp in ir.components:
        for pad in comp.pads:
            if not pad.net:
                continue
            net_map.setdefault(pad.net, []).append(f'{comp.ref}.{pad.num}')
    ir.nets = [Net(name=n, members=sorted(m),
                   min_width_mm=net_widths.get(n, 0.0))
               for n, m in sorted(net_map.items())]
    for comp in ir.components:
        ws = [net_widths.get(pad.net, 0.0) for pad in comp.pads
              if pad.net and net_widths.get(pad.net, 0.0) > 0]
        comp.min_width_mm = min(ws) if ws else 0.0

    # 诊断实例挂在 IR 上（非 dataclass 字段，不进 to_dict），可被上层取用
    ir.diagnostics = diagnostics
    return ir


if __name__ == '__main__':
    target = sys.argv[1] if len(sys.argv) > 1 else \
        os.path.join(os.path.dirname(__file__), '..', '..', 'data', 'samples',
                     'pic_programmer.kicad_pcb')
    board = read(target)
    print('工程:', board.project.name, '| 版本:', board.project.version,
          '| Cu层:', board.stackup.layers)
    print('器件数:', len(board.components),
          '| 贴片:', sum(1 for c in board.components if c.mount == 'smt'),
          '| 通孔:', sum(1 for c in board.components if c.mount == 'tht'))
    print('网络数:', len(board.nets))
