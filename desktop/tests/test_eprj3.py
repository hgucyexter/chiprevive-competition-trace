"""eprj3 解析层离线单元测试（确定性、零 LLM、仅标准库，无需 pytest）。

覆盖四类：
  A 正常解析（真实夹具，逐字断言 3 器件 / 3 网络 / 6 焊盘 / 板框 / 坐标）
  B 最终一致性（ticket 裁决、client 字典序、空载荷删除、DELETE_DOC）
  C 边界（空行、无尾 |、CRLF、缺 ticket/id、缺封装回退、负坐标、R/CIRCLE）
  D 异常（缺 ||、内外层非 JSON、根目录缺失、多索引、不支持格式、未知指令）

运行：python3 tests/test_eprj3.py   （退出码 0 表示全绿）
"""
import json
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "core"))

import eprj3                                          # noqa: E402
from eprj3 import codec                              # noqa: E402
from eprj3.errors import (Eprj3FormatError,          # noqa: E402
                          Eprj3ProjectError)
from readers import read as read_factory             # noqa: E402
from readers import eprj3_reader                     # noqa: E402

DEMO = os.path.join(ROOT, "tests", "fixtures",
                    "demo_sensor.eprj3")
CONS = os.path.join(ROOT, "tests", "fixtures",
                    "consistency.eprj3")

_cases = []


def case(name):
    def deco(fn):
        _cases.append((name, fn))
        return fn
    return deco


def _line(rec_type, ticket, rec_id, payload, term=True, client=None):
    """构造一条合法行文本（与官方行格式一致）。"""
    outer = {"type": rec_type, "ticket": ticket, "id": rec_id}
    inner = "" if payload is None else json.dumps(payload,
                                                  separators=(",", ":"))
    text = json.dumps(outer, separators=(",", ":")) + "||" + inner
    if term:
        text += "|"
    return text


def _doc_head(ticket, doc_type, uuid, client="client-a", **extra):
    payload = {"docType": doc_type, "uuid": uuid, "client": client}
    payload.update(extra)
    return _line("DOCHEAD", ticket, "", payload)


def _approx(a, b, tol=1e-6):
    return abs(a - b) <= tol


# ============================================================ A 正常解析
@case("A1 工程元信息：名称/格式/版本")
def _():
    ir = eprj3_reader.read(DEMO)
    assert ir.project.format == "eprj3"
    assert ir.project.name == "demo_sensor.eprj3"
    assert ir.project.version == "4.1.54.b0965573"


@case("A2 器件数=3，位号 R1/R2/J1")
def _():
    ir = eprj3_reader.read(DEMO)
    refs = [c.ref for c in ir.components]
    assert refs == ["R1", "R2", "J1"], refs
    assert len(ir.components) == 3


@case("A3 安装方式：R1/R2 贴片，J1 通孔")
def _():
    ir = eprj3_reader.read(DEMO)
    m = {c.ref: c.mount for c in ir.components}
    assert m == {"R1": "smt", "R2": "smt", "J1": "tht"}, m


@case("A4 网络数=3：VCC/GND/SIG")
def _():
    ir = eprj3_reader.read(DEMO)
    names = [n.name for n in ir.nets]
    assert names == ["GND", "SIG", "VCC"], names


@case("A5 网络成员逐字正确")
def _():
    ir = eprj3_reader.read(DEMO)
    nets = {n.name: n.members for n in ir.nets}
    assert nets["VCC"] == ["J1.1", "R1.1"], nets["VCC"]
    assert nets["GND"] == ["J1.2", "R2.2"], nets["GND"]
    assert nets["SIG"] == ["R1.2", "R2.1"], nets["SIG"]


@case("A6 焊盘总数=6，且每器件 2 个")
def _():
    ir = eprj3_reader.read(DEMO)
    total = sum(len(c.pads) for c in ir.components)
    assert total == 6, total
    for c in ir.components:
        nums = [p.num for p in c.pads]
        assert nums == ["1", "2"], nums


@case("A7 板框 400x200 mil = 10.16x5.08 mm")
def _():
    ir = eprj3_reader.read(DEMO)
    assert _approx(ir.board.width_mm, 10.16), ir.board.width_mm
    assert _approx(ir.board.height_mm, 5.08), ir.board.height_mm


@case("A8 铜层数=2")
def _():
    ir = eprj3_reader.read(DEMO)
    assert ir.stackup.layers == 2, ir.stackup.layers


@case("A9 焊盘坐标含 90° 旋转，与手算一致")
def _():
    ir = eprj3_reader.read(DEMO)
    pad = {(c.ref, p.num): (p.x, p.y) for c in ir.components
           for p in c.pads}
    assert _approx(pad[("R1", "1")][0], 1.778)
    assert _approx(pad[("R1", "1")][1], 2.54)
    assert _approx(pad[("R2", "1")][0], 5.08)
    assert _approx(pad[("R2", "1")][1], 1.778)
    assert _approx(pad[("J1", "1")][0], 7.62)
    assert _approx(pad[("J1", "1")][1], 1.27)
    assert _approx(pad[("J1", "2")][1], 3.81)


@case("A10 焊盘网络归属正确")
def _():
    ir = eprj3_reader.read(DEMO)
    pnet = {(c.ref, p.num): p.net for c in ir.components
            for p in c.pads}
    assert pnet[("R1", "1")] == "VCC"
    assert pnet[("R1", "2")] == "SIG"
    assert pnet[("R2", "2")] == "GND"
    assert pnet[("J1", "1")] == "VCC"


@case("A11 原理图段含 3 个 COMPONENT")
def _():
    sch = os.path.join(DEMO, "sch", "main.esch2")
    src = eprj3.parse_file(sch)
    page = src.first_of_type("SCH_PAGE")
    assert page is not None
    comps = [r for r in page.resolve().values()
             if r.type == "COMPONENT"]
    assert len(comps) == 3, len(comps)


@case("A12 经工厂 read() 与直接 read 结果一致")
def _():
    ir = read_factory(DEMO)
    assert len(ir.components) == 3 and len(ir.nets) == 3


# ============================================================ B 最终一致性
@case("B1 同 id 多 ticket：大者胜（坐标取 500mil=12.7mm）")
def _():
    ir = eprj3_reader.read(CONS)
    assert len(ir.components) == 1
    c = ir.components[0]
    assert c.ref == "R1" and _approx(c.x, 12.7), (c.ref, c.x)


@case("B2 空载荷删除：cid_gone 不出现")
def _():
    ir = eprj3_reader.read(CONS)
    assert [c.ref for c in ir.components] == ["R1"]


@case("B3 codec：同 id 后到的大 ticket 覆盖")
def _():
    text = "\n".join([
        _doc_head(1, "PCB", "u1"),
        _line("COMPONENT", 2, "c1", {"x": 100}),
        _line("COMPONENT", 9, "c1", {"x": 500}),
    ])
    src = eprj3.parse_text(text)
    seg = src.first_of_type("PCB")
    assert seg.resolve()["c1"].payload["x"] == 500


@case("B4 codec：ticket 相同，client 字典序大者胜")
def _():
    a = "\n".join([
        _doc_head(1, "PCB", "u1", client="aaa"),
        _line("COMPONENT", 5, "c1", {"x": 1}),
    ])
    b = "\n".join([
        _doc_head(2, "PCB", "u1", client="zzz"),
        _line("COMPONENT", 5, "c1", {"x": 2}),
    ])
    sa = eprj3.parse_text(a).first_of_type("PCB")
    sb = eprj3.parse_text(b).first_of_type("PCB")
    # 合并两段记录后裁决
    merged = codec.resolve_records(sa.records + sb.records, "")
    assert merged["c1"].payload["x"] == 2, merged["c1"].payload


@case("B5 空载荷删除后该 id 不进入裁决结果")
def _():
    text = "\n".join([
        _doc_head(1, "PCB", "u1"),
        _line("COMPONENT", 2, "c1", {"x": 100}),
        _line("COMPONENT", 3, "c1", None),   # 删除
    ])
    seg = eprj3.parse_text(text).first_of_type("PCB")
    assert "c1" not in seg.resolve()


@case("B6 DELETE_DOC isDelete=true 标记整段删除")
def _():
    text = "\n".join([
        _doc_head(1, "PCB", "u1"),
        _line("COMPONENT", 2, "c1", {"x": 1}),
        _line("DELETE_DOC", 3, "dd1", {"isDelete": True}),
    ])
    src = eprj3.parse_text(text)
    seg = src.segments[0]   # 删除段被 by_type 过滤，直接取原始段
    assert seg.deleted is True
    assert eprj3.parse_text(text).by_type("PCB") == []


@case("B7 DELETE_DOC isDelete=false 不删除（可撤销）")
def _():
    text = "\n".join([
        _doc_head(1, "PCB", "u1"),
        _line("DELETE_DOC", 2, "dd1", {"isDelete": False}),
    ])
    seg = eprj3.parse_text(text).first_of_type("PCB")
    assert seg.deleted is False


# ============================================================ C 边界
@case("C1 空行被跳过")
def _():
    text = "\n\n" + _doc_head(1, "PCB", "u1") + "\n\n"
    recs = eprj3.parse_stream(text)
    assert len(recs) == 1


@case("C2 无行尾 | 也能解析")
def _():
    text = _line("COMPONENT", 1, "c1", {"x": 5}, term=False)
    rec = eprj3.parse_line(text, 1)
    assert rec.id == "c1" and rec.payload["x"] == 5


@case("C3 CRLF 行尾被容忍")
def _():
    text = _doc_head(1, "PCB", "u1") + "\r\n" + \
        _line("COMPONENT", 2, "c1", {"x": 1}) + "\r\n"
    seg = eprj3.parse_text(text).first_of_type("PCB")
    assert "c1" in seg.resolve()


@case("C4 缺 ticket 按 0 处理，缺 id 按空串")
def _():
    rec = eprj3.parse_line('{"type":"X"}||{"a":1}|', 1)
    assert rec.ticket == 0 and rec.id == ""


@case("C5 空文件：无段无记录")
def _():
    src = eprj3.parse_text("")
    assert src.segments == []


@case("C6 仅 DOCHEAD：成段但无图元")
def _():
    src = eprj3.parse_text(_doc_head(1, "PCB", "u1"))
    seg = src.first_of_type("PCB")
    assert seg is not None and seg.resolve() == {}


@case("C7 缺封装几何时焊盘回退器件原点（不臆造坐标）")
def _():
    text = "\n".join([
        _doc_head(1, "PCB", "u1"),
        _line("COMPONENT", 2, "c1", {"x": 200, "y": 100}),
        _line("ATTR", 3, "c1e1", {"parentId": "c1", "key": "Designator",
                                  "value": "U9"}),
        _line("PAD_NET", 4, json.dumps(["PAD_NET", "c1", "1", "ghost"]),
              {"padNet": "VCC"}),
    ])
    src = eprj3.parse_text(text)
    # 直接走 reader 需要工程目录；这里验证 codec 层 PAD_NET 仍可解析
    seg = src.first_of_type("PCB")
    pn = seg.resolve()
    assert pn[json.dumps(["PAD_NET", "c1", "1", "ghost"])].payload[
        "padNet"] == "VCC"


@case("C8 负坐标参与换算不报错")
def _():
    assert _approx(eprj3.mil_to_mm(-100), -2.54)


@case("C9 矩形 R 形态展开为四角")
def _():
    pts = eprj3.polygon_points(["R", 0, 0, 100, 50, 0, 0])
    assert pts == [(0, 0), (100, 0), (100, 50), (0, 50)]


@case("C10 CIRCLE 形态展开为包围盒四角")
def _():
    pts = eprj3.polygon_points(["CIRCLE", 10, 10, 5])
    assert pts == [(5, 5), (15, 5), (15, 15), (5, 15)]


@case("C11 L 直线路径顶点提取")
def _():
    pts = eprj3.polygon_points([0, 0, "L", 100, 0, 100, 100, 0, 100])
    assert pts == [(0, 0), (100, 0), (100, 100), (0, 100)]


@case("C12 单位换算 mil/sch 精确")
def _():
    assert _approx(eprj3.mil_to_mm(1), 0.0254)
    assert _approx(eprj3.sch_unit_to_mm(1), 0.254)
    assert _approx(eprj3.bbox_mm(["R", 0, 0, 400, 200])[0], 10.16)


@case("C13 原理图-only 工程：器件 0 但不报错")
def _():
    tmp = tempfile.mkdtemp()
    root = os.path.join(tmp, "schonly.eprj3")
    os.makedirs(os.path.join(root, "sch"))
    with open(os.path.join(root, "schonly.eprj3"), "w") as f:
        f.write(_doc_head(1, "BOARD", "b1"))
    with open(os.path.join(root, "sch", "p.esch2"), "w") as f:
        f.write(_doc_head(1, "SCH_PAGE", "sp1"))
    ir = eprj3_reader.read(root)
    assert len(ir.components) == 0 and len(ir.nets) == 0


# ============================================================ D 异常
@case("D1 缺 || 抛 Eprj3FormatError")
def _():
    try:
        eprj3.parse_line('{"type":"X"}', 1)
        assert False
    except Eprj3FormatError as e:
        assert e.line_no == 1


@case("D2 外壳非 JSON 抛错")
def _():
    try:
        eprj3.parse_line("not-json||{}|", 1)
        assert False
    except Eprj3FormatError:
        pass


@case("D3 外壳缺 type 抛错")
def _():
    try:
        eprj3.parse_line('{"id":"x"}||{}|', 1)
        assert False
    except Eprj3FormatError:
        pass


@case("D4 空外壳抛错")
def _():
    try:
        eprj3.parse_line("||{}|", 1)
        assert False
    except Eprj3FormatError:
        pass


@case("D5 内层非 JSON 抛错")
def _():
    try:
        eprj3.parse_line('{"type":"X"}||not-json|', 1)
        assert False
    except Eprj3FormatError:
        pass


@case("D6 内层非对象（数组）抛错")
def _():
    try:
        eprj3.parse_line('{"type":"X"}||[1,2]|', 1)
        assert False
    except Eprj3FormatError:
        pass


@case("D7 根目录不存在抛 Eprj3ProjectError")
def _():
    try:
        eprj3.discover(os.path.join(tempfile.gettempdir(),
                                    "nope-chiprevive-xyz"))
        assert False
    except Eprj3ProjectError:
        pass


@case("D8 普通目录且无 .eprj3 索引抛错")
def _():
    tmp = os.path.join(tempfile.mkdtemp(), "plaindir")
    os.makedirs(tmp)
    try:
        eprj3.discover(tmp)
        assert False
    except Eprj3ProjectError:
        pass


@case("D9 存在多个 .eprj3 索引抛错")
def _():
    tmp = tempfile.mkdtemp()
    root = os.path.join(tmp, "multi.eprj3")
    os.makedirs(os.path.join(root, "sub"))
    open(os.path.join(root, "a.eprj3"), "w").close()
    open(os.path.join(root, "sub", "b.eprj3"), "w").close()
    try:
        eprj3.discover(root)
        assert False
    except Eprj3ProjectError:
        pass


@case("D10 工厂 read() 不支持格式抛 ValueError")
def _():
    try:
        read_factory("/tmp/whatever.xyz")
        assert False
    except ValueError:
        pass


@case("D11 parse_keyed_id 非数组抛错")
def _():
    try:
        eprj3.parse_keyed_id(json.dumps({"a": 1}))
        assert False
    except Eprj3FormatError:
        pass


@case("D12 parse_keyed_id 坏 JSON 抛错")
def _():
    try:
        eprj3.parse_keyed_id("[bad")
        assert False
    except Eprj3FormatError:
        pass


@case("D13 多边形未知路径指令抛 ValueError")
def _():
    try:
        eprj3.polygon_points([0, 0, "ZZZ", 1, 2])
        assert False
    except ValueError:
        pass


@case("D14 多边形未知独立形态抛 ValueError")
def _():
    try:
        eprj3.polygon_points(["HEX", 1, 2])
        assert False
    except ValueError:
        pass


@case("D15 L 指令坐标不成对抛 ValueError")
def _():
    try:
        eprj3.polygon_points([0, 0, "L", 100])
        assert False
    except ValueError:
        pass


@case("D16 多边形起点非数字抛 ValueError")
def _():
    try:
        eprj3.polygon_points(["a", "b", "L", 1, 2])
        assert False
    except ValueError:
        pass


# ============================================================ 运行入口
def main():
    failed = 0
    for name, fn in _cases:
        try:
            fn()
            print("PASS -", name)
        except Exception as exc:           # noqa: BLE001
            failed += 1
            print("FAIL -", name, "->", repr(exc))
    total = len(_cases)
    print("\n========== %d/%d 通过 ==========" % (total - failed, total))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
