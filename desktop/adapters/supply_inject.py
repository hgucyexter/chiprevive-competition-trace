"""用已连接的立创商城 MCP 真实查料结果，注入 ChipRevive 的 S 维（方案 A）。

不改任何 ChipRevive 业务代码：直接调用 orchestrator.run_pipeline(path, supply=map)。
证据来自 2026-12-28 真实 MCP 调用（match_components / search_components /
find_alternatives）；只按严格口径归类，证据不足一律 unknown，不冒充 EOL。
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SRC = os.path.join(ROOT, "chiprevive_cloud", "src")
sys.path.insert(0, SRC)

from orchestrator import run_pipeline
from readers import read
from scoring import evaluate

# value -> (status, productCode, evidence)
# instock = 精确型号匹配且有现货；alt = 同值/同系列或封装变体有现货、需工程确认；
# unknown = 无可靠匹配 / 无现货且无替代，保守不计分，不臆断 EOL
EVIDENCE = {
    "1N4004": ("instock", "C3058", "精确型号 1N4004，充足"),
    "24Cxx": ("alt", "C56232986", "24C02 系列代表型号有货，容量/封装待确认"),
    "74HC125": ("alt", "C52140399", "74HC125D 充足，封装后缀待确认"),
    "7805": ("alt", "C111887", "L7805CV TO-220 充足，具体型号待确认"),
    "LT1373": ("alt", "C663573", "LT1373HVCS8#PBF 有货，后缀/封装待确认"),
    "BAT43": ("alt", "C463439", "BAT43XV2 充足，封装变体待确认"),
    "BC237": ("unknown", "C3034831", "精确型号匹配但无货，find_alternatives 为空"),
    "BC307": ("unknown", "", "无精确型号匹配"),
    "100nF": ("alt", "C5137636", "100nF ±10% 50V 0603 充足，耐压/封装待确认"),
    "100µF": ("alt", "C46550467", "100uF ±20% 35V 充足，耐压/封装待确认"),
    "10nF": ("alt", "C55219029", "10nF ±5% 630V 有货，耐压/封装待确认"),
    "220nF": ("alt", "C55219021", "220nF ±5% 400V 充足，耐压/封装待确认"),
    "220uF": ("alt", "C46550464", "220uF ±20% 25V 充足，耐压/封装待确认"),
    "22uF/25V": ("alt", "C47023110", "22uF ±20% 25V 充足，值匹配"),
    "22uH": ("alt", "C53462921", "22uH ±20% 1.2A 充足，封装/电流待确认"),
    "2.2K": ("alt", "C4190", "2.2kΩ ±1% 0603 充足，封装/精度待确认"),
    "22K": ("alt", "C2907015", "22kΩ ±1% 0603 充足，封装/精度待确认"),
    "5,1K": ("alt", "C23186", "归一化 5.1K → 5.1kΩ ±1% 0603 充足"),
    "6.2K": ("alt", "C2907054", "6.2kΩ ±1% 0603 充足，封装/精度待确认"),
    "62K": ("alt", "C2907059", "62kΩ ±1% 0603 充足，封装/精度待确认"),
    "10K": ("alt", "C2906982", "10kΩ ±1% 0603 充足，封装/精度待确认"),
    "1K": ("alt", "C21190", "1kΩ ±1% 0603 充足，封装/精度待确认"),
    "10k": ("alt", "C2906982", "10kΩ ±1% 0603 充足，封装/精度待确认"),
    "RED-LED": ("alt", "C51933292", "0603 红灯充足，封装/亮度待确认"),
    "GREEN-LED": ("alt", "C51933293", "0603 翠绿灯充足，封装/亮度待确认"),
    "PIC_18_PINS": ("alt", "C9759", "PIC16F54-I/P DIP-18 有货，仅引脚数匹配，具体 MCU 待确认"),
    "0": ("unknown", "", "通用占位值 0，无可靠器件匹配"),
    "220": ("unknown", "", "通用数值 220，关键词命中防护网等非器件，证据不足"),
    "470": ("unknown", "", "通用数值 470，关键词命中光模块等非器件，证据不足"),
    "YELLOW-LED": ("unknown", "", "批量匹配未命中"),
    "CONN_1": ("unknown", "", "原理图符号名，非具体料号"),
    "CONN_2": ("unknown", "", "原理图符号名，非具体料号"),
    "DB9-FEMAL": ("unknown", "", "DB9 母头批量匹配未命中准确封装"),
    "JUMPER": ("unknown", "", "原理图符号名，非具体料号"),
    "SCHOTTKY": ("unknown", "", "通用二极管类别，非具体料号"),
    "SUPP28": ("unknown", "", "电源/支撑符号占位，非具体料号"),
    "SUPP40": ("unknown", "", "电源/支撑符号占位，非具体料号"),
    "PIC_8_PINS": ("unknown", "", "8 脚 MCU 占位，无精确型号匹配"),
    "HDR2": ("unknown", "", "HDR2 排针未命中精确型号/间距"),
}


def build_supply(ir):
    """返回 (supply_map, evidence_rows)：键为 comp.ref，与 score_supply 一致。"""
    mapping, rows = {}, []
    for comp in ir.components:
        key = comp.lcsc or comp.value or comp.ref
        status, code, note = EVIDENCE.get(
            key, ("unknown", "", "暂无立创商城真实查料证据"))
        mapping[comp.ref] = status
        rows.append({"ref": comp.ref, "value": comp.value,
                     "status": status, "product_code": code, "evidence": note})
    return mapping, rows


def main():
    os.makedirs(os.path.join(HERE, "reports"), exist_ok=True)
    summary = {}
    for name, rel in [("pic_programmer", "data/samples/pic_programmer.kicad_pcb"),
                      ("demo_sensor", "tests/fixtures/demo_sensor.eprj3")]:
        path = os.path.join(ROOT, "chiprevive_cloud", rel)
        ir = read(path)
        supply, rows = build_supply(ir)
        before = evaluate(ir).to_dict()
        report = run_pipeline(path, supply=supply)
        counts = {s: sum(1 for r in rows if r["status"] == s)
                  for s in ("instock", "alt", "unknown", "eol")}
        out = {
            "project": name,
            "source": "LCSC MCP connector (platform OAuth), 2026-12-28 real queries",
            "components": len(ir.components),
            "status_counts": counts,
            "S_without_supply": before["sub"]["S"],
            "S_with_real_supply": report["initial"]["sub"]["S"],
            "initial": report["initial"],
            "final": report["final"],
            "evidence": rows,
        }
        p = os.path.join(HERE, "reports", name + "_real_supply.json")
        with open(p, "w", encoding="utf-8") as f:
            json.dump(out, f, ensure_ascii=False, indent=2)
        summary[name] = {
            "components": len(ir.components),
            "status_counts": counts,
            "S": f'{before["sub"]["S"]["score"]} -> {report["initial"]["sub"]["S"]["score"]}',
            "RI": f'{report["initial"]["ri"]} -> {report["final"]["ri"]} ({report["final"]["grade"]})',
            "report": p,
        }
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
