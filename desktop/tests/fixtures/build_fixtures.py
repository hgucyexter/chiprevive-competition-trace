"""确定性生成 eprj3 测试夹具（仅标准库）。

生成的每个记录流都用官方 validate-source.js（reference/format_skill）校验，
确保夹具是"真实格式"而非臆造；数字（器件/网络/板框）在生成时即固定，
供单元测试逐字断言。

运行：python3 build_fixtures.py
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
FIX = os.path.join(HERE, "demo_sensor.eprj3")
CONS = os.path.join(HERE, "consistency.eprj3")

# 固定 uuid / id
FP_SMT = "fp00000000000001"
FP_THT = "fp00000000000002"
PCB_UUID = "pcb00000000000001"
SYM_RES = "sym00000000000001"
SYM_HDR = "sym00000000000002"
PART_RES = "part0000000000001"
PART_HDR = "part0000000000002"
SCHPAGE_UUID = "schpage0000000001"


def _line(rec_type, ticket, rec_id, payload, term=True):
    outer = {"type": rec_type, "ticket": ticket}
    if rec_id is not None:
        outer["id"] = rec_id
    s = json.dumps(outer, separators=(",", ":"))
    if payload is None:
        s += "||"
    else:
        s += "||" + json.dumps(payload, separators=(",", ":"))
    if term:
        s += "|"
    return s


def _doc_head(ticket, doc_type, uuid, client="a1b2c3d4e5f60718",
              extra=None):
    payload = {"docType": doc_type, "client": client, "uuid": uuid,
               "updateTime": 1777537222142, "version": "1777537222142"}
    if extra:
        payload.update(extra)
    return _line("DOCHEAD", ticket, None, payload)


def _write(path, lines):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")


# ============================================================== PCB 图元
def _pad(ticket, pid, num, layer, cx, cy, hole=None):
    """完整 PAD（27 必填字段）。"""
    return _line("PAD", ticket, pid, {
        "groupId": 0, "layerId": layer, "locked": False, "zIndex": -1,
        "netName": "", "num": num, "centerX": cx, "centerY": cy,
        "padAngle": 0, "hole": hole,
        "defaultPad": {"padType": "ELLIPSE", "width": 60, "height": 60},
        "specialPad": [], "padOffsetX": 0, "padOffsetY": 0,
        "relativeAngle": None, "plated": True, "padType": "NORMAL",
        "topSolderExpansion": None, "bottomSolderExpansion": None,
        "topPasteExpansion": None, "bottomPasteExpansion": None,
        "connectMode": None, "spokeSpace": None, "spokeWidth": None,
        "spokeAngle": None, "padLen": 0})


def _footprint_meta(ticket, title):
    return _line("META", ticket, "META", {
        "title": title, "description": "", "tags": [], "source": ""})


def _footprint_smt(ticket_start):
    lines = [_doc_head(ticket_start, "FOOTPRINT", FP_SMT),
             _footprint_meta(ticket_start + 1, "R0603"),
             _pcb_canvas(ticket_start + 2),
             _pad(ticket_start + 3, "pad0000000000001a", "1", 1, -30, 0),
             _pad(ticket_start + 4, "pad0000000000001b", "2", 1, 30, 0)]
    return lines, ticket_start + 5


def _footprint_tht(ticket_start):
    hole = {"holeType": "ROUND", "width": 35, "height": 35}
    lines = [_doc_head(ticket_start, "FOOTPRINT", FP_THT),
             _footprint_meta(ticket_start + 1, "HDR2"),
             _pcb_canvas(ticket_start + 2),
             _pad(ticket_start + 3, "pad0000000000002a", "1", 12, 0, -50,
                  hole),
             _pad(ticket_start + 4, "pad0000000000002b", "2", 12, 0, 50,
                  hole)]
    return lines, ticket_start + 5


def _attr(ticket, comp_id, local, key, value, layer=3):
    """PCB ATTR（20 必填字段）。"""
    pid = comp_id + local
    return _line("ATTR", ticket, pid, {
        "locked": False, "zIndex": -1, "layerId": layer,
        "parentId": comp_id, "x": None, "y": None, "key": key,
        "value": value, "keyVisible": False, "valueVisible": True,
        "fontFamily": None, "fontSize": None, "strokeWidth": 0,
        "bold": 0, "italic": 0, "origin": "LEFT_BOTTOM", "angle": 0,
        "reverse": False, "expansion": 0, "mirror": False,
        "groupId": 0})


def _component(ticket, cid, x, y, angle, layer=1):
    return _line("COMPONENT", ticket, cid, {
        "partitionId": "", "groupId": 0, "layerId": layer,
        "x": x, "y": y, "angle": angle, "attrs": {},
        "locked": False, "zIndex": -1, "footprintPrimitives": True})


def _pad_net(ticket, cid, num, pad_id, net):
    keyed = json.dumps(["PAD_NET", cid, num, pad_id],
                       separators=(",", ":"))
    return _line("PAD_NET", ticket, keyed, {
        "partitionId": "", "padNet": net, "padLen": None,
        "propagationDelay": None, "attrsMap": {}})


def _net(ticket, name):
    keyed = json.dumps(["NET", name], separators=(",", ":"))
    return _line("NET", ticket, keyed, {
        "netType": None, "specialColor": None, "retLine": True,
        "differentialName": None, "isPositiveNet": False,
        "equalLengthGroupName": None})


def _layer(ticket, layer_id, layer_type, name):
    keyed = json.dumps(["LAYER", layer_id], separators=(",", ":"))
    return _line("LAYER", ticket, keyed, {
        "layerId": layer_id, "layerType": layer_type, "layerName": name,
        "use": True, "show": True, "locked": False,
        "activeColor": "#FF0000", "activateTransparency": 0,
        "inactiveColor": "#888888", "inactiveTransparency": 0.5})


def _pcb_meta(ticket, title):
    return _line("META", ticket, "META", {
        "board": "", "parent": "", "title": title, "source": "",
        "zIndex": None})


def _pcb_canvas(ticket):
    return _line("CANVAS", ticket, "CANVAS", {
        "originX": 0, "originY": 0, "unit": "mm",
        "gridXSize": 10, "gridYSize": 10, "snapXSize": 1, "snapYSize": 1,
        "altSnapXSize": 0.1, "altSnapYSize": 0.1, "gridType": "NONE",
        "multiGridType": "NONE", "multiGridRatio": 10,
        "highlightValue": 0.5, "layerBrightness": "NORMAL"})


def _board_poly(ticket):
    # 400 mil x 200 mil 矩形板框
    path = [0, 0, "L", 400, 0, 400, 200, 0, 200, 0, 0]
    return _line("POLY", ticket, "poly0000000000001", {
        "partitionId": "", "groupId": 0, "netName": "",
        "layerId": 11, "width": 10, "path": path,
        "locked": False, "zIndex": -1, "polyType": "BOARD_OUTLINE"})


def build_pcb():
    lines = []
    t = 1
    l, t = _footprint_smt(t); lines += l
    l, t = _footprint_tht(t); lines += l

    lines.append(_doc_head(t, "PCB", PCB_UUID)); t += 1
    lines.append(_pcb_meta(t, "main")); t += 1
    lines.append(_pcb_canvas(t)); t += 1
    lines.append(_layer(t, 1, "TOP", "顶层")); t += 1
    lines.append(_layer(t, 2, "BOTTOM", "底层")); t += 1

    comps = [
        ("comp000000000001", 100, 100, 0, FP_SMT, "R1", "10k"),
        ("comp000000000002", 200, 100, 90, FP_SMT, "R2", "10k"),
        ("comp000000000003", 300, 100, 0, FP_THT, "J1", "HDR2"),
    ]
    pad_nets = {
        "comp000000000001": [("1", "pad0000000000001a", "VCC"),
                             ("2", "pad0000000000001b", "SIG")],
        "comp000000000002": [("1", "pad0000000000001a", "SIG"),
                             ("2", "pad0000000000001b", "GND")],
        "comp000000000003": [("1", "pad0000000000002a", "VCC"),
                             ("2", "pad0000000000002b", "GND")],
    }
    for cid, x, y, ang, fp, designator, comment in comps:
        lines.append(_component(t, cid, x, y, ang)); t += 1
        for local, key, val in [
                ("e1", "Designator", designator),
                ("e2", "Footprint", fp),
                ("e3", "Device", "dev00000000000001"),
                ("e4", "Comment", comment)]:
            lines.append(_attr(t, cid, local, key, val)); t += 1
        for num, pad_id, net in pad_nets[cid]:
            lines.append(_pad_net(t, cid, num, pad_id, net)); t += 1

    for name in ("VCC", "SIG", "GND"):
        lines.append(_net(t, name)); t += 1
    lines.append(_board_poly(t))
    return lines


# ============================================================== 原理图
def _symbol_meta(ticket, title, doc_type=2):
    return _line("META", ticket, "META", {
        "title": title, "description": "", "tags": [], "source": "",
        "docType": doc_type})


def _sch_canvas(ticket):
    return _line("CANVAS", ticket, "CANVAS", {
        "originX": 0, "originY": 0})


def _part(ticket, part_id, title):
    return _line("PART", ticket, part_id, {"title": title})


def _symbol(ticket, sym_uuid, part_id, title):
    return [
        _doc_head(ticket, "SYMBOL", sym_uuid),
        _symbol_meta(ticket + 1, title),
        _sch_canvas(ticket + 2),
        _part(ticket + 3, part_id, title),
    ], ticket + 4


def _sheet_meta(ticket, schematic, title):
    return _line("META", ticket, "META", {
        "schematic": schematic, "title": title, "source": "",
        "zIndex": 1})


def _sch_component(ticket, cid, x, y, part_id, sym_uuid):
    return _line("COMPONENT", ticket, cid, {
        "zIndex": 1, "partId": part_id, "x": x, "y": y,
        "rotation": 0, "isMirror": False,
        "attrs": {"SymbolName": json.dumps(
            {"uuid": sym_uuid, "name": "", "source": ""},
            separators=(",", ":"))}})


def _sch_attr(ticket, comp_id, local, key, value):
    """原理图 ATTR（17 必填字段）。"""
    return _line("ATTR", ticket, comp_id + local, {
        "zIndex": 1, "parentId": comp_id, "key": key, "value": value,
        "keyVisible": False, "valueVisible": True, "x": None,
        "y": None, "rotation": 0, "color": None, "fillColor": None,
        "fontFamily": None, "fontSize": None, "underline": False,
        "italic": False, "fontWeight": None, "align": "LEFT_BOTTOM"})


def build_sch():
    lines = []
    t = 1
    l, t = _symbol(t, SYM_RES, PART_RES, "R0603"); lines += l
    l, t = _symbol(t, SYM_HDR, PART_HDR, "HDR2"); lines += l

    lines.append(_doc_head(t, "SCH_PAGE", SCHPAGE_UUID)); t += 1
    lines.append(_sheet_meta(t, "main", "main")); t += 1
    lines.append(_sch_canvas(t)); t += 1

    page_comps = [
        ("schcomp000000001", 100, 100, PART_RES, SYM_RES, "R1"),
        ("schcomp000000002", 200, 100, PART_RES, SYM_RES, "R2"),
        ("schcomp000000003", 300, 100, PART_HDR, SYM_HDR, "J1"),
    ]
    for cid, x, y, part_id, sym_uuid, designator in page_comps:
        lines.append(_sch_component(t, cid, x, y, part_id, sym_uuid)); t += 1
        lines.append(_sch_attr(t, cid, "e1", "Designator", designator)); t += 1
    return lines


# ============================================================== 工程索引
def build_index():
    lines = [_doc_head(1, "BOARD", "demo00000000000001",
                       extra={"editVersion": "4.1.54.b0965573"})]
    lines.append(_line("META", 2, "META", {
        "board": "", "parent": "", "title": "demo_sensor",
        "source": "", "zIndex": 0}))
    return lines


# ============================================================== 一致性夹具
def build_consistency_pcb():
    """演示最终一致性与删除。

    - cid_keep 出现两次（ticket 10 x=100；ticket 20 x=500），最终取 x=500；
    - cid_gone 先建（ticket 15）后删（ticket 25 空载荷），最终不出现。
    """
    fp = "cfp0000000000001"
    lines = [_doc_head(1, "FOOTPRINT", fp),
             _footprint_meta(2, "R0603"),
             _pcb_canvas(3),
             _pad(4, "cpad000000000001a", "1", 1, -30, 0),
             _pad(5, "cpad000000000001b", "2", 1, 30, 0)]

    t = 6
    lines.append(_doc_head(t, "PCB", "cpcb000000000001")); t += 1
    lines.append(_pcb_meta(t, "main")); t += 1
    lines.append(_pcb_canvas(t)); t += 1

    # cid_keep 初版（COMPONENT + Footprint + Designator）
    lines.append(_component(t, "cid_keep", 100, 100, 0)); t += 1
    lines.append(_attr(t, "cid_keep", "e2", "Footprint", fp)); t += 1
    lines.append(_attr(t, "cid_keep", "e1", "Designator", "R1")); t += 1
    # cid_gone 建立
    lines.append(_component(t, "cid_gone", 200, 100, 0)); t += 1
    lines.append(_attr(t, "cid_gone", "e2", "Footprint", fp)); t += 1
    lines.append(_attr(t, "cid_gone", "e1", "Designator", "R2")); t += 1
    # cid_keep 更新（更大 ticket，坐标改为 500）
    lines.append(_component(t, "cid_keep", 500, 100, 0)); t += 1
    # cid_gone 删除（空载荷），连同其 Footprint/Designator 属性一并删除
    lines.append(_line("COMPONENT", t, "cid_gone", None, term=True)); t += 1
    lines.append(_line("ATTR", t, "cid_gonee2", None, term=True)); t += 1
    lines.append(_line("ATTR", t, "cid_gonee1", None, term=True)); t += 1
    return lines


def build_consistency_index():
    return [_doc_head(1, "BOARD", "cboard000000000001"),
            _line("META", 2, "META", {
                "board": "", "parent": "", "title": "consistency",
                "source": "", "zIndex": 0})]


def main():
    _write(os.path.join(FIX, "demo_sensor.eprj3"), build_index())
    _write(os.path.join(FIX, "pcb", "main.epcb2"), build_pcb())
    _write(os.path.join(FIX, "sch", "main.esch2"), build_sch())

    _write(os.path.join(CONS, "consistency.eprj3"),
           build_consistency_index())
    _write(os.path.join(CONS, "pcb", "main.epcb2"),
           build_consistency_pcb())
    print("夹具已生成:", FIX)
    print("一致性夹具已生成:", CONS)


if __name__ == "__main__":
    main()
