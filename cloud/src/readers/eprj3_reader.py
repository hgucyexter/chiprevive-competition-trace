"""eprj3 真实解析器（确定性、零 LLM、仅标准库）。

把文件夹化的 .eprj3 工程归一为 BoardIR，与 kicad_reader 输出同一中间表示，
下游评分/提质无需关心原始格式。

解析管线：
  discover 工程目录 -> 解析 .epcb2/.esch2 -> 建立封装索引 ->
  逐 PCB 段提取器件/焊盘/网络/板框/层叠 -> 组装 BoardIR。

依据官方文档（见 ../../reference/format_skill/）：
  PCB 坐标单位 mil（本模块统一换算为 mm）；
  COMPONENT/ATTR/PAD_NET 同生命周期；PAD_NET 键式 id 定位焊盘；
  铜层 layerType ∈ TOP/BOTTOM/SIGNAL/PLANE。
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from board_ir import (BoardIR, BoardOutline, Component, Documents,
                      Net, Pad, ProjectInfo, Stackup)
import eprj3
from eprj3 import model as emodel
from eprj3.errors import Eprj3FormatError
from process_capability import ManufacturingFeaturesBuilder
from observability import Diagnostics

# 铜层（导电）层类型
COPPER_LAYER_TYPES = {"TOP", "BOTTOM", "SIGNAL", "PLANE"}
# 立创商城编号可能出现的属性键
_LCSC_KEYS = ("LCSC", "JLCPCB", "JLCPCB Part Number")


# ---------------------------------------------------------------- 封装索引
def _build_footprint_index(pcb_sources, diagnostics):
    """汇总所有 FOOTPRINT 段：uuid -> {pads: {padId:(cx,cy)}, has_hole}。"""
    index = {}
    for src in pcb_sources:
        for seg in src.by_type("FOOTPRINT"):
            pads = {}
            has_hole = False
            for rec in seg.resolve().values():
                if rec.type != "PAD" or not rec.payload:
                    continue
                p = rec.payload
                try:
                    pads[rec.id] = (float(p.get("centerX", 0.0)),
                                    float(p.get("centerY", 0.0)))
                except (TypeError, ValueError):
                    # 坏坐标不再静默丢弃（C10）：记录诊断后跳过该焊盘
                    diagnostics.record(
                        "EPRJ3_BAD_PAD_COORD",
                        "焊盘 centerX/centerY 无法解析",
                        source=src.path, line_no=rec.line_no,
                        context=rec.id)
                    continue
                if p.get("layerId") == 12 or p.get("hole"):
                    has_hole = True
            index[seg.uuid] = {"pads": pads, "has_hole": has_hole}
    return index


def _rotate(lx, ly, angle_deg):
    r = math.radians(angle_deg)
    c, s = math.cos(r), math.sin(r)
    return lx * c - ly * s, lx * s + ly * c


# ---------------------------------------------------------------- 焊盘
def _build_pads(seg, comp_id, cx, cy, angle, mirror, fp_info,
                diagnostics):
    pads = []
    for rec in seg.resolve().values():
        if rec.type != "PAD_NET" or not rec.payload:
            continue
        try:
            keyed = eprj3.parse_keyed_id(rec.id)
        except Eprj3FormatError:
            # 坏键式 id 不再静默丢弃（C11）：记录诊断后跳过
            diagnostics.record(
                "EPRJ3_BAD_PADNET_ID", "PAD_NET 键式 id 无法解析",
                source=seg.path if hasattr(seg, "path") else "",
                line_no=rec.line_no, context=rec.id)
            continue
        if len(keyed) < 4 or keyed[1] != comp_id:
            continue
        pad_num, pad_id = str(keyed[2]), str(keyed[3])
        net = str(rec.payload.get("padNet", ""))

        abs_x = abs_y = None
        if fp_info is not None and pad_id in fp_info["pads"]:
            lx, ly = fp_info["pads"][pad_id]
            if mirror:
                lx = -lx
            rx, ry = _rotate(lx, ly, angle)
            abs_x = eprj3.mil_to_mm(cx + rx)
            abs_y = eprj3.mil_to_mm(cy + ry)
        if abs_x is None:
            # 缺封装几何时不臆造焊盘坐标，回退到器件原点（num/net 仍准确）
            abs_x = eprj3.mil_to_mm(cx)
            abs_y = eprj3.mil_to_mm(cy)
        pads.append(Pad(num=pad_num, x=abs_x, y=abs_y, net=net))
    pads.sort(key=lambda d: (len(d.num), d.num))
    return pads


# ---------------------------------------------------------------- 器件
def _build_component(seg, comp_rec, fp_index, diagnostics):
    p = comp_rec.payload
    comp_id = comp_rec.id
    attrs = emodel.attr_map(seg, comp_id)

    cx = float(p.get("x", 0.0))
    cy = float(p.get("y", 0.0))
    angle = float(p.get("angle", p.get("rotation", 0.0)))
    mirror = bool(p.get("isMirror", False))

    fp_uuid = attrs.get(emodel.K_FOOTPRINT, "")
    fp_info = fp_index.get(fp_uuid)
    if fp_info is None:
        mount = "unknown"
        diagnostics.record(
            "EPRJ3_UNKNOWN_MOUNT",
            "缺少封装索引，贴装类型无法判定，记 unknown（不猜 SMT/THT）",
            context=attrs.get(emodel.K_DESIGNATOR, ""))
    else:
        mount = "tht" if fp_info["has_hole"] else "smt"

    lcsc = ""
    for k in _LCSC_KEYS:
        if attrs.get(k):
            lcsc = attrs[k]
            break

    pads = _build_pads(seg, comp_id, cx, cy, angle, mirror, fp_info,
                       diagnostics)
    return Component(
        ref=attrs.get(emodel.K_DESIGNATOR, ""),
        value=attrs.get(emodel.K_COMMENT, attrs.get(emodel.K_VALUE, "")),
        footprint=fp_uuid,
        lcsc=lcsc,
        mount=mount,
        x=eprj3.mil_to_mm(cx),
        y=eprj3.mil_to_mm(cy),
        pads=pads,
    )


# ---------------------------------------------------------------- 板框
def _extract_outline(seg) -> BoardOutline:
    resolved = seg.resolve()
    for rec in resolved.values():
        if rec.type == "BOARD" and rec.payload and rec.payload.get("path"):
            w, h = eprj3.bbox_mm(rec.payload["path"])
            if w > 0:
                return BoardOutline(w, h)
    for rec in resolved.values():
        if rec.type == "POLY" and rec.payload:
            p = rec.payload
            if p.get("polyType") == "BOARD_OUTLINE" or p.get("layerId") == 11:
                w, h = eprj3.bbox_mm(p.get("path", []))
                if w > 0:
                    return BoardOutline(w, h)
    return BoardOutline()


def _count_copper_layers(seg) -> int:
    """统计**启用**的铜层数量。

    嘉立创EDA 模板会在 PCB 源文件中写出 32 个 InnerN（layerType=SIGNAL，
    use=false）占位层；只按 layerType 计数会把 2 层板误读成 34 层
    （v1.7 复刻实测发现）。`use` 缺失的旧夹具按启用计，保持向后兼容。
    """
    n = 0
    for rec in seg.resolve().values():
        if rec.type != "LAYER" or not rec.payload:
            continue
        if rec.payload.get("layerType") not in COPPER_LAYER_TYPES:
            continue
        if rec.payload.get("use") is False:
            continue
        n += 1
    return n


# ---------------------------------------------------------------- 工程
def _index_version(project, diagnostics) -> str:
    if project.index_file is None:
        return ""
    try:
        src = eprj3.parse_file(project.index_file.path)
    except (OSError, Eprj3FormatError) as exc:
        # 版本解析失败不再静默回空串（C12）：记录诊断后回退
        diagnostics.record(
            "EPRJ3_BAD_INDEX_VERSION",
            f"工程索引版本无法解析: {exc}",
            source=project.index_file.path)
        return ""
    for seg in src.segments:
        if seg.head and seg.head.get("editVersion"):
            return str(seg.head["editVersion"])
    return ""


# ---------------------------------------------------------------- 可制造性几何
def _aabb_clearances(boxes, window: int = 30, max_samples: int = 400):
    """同层铜箔/焊盘 AABB 最近间距（mm，近似，确定性抽样）。"""
    boxes = sorted(boxes, key=lambda b: (b[0], b[1]))
    samples = []
    for i, (x1, y1, hw1, hh1, l1) in enumerate(boxes):
        for j in range(i + 1, min(i + window, len(boxes))):
            x2, y2, hw2, hh2, l2 = boxes[j]
            if l1 != l2:
                continue
            if x2 - x1 > hw1 + hw2 + 5.0:
                break
            dx = max(0.0, abs(x1 - x2) - (hw1 + hw2))
            dy = max(0.0, abs(y1 - y2) - (hh1 + hh2))
            samples.append(round(math.hypot(dx, dy), 4))
            if len(samples) >= max_samples:
                return samples
        if len(samples) >= max_samples:
            break
    return samples


def _extract_manufacturing(pcb_sources, diagnostics):
    """从 LINE/VIA/PAD 真实图元提取线宽/孔径/环宽/近似间距（mil -> mm）。"""
    builder = ManufacturingFeaturesBuilder()
    pad_boxes = []
    for src in pcb_sources:
        for seg in src.segments:
            if seg.deleted:
                continue
            for rec in seg.resolve().values():
                if not rec.payload:
                    continue
                p = rec.payload
                try:
                    if rec.type == "LINE":
                        builder.add_trace_width(eprj3.mil_to_mm(p["width"]))
                    elif rec.type == "VIA":
                        hole = float(p["holeDiameter"])
                        via = float(p["viaDiameter"])
                        builder.add_hole(eprj3.mil_to_mm(hole))
                        if via > hole:
                            builder.add_annular_ring(
                                builder.annular_from_pad(
                                    eprj3.mil_to_mm(via),
                                    eprj3.mil_to_mm(hole)))
                    elif rec.type == "PAD":
                        dp = p.get("defaultPad") or {}
                        pad_w = float(dp.get("width", 0.0))
                        pad_h = float(dp.get("height", pad_w))
                        cx = float(p.get("centerX", 0.0))
                        cy = float(p.get("centerY", 0.0))
                        layer = p.get("layerId", 0)
                        if pad_w > 0 and pad_h > 0:
                            pad_boxes.append((
                                eprj3.mil_to_mm(cx), eprj3.mil_to_mm(cy),
                                eprj3.mil_to_mm(pad_w) / 2.0,
                                eprj3.mil_to_mm(pad_h) / 2.0, layer))
                        if p.get("hole"):
                            hole_w = float(p["hole"].get("width", 0.0))
                            builder.add_hole(eprj3.mil_to_mm(hole_w))
                            if pad_w > hole_w:
                                builder.add_annular_ring(
                                    builder.annular_from_pad(
                                        eprj3.mil_to_mm(pad_w),
                                        eprj3.mil_to_mm(hole_w)))
                except (TypeError, ValueError, KeyError) as exc:
                    diagnostics.record(
                        "EPRJ3_BAD_DFM_GEOMETRY",
                        f"可制造性图元无法解析: {exc}",
                        source=src.path, line_no=rec.line_no,
                        context=rec.id)
    # D14：同层铜箔/焊盘 AABB 最近间距（近似，确定性抽样）
    for gap in _aabb_clearances(pad_boxes):
        builder.add_clearance(gap)
    return builder.build()


def read(path, diagnostics=None) -> BoardIR:
    """解析 .eprj3 工程目录 -> BoardIR。"""
    diagnostics = diagnostics or Diagnostics()
    project = eprj3.discover(path)

    pcb_sources = [eprj3.parse_file(pf.path) for pf in project.pcb_files]
    fp_index = _build_footprint_index(pcb_sources, diagnostics)

    ir = BoardIR(
        project=ProjectInfo(name=project.name, format="eprj3",
                            version=_index_version(project, diagnostics)),
        stackup=Stackup(),
        documents=Documents(),
        board=BoardOutline(),
        manufacturing=_extract_manufacturing(pcb_sources, diagnostics),
    )

    net_members = {}
    copper_layer_count = 0
    outline = BoardOutline()

    for src in pcb_sources:
        for seg in src.by_type("PCB"):
            resolved = seg.resolve()
            for rec in resolved.values():
                if rec.type == "COMPONENT" and rec.payload:
                    ir.components.append(
                        _build_component(seg, rec, fp_index, diagnostics))

            # 声明的网络（NET 段），先占位以纳入无连接网络
            for rec in resolved.values():
                if rec.type == "NET":
                    try:
                        keyed = eprj3.parse_keyed_id(rec.id)
                    except Eprj3FormatError:
                        # 坏 NET 键式 id 不再静默（C11）：记录诊断后跳过
                        diagnostics.record(
                            "EPRJ3_BAD_NET_ID",
                            "NET 键式 id 无法解析",
                            source=src.path, line_no=rec.line_no,
                            context=rec.id)
                        continue
                    if len(keyed) >= 2:
                        net_members.setdefault(str(keyed[1]), [])

            copper_layer_count = max(
                copper_layer_count, _count_copper_layers(seg))
            cand = _extract_outline(seg)
            if cand.width_mm > 0:
                outline = cand

    # 焊盘实际连接关系
    for comp in ir.components:
        for pad in comp.pads:
            if pad.net:
                net_members.setdefault(pad.net, []).append(
                    f"{comp.ref}.{pad.num}")

    ir.nets = [
        Net(name=name, members=sorted(members))
        for name, members in sorted(net_members.items())
    ]
    ir.stackup = Stackup(layers=copper_layer_count)
    ir.board = outline
    ir.diagnostics = diagnostics
    return ir


if __name__ == "__main__":
    target = sys.argv[1] if len(sys.argv) > 1 else ""
    board = read(target)
    print("工程:", board.project.name, "| 版本:", board.project.version,
          "| Cu层:", board.stackup.layers)
    print("器件数:", len(board.components),
          "| 贴片:", sum(1 for c in board.components if c.mount == "smt"),
          "| 通孔:", sum(1 for c in board.components if c.mount == "tht"),
          "| 未知:", sum(1 for c in board.components if c.mount == "unknown"))
    print("网络数:", len(board.nets),
          "| 板框(mm):", board.board.width_mm, "x", board.board.height_mm)
