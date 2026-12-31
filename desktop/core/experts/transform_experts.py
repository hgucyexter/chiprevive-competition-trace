"""转换类专家：子系统移植 / 工程重构 / 窄域生成 / Datasheet 建库。

- 子系统、重构基于 BoardIR 连通关系与供应链上下文，真实可算
- 窄域生成走模板 + solver，不臆造具体型号、不直接写 .eprj3
- 建库无 PDF 输入时明确占位，有输入走高置信+人工复核
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from .base import Expert, Finding, Proposal          # noqa: E402
from .helpers import (is_ic, is_capacitor, is_inductor, is_diode,
                      is_resistor, is_connector, is_mosfet,
                      is_ground_net,
                      nets_of_component, components_on_net)            # noqa: E402
from .registry import register                        # noqa: E402
import solver                                        # noqa: E402
from observability.config import DEFAULTS, resolve   # noqa: E402


# ============================================================
# #12 历史工程子系统跨板移植（P1/P2）
# ============================================================
@register
class SubsystemExpert(Expert):
    name = "subsystem"
    stage = "transform"
    desc = "历史工程资产挖掘与子系统跨板移植"

    def _module_around(self, ir, seed_ref):
        """以种子器件为中心，收集直接相连的周边器件，形成子系统。

        跳过 GND 等公共地网络，否则地会把整板器件都卷进每个模块。
        """
        members = {seed_ref}
        all_nets = nets_of_component(ir, seed_ref)
        local_nets = []
        for nname in all_nets:
            if is_ground_net(nname):
                continue
            local_nets.append(nname)
            for ref in components_on_net(ir, nname):
                # 周边只收无源/保护器件，避免把整板都卷进来
                if ref != seed_ref and (is_capacitor(ref) or is_inductor(ref)
                                       or is_resistor(ref) or is_diode(ref)):
                    members.add(ref)
        return sorted(members), local_nets

    def analyze(self, ir, context=None):
        r = self._result()

        # 电源模块：以电源/开关 IC 为种子
        power_seeds = [c.ref for c in ir.components if is_ic(c.ref)]
        modules = []
        used = set()
        for seed in power_seeds:
            members, nets = self._module_around(ir, seed)
            if len(members) >= 2 and not set(members).issubset(used):
                modules.append({"name": f"电源/功能模块@{seed}",
                                "core": seed, "members": members,
                                "nets": nets})
                used.update(members)

        # 接口模块：以连接器为种子
        for c in ir.components:
            if is_connector(c.ref):
                members, nets = self._module_around(ir, c.ref)
                modules.append({"name": f"接口模块@{c.ref}",
                                "core": c.ref, "members": members,
                                "nets": nets})

        r.metrics["subsystem_count"] = len(modules)
        r.metrics["subsystems"] = modules
        if not modules:
            r.status = "degraded"
            r.note = "未提炼出可复用子系统"
            return r

        r.findings.append(Finding(
            "info", "SUB-01",
            f"提炼出 {len(modules)} 个可复用子系统",
            "均来自本板真实连通关系，可入库复用"))
        r.proposals.append(Proposal(
            "子系统跨板移植并重算适配参数", "子系统库",
            "按新供电轨/控制接口/板框重算，整体迁移子电路",
            0.7, dry_run=True))
        return r


# ============================================================
# #11 供应链断供替代与工程自动重构（P2）
# ============================================================
@register
class ReconfigureExpert(Expert):
    name = "reconfigure"
    stage = "transform"
    desc = "断供替代与同源多变体工程自动重构"

    def analyze(self, ir, context=None):
        context = context or {}
        supply = context.get("supply", {})
        r = self._result()

        # D1：统一供应链键契约，禁止各自猜 key
        from scoring import supply_by_ref
        mapped = supply_by_ref(ir, supply)
        risky = [c for c in ir.components
                 if mapped.get(c.ref) in ("eol", "alt")]
        r.metrics["risky_components"] = [
            {"ref": c.ref, "value": c.value,
             "state": mapped.get(c.ref)} for c in risky]

        if not risky:
            r.note = "无断供/可替代风险器件（需注入供应链数据）"
            return r

        for c in risky:
            r.findings.append(Finding(
                "warning", "REC-01",
                f"{c.ref}({c.value}) 处于断供/需替代状态",
                "非 Pin-to-Pin 替代会影响外围与封装"))
            r.proposals.append(Proposal(
                "重算外围分压/滤波/驱动并改原理图引脚",
                c.ref, "非 Pin-to-Pin 替代需重新匹配外围参数",
                0.65, dry_run=True))
            r.proposals.append(Proposal(
                "局部重布 PCB 适配新封装", c.ref,
                "保持其余布局不变，最小化改动", 0.6, dry_run=True))

        # 国产化/低成本变体
        r.proposals.append(Proposal(
            "派生全国产化替代版本", "整板",
            "关键器件换国产料并重构工程，保留同源变体",
            0.7, dry_run=True))
        r.proposals.append(Proposal(
            "派生低成本/宽温变体", "整板",
            "按成本或车规宽温目标重算，复用同一工程骨架",
            0.65, dry_run=True))
        r.note = ("区别于官方料号查询：本专家输出工程级变更"
                  "（改原理图/局部重布/派生变体），均需人审")
        return r


# ============================================================
# #8 窄域量产级板卡端到端生成（P2，模板化，不承诺量产级）
# ============================================================
TEMPLATES = {
    "isolated_power": {
        "topology": "隔离 DC-DC：变压器/隔离电源 + 原边开关 + 副边整流滤波",
        "blocks": ["输入保护/保险", "EMI 滤波", "开关管+变压器",
                   "副边整流", "LC 输出滤波", "反馈/光耦"],
    },
    "pd_charger": {
        "topology": "Type-C PD：PD 协议控制器 + 反激/开关电源 + 接口",
        "blocks": ["PD 协议芯片", "功率开关", "变压器",
                   "整流滤波", "Type-C 接口", "CC 检测"],
    },
    "foc_drive": {
        "topology": "FOC 三相驱动：MCU + 三相半桥 + 电流采样 + 编码器",
        "blocks": ["主控 MCU", "三相栅极驱动", "6×MOS 半桥",
                   "电流采样(分流/霍尔)", "编码器接口", "母线电容"],
    },
    "sensor_frontend": {
        "topology": "精密传感器前端：传感器 + 仪表放大 + 滤波 + ADC",
        "blocks": ["传感器", "仪表放大器", "RC/有源滤波",
                   "基准源", "ADC/MCU", "隔离(可选)"],
    },
}


@register
class NarrowGenExpert(Expert):
    name = "narrowgen"
    stage = "design"
    desc = "窄域板卡模板化生成（非量产级承诺）"

    def analyze(self, ir, context=None):
        context = context or {}
        kind = context.get("narrow_type", "foc_drive")
        specs = context.get("specs", {})
        r = self._result(status="degraded",
                         note="模板化生成，真实 .eprj3 需本地 CLI 落地")

        tpl = TEMPLATES.get(kind)
        if not tpl:
            r.findings.append(Finding(
                "warning", "NG-01",
                f"未知窄域类型 {kind}",
                f"可选 {list(TEMPLATES)}"))
            return r

        r.metrics["narrow_type"] = kind
        r.metrics["topology"] = tpl["topology"]
        r.metrics["block_list"] = tpl["blocks"]
        r.metrics["specs"] = specs

        # 用 solver 给功率级线宽（默认经配置注入，C13/C14）
        cur = resolve(specs, 'current_a', DEFAULTS.default_current_a)
        copper = resolve(specs, 'copper_um', DEFAULTS.copper_um)
        need = solver.required_width(cur, copper, DEFAULTS.temp_rise_c)
        r.metrics["power_width_mm"] = round(need, 2)

        r.findings.append(Finding(
            "info", "NG-02",
            f"按【{kind}】模板生成 {len(tpl['blocks'])} 个功能块",
            "器件为通用类型，不臆造具体料号"))
        r.proposals.append(Proposal(
            "模板实例化并经人审后落地为 .eprj3", "新工程",
            f"功率走线约 {need:.2f}mm，满足热/电一阶边界",
            0.6, dry_run=True))
        return r


# ============================================================
# #10 复杂芯片 Datasheet 建库（P3，高置信+人工复核）
# ============================================================
@register
class DatasheetExpert(Expert):
    name = "datasheet"
    stage = "transform"
    desc = "Datasheet 建库与规则提取（非零容错）"

    def analyze(self, ir, context=None):
        context = context or {}
        extracted = context.get("datasheet_extract")
        r = self._result()

        contract = ["引脚复用表", "机械封装尺寸", "原理图符号",
                    "焊盘", "钢网分块", "硬约束(去耦距离/差分阻抗/散热)"]
        r.metrics["output_contract"] = contract

        if not extracted:
            r.status = "placeholder"
            r.note = "无 PDF/抽取输入，先交付建库契约；接入后高置信+人工复核"
            return r

        # 高置信项直接采用，低置信项转人工
        high = [k for k, v in extracted.items()
                if v.get("confidence", 0) >= 0.95]
        low = [k for k, v in extracted.items()
               if v.get("confidence", 0) < 0.95]
        r.metrics["high_confidence"] = high
        r.metrics["need_review"] = low
        r.findings.append(Finding(
            "warning", "DS-01",
            f"{len(low)} 项置信度不足，转人工复核",
            "PDF 抽取不承诺零容错"))
        r.proposals.append(Proposal(
            "高置信项生成符号/焊盘并交叉自检", "器件库",
            "硬约束回写 .eprj3 规则", 0.8, dry_run=True))
        return r
