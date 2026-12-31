"""审查类专家：安全裕量 / 电源 / 嵌入式 / SI-PI / DDR。

每个专家都基于 BoardIR 做真实可复现的规则计算；
需要 datasheet 或场求解的部分明确降级，不臆造数值。
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from .base import Expert, Finding, Proposal          # noqa: E402
from .helpers import (is_ic, is_capacitor, is_inductor, is_diode,           # noqa: E402
                      is_crystal, is_connector, is_mosfet, is_power_net,
                      is_ground_net, extract_voltage, board_area_mm2)
from .registry import register                        # noqa: E402
import solver                                        # noqa: E402
from observability.config import DEFAULTS, resolve   # noqa: E402


# ============================================================
# #9 跨手册电气安全裕量审查（P1）
# ============================================================
@register
class SafetyExpert(Expert):
    name = "safety"
    stage = "review"
    desc = "跨手册深度语义与电气安全裕量审查"

    def analyze(self, ir, context=None):
        context = context or {}
        r = self._result()

        # 1) 电源轨与电压域
        rails = {}
        for net in ir.nets:
            if is_power_net(net.name) and not is_ground_net(net.name):
                v = extract_voltage(net.name)
                if v:
                    rails.setdefault(v, []).append(net.name)
        r.metrics["voltage_domains"] = sorted(rails)
        if len(rails) >= 2:
            r.findings.append(Finding(
                "warning", "SAF-01",
                f"检测到 {len(rails)} 个电压域 {sorted(rails)}，需核查跨电压域直连",
                "由电源网络名解析"))
            r.proposals.append(Proposal(
                "核查跨域电平转换/串联限流", "多电压域",
                "防止高压电源直连低压 IO 造成致命伤", 0.7))

        # 2) 去耦电容配比
        n_ic = sum(1 for c in ir.components if is_ic(c.ref))
        n_cap = sum(1 for c in ir.components if is_capacitor(c.ref))
        r.metrics["ic_count"] = n_ic
        r.metrics["cap_count"] = n_cap
        if n_ic:
            ratio = n_cap / n_ic
            r.metrics["cap_per_ic"] = round(ratio, 2)
            if ratio < 1:
                r.findings.append(Finding(
                    "warning", "SAF-02",
                    f"去耦电容不足：{n_ic} 个 IC 仅 {n_cap} 个电容（{ratio:.1f}/IC）",
                    "建议每 IC 电源脚至少 1 个去耦电容"))
                r.proposals.append(Proposal(
                    "补电源去耦电容", "IC 电源脚", "抑制电源纹波/抗扰", 0.8))

        # 3) 器件密度与热降额
        area = board_area_mm2(ir)
        if area:
            density = len(ir.components) / area * 100
            r.metrics["component_density_per_cm2"] = round(density, 1)
            if density > 5:
                r.findings.append(Finding(
                    "warning", "SAF-03",
                    f"器件密度 {density:.1f}/cm² 偏高，需做热降额评估",
                    "结合功耗与散热条件"))
                r.proposals.append(Proposal(
                    "做热降额/留散热铜皮", "高热器件",
                    "避免高温触发失效", 0.6))

        # 4) MOS 安全工作区 SOA
        n_mos = sum(1 for c in ir.components
                    if is_mosfet(c.ref, c.footprint))
        if n_mos:
            r.findings.append(Finding(
                "warning", "SAF-04",
                f"{n_mos} 个 MOS 管需核对 SOA 安全工作区与热降额",
                "需结合 datasheet 的 Vds/Id 曲线"))
            r.proposals.append(Proposal(
                "按 SOA 校核并留裕量", "MOS 管",
                "防止开关/负载瞬态击穿", 0.6))

        # 5) 陶瓷电容 DC-Bias
        n_mlcc = sum(1 for c in ir.components
                     if is_capacitor(c.ref) and c.mount == "smt")
        if n_mlcc:
            r.findings.append(Finding(
                "info", "SAF-05",
                f"{n_mlcc} 个贴片陶瓷电容需按 DC-Bias 降额",
                "偏压下有效容量可能明显下降"))

        if not r.findings:
            r.note = "未发现静态安全裕量问题（深度项需 datasheet 接入）"
        return r


# ============================================================
# 电源设计 AI 助手（P1）
# ============================================================
_SWITCH_KEYS = ("BUCK", "BOOST", "DCDC", "DC-DC", "TPS", "MP", "XL",
                "RT", "SY", "MT", "LM2", "LM3", "AOZ", "MP1", "LMR")
_LDO_KEYS = ("LDO", "AMS1117", "7805", "78M", "7905", "LM1117",
             "ME62", "HT73", "RT9013", "XC62")


@register
class PowerExpert(Expert):
    name = "power"
    stage = "design"
    desc = "电源设计 AI 助手：拓扑识别与电源树"

    def analyze(self, ir, context=None):
        r = self._result()

        n_inductor = sum(1 for c in ir.components if is_inductor(c.ref))
        n_diode = sum(1 for c in ir.components if is_diode(c.ref))
        n_cap = sum(1 for c in ir.components if is_capacitor(c.ref))
        r.metrics.update(inductors=n_inductor, diodes=n_diode,
                         capacitors=n_cap)

        # 电源 IC 与拓扑
        topologies = []
        for c in ir.components:
            if not is_ic(c.ref):
                continue
            up = (c.value or "").upper()
            if any(k in up for k in _SWITCH_KEYS):
                topologies.append(("switch", c.ref, c.value))
            elif any(k in up for k in _LDO_KEYS):
                topologies.append(("ldo", c.ref, c.value))
        r.metrics["power_ics"] = [{"ref": ref, "type": t, "value": val}
                                  for t, ref, val in topologies]

        if any(t == "switch" for t, _, _ in topologies):
            r.findings.append(Finding(
                "info", "PWR-01", "识别到开关电源拓扑",
                "含开关控制器，需关注电感选型与纹波"))
            switch_ics = [ref for t, ref, _ in topologies if t == "switch"]
            if n_inductor < len(switch_ics):
                r.findings.append(Finding(
                    "warning", "PWR-02",
                    f"开关电源 IC {switch_ics} 缺少配套储能电感",
                    "每个 Buck/Boost 至少 1 个功率电感"))
        if any(t == "ldo" for t, _, _ in topologies):
            r.findings.append(Finding(
                "info", "PWR-03", "识别到线性稳压(LDO)",
                "需校核压差与功耗/发热"))

        # 电源树
        rails = sorted({extract_voltage(n.name) for n in ir.nets
                        if is_power_net(n.name) and
                        not is_ground_net(n.name) and extract_voltage(n.name)})
        r.metrics["power_tree_rails"] = rails
        if len(rails) >= 2:
            r.proposals.append(Proposal(
                "梳理电源树时序与功耗预算", "电源轨",
                "明确各级电压转换关系与上电时序", 0.7))
        if n_cap < 2:
            r.findings.append(Finding(
                "warning", "PWR-04", "输入/输出电容偏少",
                "建议每路电源至少输入+输出各一颗"))
        return r


# ============================================================
# 嵌入式开发 AI 助手（P1）
# ============================================================
_MCU_KEYS = ("STM32", "STM8", "ESP32", "ESP8266", "CH32", "CH57",
             "GD32", "ATMEGA", "AT32", "AVR", "PIC", "MSP430",
             "RP2040", "HC32", "MM32", "N32", "MCU")


@register
class EmbeddedExpert(Expert):
    name = "embedded"
    stage = "design"
    desc = "嵌入式开发 AI 助手：主控识别与最小系统检查"

    def analyze(self, ir, context=None):
        r = self._result()

        mcus = [c for c in ir.components if is_ic(c.ref) and
                any(k in (c.value or "").upper() for k in _MCU_KEYS)]
        r.metrics["mcu"] = [{"ref": c.ref, "value": c.value} for c in mcus]
        if not mcus:
            r.status = "degraded"
            r.note = "未识别到主控 MCU，跳过嵌入式最小系统检查"
            return r

        n_crystal = sum(1 for c in ir.components if is_crystal(c.ref))
        r.metrics["crystals"] = n_crystal
        if n_crystal == 0:
            r.findings.append(Finding(
                "warning", "EMB-01", "未发现外部晶振",
                "若使用内部 RC 可忽略，否则需外部时钟"))

        # 调试/下载接口
        debug = [c for c in ir.components if is_connector(c.ref) and
                 any(k in (c.value or c.ref).upper()
                     for k in ("SWD", "JTAG", "DEBUG", "下载", "调试"))]
        r.metrics["debug_ports"] = [c.ref for c in debug]
        if not debug:
            r.findings.append(Finding(
                "info", "EMB-02", "未发现独立调试/SWD 接口",
                "建议预留以便烧录与排障"))

        r.findings.append(Finding(
            "info", "EMB-03",
            f"主控 {mcus[0].ref} 最小系统需确认：去耦/复位/时钟/启动配置",
            "结合安全专家的去耦检查"))
        r.proposals.append(Proposal(
            "生成固件交付清单(BSP/驱动/烧录说明)", "主控",
            "配套硬件交付，降低上手门槛", 0.7))
        return r


# ============================================================
# SI/PI 仿真分析（P3，一阶，非场求解）
# ============================================================
_HIGH_SPEED = ("USB", "HDMI", "MIPI", "PCIE", "PCI-E", "CLK", "CLOCK",
               "DIFF", "ETH", "RMII", "MII", "LVDS", "CANH", "CANL")


@register
class SiPiExpert(Expert):
    name = "si_pi"
    stage = "review"
    desc = "SI/PI 一阶分析（非场求解）"

    def analyze(self, ir, context=None):
        context = context or {}
        r = self._result(status="degraded",
                         note="仅一阶估算，精确场求解需专业 SI/PI 工具")

        # PI：电源网络一阶载流/温升（D17：优先本板实测网络线宽）
        from experts.board_experts import resolve_power_width, resolve_power_current
        cu = resolve(context, 'copper_um', DEFAULTS.copper_um)
        cur, c_assumed, c_ev = resolve_power_current(ir, context)
        for net in ir.nets:
            if is_power_net(net.name) and not is_ground_net(net.name):
                width, w_assumed, w_ev = resolve_power_width(ir, net.name, context)
                assumed = w_assumed or c_assumed
                rise = solver.temperature_rise(cur, width, cu)
                evidence = f'{w_ev}；{c_ev}'
                r.metrics[f"{net.name}_温升℃"] = round(rise, 1)
                r.metrics[f"{net.name}_assumed"] = assumed
                if rise > 20:
                    r.findings.append(Finding(
                        "info" if assumed else "warning", "SIPI-01",
                        f"电源网络 {net.name} 一阶温升 {rise:.0f}℃ 偏高"
                        + ('（情景假设，非实测结论）' if assumed else ''),
                        evidence + f'；按 {cur}A / {width}mm 估算'))
                    need = solver.required_width(cur, cu,
                                                 DEFAULTS.temp_rise_c)
                    r.proposals.append(Proposal(
                        "加宽电源走线/铺铜", net.name,
                        f"满足温升{DEFAULTS.temp_rise_c:g}℃需约 "
                        f"{need:.2f}mm（依据 {evidence}）", 0.7))

        # SI：高速/差分网络识别
        hs = [n.name for n in ir.nets
              if any(k in n.name.upper() for k in _HIGH_SPEED)]
        r.metrics["high_speed_nets"] = hs
        for name in hs:
            r.findings.append(Finding(
                "info", "SIPI-02",
                f"高速/差分网络 {name} 需控阻抗与回流路径",
                "建议参考叠层阻抗专家的线宽"))
        return r


# ============================================================
# DDR 布线调优（P3，规则，无 DDR 时静默）
# ============================================================
_DDR_KEYS = ("DDR", "DQ", "DQS", "DM", "ADDR", "BA0", "BA1",
             "RAS", "CAS", "WE#", "ODT", "CS#", "MEM")


@register
class DdrExpert(Expert):
    name = "ddr"
    stage = "review"
    desc = "DDR 布线调优（等长/端接/阻抗规则）"

    def analyze(self, ir, context=None):
        r = self._result()
        ddr_nets = [n.name for n in ir.nets
                    if any(k in n.name.upper() for k in _DDR_KEYS)]
        r.metrics["ddr_nets"] = ddr_nets
        if not ddr_nets:
            r.note = "未检测到 DDR 相关网络"
            return r

        r.findings.append(Finding(
            "warning", "DDR-01",
            f"检测到 {len(ddr_nets)} 个 DDR 网络，需做等长分组",
            "地址/命令与数据(DQ/DQS)分别等长"))
        r.proposals.append(
            Proposal("按 DQ/DQS 分组做长度匹配", "DDR 总线",
                     "满足建立/保持时间裕量", 0.7))
        r.proposals.append(
            Proposal("控阻抗并加 ODT 端接", "DDR 总线",
                     "抑制反射，保证信号完整性", 0.7))
        return r
