"""板级专家：Layout / 叠层阻抗 / 板壳结构 / 一阶仿真。

几何相关计算复用 solver 与坐标包围盒；板壳部分体现机械专业规则。
所有结果为一阶/可加工建议，不替代精确场仿真与结构校核。
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from .base import Expert, Finding, Proposal          # noqa: E402
from .helpers import (is_power_net, is_ground_net, is_connector,
                      estimate_board_size, board_area_mm2)               # noqa: E402
from .registry import register                        # noqa: E402
from geometry import geometry_key                     # noqa: E402
import solver                                        # noqa: E402
from observability.config import DEFAULTS, resolve   # noqa: E402


def _width_for_impedance(target_z, height_mm, dielectric,
                         thickness_um=DEFAULTS.copper_um):
    """二分反算满足目标阻抗的微带线宽（mm）。"""
    lo, hi = 0.05, 5.0
    for _ in range(60):
        mid = (lo + hi) / 2
        z = solver.microstrip_impedance(mid, height_mm, dielectric,
                                        thickness_um)
        if z > target_z:        # 线越宽阻抗越低
            lo = mid
        else:
            hi = mid
    return round((lo + hi) / 2, 3)


# ============================================================
# Layout 工程师 AI 助手（P2）
# ============================================================
@register
class LayoutExpert(Expert):
    name = "layout"
    stage = "layout"
    desc = "Layout 工程师：布局密度与布线建议"

    def analyze(self, ir, context=None):
        context = context or {}
        r = self._result()

        placed = sum(1 for c in ir.components if c.x or c.y)
        total = len(ir.components)
        ratio = placed / total if total else 0
        r.metrics["placed_ratio"] = round(ratio, 2)
        if ratio < 0.99:
            r.findings.append(Finding(
                "warning", "LAY-01",
                f"仅 {placed}/{total} 器件有坐标，存在未布局器件",
                "需完成全部器件布局"))

        area = board_area_mm2(ir)
        if area:
            r.metrics["density_per_cm2"] = round(total / area * 100, 1)

        # 电源走线线宽建议（默认假设经配置注入，C13/C14）
        cur = resolve(context, 'current_a', DEFAULTS.default_current_a)
        copper = resolve(context, 'copper_um', DEFAULTS.copper_um)
        temp_rise = resolve(context, 'temp_rise_c', DEFAULTS.temp_rise_c)
        need = round(solver.required_width(cur, copper, temp_rise), 3)
        r.metrics["recommend_power_width_mm"] = round(need, 2)
        # D30 扩展（004-3）：IPC-2221/IPC-2152 互校 + 层叠/铜厚矩阵（一阶）
        r.metrics["ipc2152_capacity_range"] = solver.capacity_range(
            need, copper, temp_rise, outer=True)
        r.metrics["ipc2152_matrix"] = solver.ipc2152_capacity_matrix(
            need, layers=ir.stackup.layers or 2,
            rise_c=temp_rise, copper_um=copper)

        # 003-高1：对实测低于阈值的电源网络产出可执行结构化几何提案
        # 与 RepairEngine D4 同口径：solver 实算 + 独立 Critic + HITL 后写内存 IR
        executable = []
        for net in ir.nets:
            if not is_power_net(net.name):
                continue
            w = getattr(net, 'min_width_mm', 0.0) or 0.0
            if w <= 0 or w >= need:
                continue
            basis = (f'IPC-2221: {cur}A / {copper:g}um / '
                     f'ΔT{temp_rise:g}℃ → {need:g}mm')
            payload = {'net': net.name, 'from_mm': w,
                       'to_mm': need, 'basis': basis}
            executable.append(Proposal(
                f'电源网络 {net.name} 线宽 {w:g}→{need:g}mm',
                net.name, basis, 0.8,
                requires_human=True, dry_run=False,
                dimension='M',
                key=geometry_key('M', net.name, w, need),
                payload=payload))
        r.metrics["executable_geometry_proposals"] = len(executable)
        if executable:
            r.proposals.extend(executable)
            r.findings.append(Finding(
                "warning", "LAY-02",
                f"{len(executable)} 条实测电源网络线宽低于 {need:g}mm 阈值",
                "已产出结构化几何提案，须经独立 Critic 与 HITL 批准才写 IR"))
        else:
            r.proposals.append(Proposal(
                "电源网络按推荐线宽铺铜", "电源走线",
                f"{cur}A 满足温升{temp_rise:g}℃需约 {need:.2f}mm", 0.8))

        n_smt = sum(1 for c in ir.components if c.mount == "smt")
        r.metrics["smt_count"] = n_smt
        r.metrics["tht_count"] = total - n_smt
        return r


# ============================================================
# 叠层与阻抗规划助手（P2）
# ============================================================
@register
class StackupImpedanceExpert(Expert):
    name = "stackup_imp"
    stage = "layout"
    desc = "叠层与阻抗规划"

    def analyze(self, ir, context=None):
        context = context or {}
        r = self._result()

        layers = ir.stackup.layers or 2
        dielectric = resolve(context, 'dielectric', DEFAULTS.dielectric)
        height = resolve(context, 'dielectric_height_mm',
                         DEFAULTS.dielectric_height_mm)
        r.metrics["layers"] = layers
        r.metrics["dielectric"] = dielectric

        if layers <= 2:
            r.findings.append(Finding(
                "info", "STK-01", "双面板：信号与电源走表层，靠铺地回流",
                "高速信号回流路径较长"))
        else:
            r.findings.append(Finding(
                "info", "STK-02",
                f"{layers} 层板：建议设置完整参考地平面",
                "保证受控阻抗与回流"))

        # 单端 50Ω 与差分 100Ω 线宽
        w50 = _width_for_impedance(50, height, dielectric)
        w100 = _width_for_impedance(100, height, dielectric)
        r.metrics["width_for_50ohm_mm"] = w50
        r.metrics["width_for_100ohm_mm"] = w100
        r.proposals.append(Proposal(
            "单端高速线按 50Ω 控制线宽", "高速信号",
            f"介质{height}mm/FR4 下约 {w50}mm", 0.8))
        r.proposals.append(Proposal(
            "差分对按 100Ω 控制并等长", "差分信号",
            f"约 {w100}mm/线，注意线距", 0.8))

        # D30 扩展（004-3 / 005）：IPC-2152 完整 8 组矩阵 + 载流/阻抗联立校核
        # 仅写入 metrics，不改动既有 proposals/findings 语义与历史断言
        copper = resolve(context, 'copper_um', DEFAULTS.copper_um)
        gap = resolve(context, 'diff_gap_mm', height)
        cur = resolve(context, 'current_a', DEFAULTS.default_current_a)
        r.metrics['ipc2152_capacity_matrix'] = solver.ipc2152_capacity_matrix(
            w50, layers=layers, rise_c=DEFAULTS.temp_rise_c, copper_um=copper)
        r.metrics['ipc2152_full_matrix'] = solver.ipc2152_full_matrix(
            w50, rise_c=DEFAULTS.temp_rise_c)
        r.metrics['required_width_ipc2152_mm'] = solver.required_width_ipc2152(
            cur, layers=layers, rise_c=DEFAULTS.temp_rise_c, copper_um=copper)
        r.metrics['stackup_impedance'] = solver.stackup_impedance(
            w50, gap, layers, height, dielectric, copper, mode='auto')
        r.metrics['stackup_co_design'] = solver.solve_stackup_constraints(
            cur, layers, copper, DEFAULTS.temp_rise_c, height, dielectric,
            gap, target_z0=50.0, target_zdiff=100.0)
        from process_capability.rules import select_profile, snapshot_info
        prof = select_profile(layers, '2oz' if copper >= 70 else '1oz')
        info = snapshot_info()
        exact = info.get('source_exact') or {}
        page_key = (f'{"2oz" if copper >= 70 else "1oz"}_'
                    f'{"4L+" if layers >= 3 else "1-2L"}')
        page_val = exact.get(page_key)
        page_ok = (page_val is not None
                   and w50 >= page_val['min_trace_width_mm']
                   and gap >= page_val['min_trace_spacing_mm'])
        r.metrics['stackup_manufacturability'] = {
            'profile': prof.name,
            'version': prof.version,
            'snapshot_sha256': info.get('sha256', ''),
            'min_trace_width_mm': prof.min_trace_width_mm,
            'min_trace_spacing_mm': prof.min_trace_spacing_mm,
            'width_ok': w50 >= prof.min_trace_width_mm,
            'gap_ok': gap >= prof.min_trace_spacing_mm,
            'manufacturable': (w50 >= prof.min_trace_width_mm
                               and gap >= prof.min_trace_spacing_mm),
            'page_exact_key': page_key,
            'page_exact_limit': page_val,
            'page_exact_ok': page_ok if page_val is not None else None,
        }
        if page_val is not None and not page_ok:
            r.findings.append(Finding(
                'warning', 'D30-01',
                f'{page_key} 板厂原文极限 '
                f'{page_val["min_trace_width_mm"]:g}/'
                f'{page_val["min_trace_spacing_mm"]:g}mm，'
                f'当前 {w50:g}mm/{gap:g}mm 不满足可制造性',
                '来源：' + info.get('source', '')))
        return r


# ============================================================
# 板壳结构协同助手（P2，机械强项）
# ============================================================
@register
class EnclosureExpert(Expert):
    name = "enclosure"
    stage = "layout"
    desc = "板壳结构协同：外壳尺寸与安装孔"

    def analyze(self, ir, context=None):
        r = self._result()
        bw, bh = estimate_board_size(ir)
        if not bw:
            r.status = "degraded"
            r.note = "缺少板尺寸/坐标，无法给外壳参数"
            return r

        gap = resolve(context, 'enclosure_gap_mm',
                      DEFAULTS.enclosure_gap_mm)   # 板与壳单边间隙
        wall = resolve(context, 'enclosure_wall_mm',
                       DEFAULTS.enclosure_wall_mm)  # 建议壁厚
        inner_w, inner_h = round(bw + 2 * gap, 2), round(bh + 2 * gap, 2)
        outer_w = round(inner_w + 2 * wall, 2)
        outer_h = round(inner_h + 2 * wall, 2)

        r.metrics["board_size_mm"] = [bw, bh]
        r.metrics["enclosure_inner_mm"] = [inner_w, inner_h]
        r.metrics["enclosure_outer_mm"] = [outer_w, outer_h]
        r.metrics["wall_thickness_mm"] = wall

        # 安装孔数量随板尺寸（阈值经配置注入）
        long_side = max(bw, bh)
        threshold = resolve(context, 'enclosure_hole_threshold_mm',
                            DEFAULTS.enclosure_hole_threshold_mm)
        n_holes = 4 if long_side < threshold else 6
        inset = resolve(context, 'enclosure_inset_mm',
                        DEFAULTS.enclosure_inset_mm)
        r.metrics["mounting_holes"] = n_holes
        r.metrics["hole_inset_mm"] = inset
        r.findings.append(Finding(
            "info", "ENC-01",
            f"建议 {n_holes} 个安装孔，四角内缩 {inset}mm",
            "孔径按 M3 螺钉约 3.2mm"))

        n_conn = sum(1 for c in ir.components if is_connector(c.ref))
        if n_conn:
            r.proposals.append(Proposal(
                "外壳按连接器位置开接口窗", "外壳侧壁",
                f"共 {n_conn} 个连接器需开窗，留装配公差", 0.7))
        r.proposals.append(Proposal(
            "高热区外壳开散热孔/槽", "外壳",
            "自然对流散热，兼顾防尘", 0.6))
        return r


# ============================================================
# AI 辅助电路仿真（P2，一阶，非 SPICE；D17 用本板实测几何）
# ============================================================
def resolve_power_width(ir, net_name: str, context: dict):
    """D17：实测网络线宽 > context 显式 > 默认情景假设。返回 (width, assumed, evidence)。"""
    if context.get('power_trace_width_mm') is not None:
        return float(context['power_trace_width_mm']), False, 'context 显式指定'
    for net in ir.nets:
        if net.name == net_name and getattr(net, 'min_width_mm', 0.0) > 0:
            w = float(net.min_width_mm)
            return w, False, f'实测网络 {net_name} 线宽 {w:g}mm'
    first = next((n for n in ir.nets if is_power_net(n.name)
                  and not is_ground_net(n.name)
                  and getattr(n, 'min_width_mm', 0.0) > 0), None)
    if first is not None:
        w = float(first.min_width_mm)
        return w, False, f'实测网络 {first.name} 线宽 {w:g}mm'
    return (float(DEFAULTS.default_trace_width_mm), True,
            '情景假设：无实测电源网络线宽，按默认 0.5mm')


def resolve_power_current(ir, context: dict):
    """D17：电流来源优先级 context 显式 > 器件耐流推断 > 情景假设。"""
    if context.get('current_a') is not None:
        return float(context['current_a']), False, 'context 显式指定'
    # 从电源网络上的连接器/稳压器件尝试推断耐流
    for c in ir.components:
        if c.ref.startswith(('U', 'IC', 'J')):
            value = str(c.value or '').lower()
            for token in ('2a', '2.0a', '3a', '3.3a'):
                if token in value:
                    return float(token[:-1]), False, f'由 {c.ref}({c.value}) 耐流推断'
    return float(DEFAULTS.default_current_a), True, '情景假设：电流未知，按 2A'


@register
class SimulationExpert(Expert):
    name = "simulation"
    stage = "simulate"
    desc = "一阶电路仿真：载流/温升裕量扫描"

    def analyze(self, ir, context=None):
        context = context or {}
        r = self._result(status="degraded",
                         note="一阶闭式估算，非 SPICE/场仿真")

        power_net = next((n.name for n in ir.nets
                          if is_power_net(n.name) and not is_ground_net(n.name)), '')
        width, w_assumed, w_ev = resolve_power_width(ir, power_net, context)
        cur, c_assumed, c_ev = resolve_power_current(ir, context)
        assumed = w_assumed or c_assumed
        evidence = f'{w_ev}；{c_ev}'
        copper = resolve(context, 'copper_um', DEFAULTS.copper_um)
        cap = solver.current_capacity(width, copper, DEFAULTS.temp_rise_c)
        margin = (cap - cur) / cur if cur else 0
        r.metrics["trace_width_mm"] = width
        r.metrics["current_a"] = cur
        r.metrics["capacity_a"] = round(cap, 2)
        r.metrics["current_margin"] = round(margin, 2)
        r.metrics["assumed"] = assumed
        r.metrics["evidence"] = evidence

        if margin < 0:
            r.findings.append(Finding(
                "info" if assumed else "critical", "SIM-01",
                f"走线载流不足：{cur}A 超过容量 {cap:.2f}A"
                + ('（情景假设，非实测结论）' if assumed else ''),
                evidence + ('；默认参数不产出 critical' if assumed else '；存在过热/熔断风险')))
            need = solver.required_width(cur, copper, DEFAULTS.temp_rise_c)
            r.proposals.append(Proposal(
                "加宽走线至安全裕量", power_net or "电源走线",
                f"需约 {need:.2f}mm（依据 {evidence}）", 0.9))
        elif margin < 0.3:
            r.findings.append(Finding(
                "info" if assumed else "warning", "SIM-02",
                f"载流裕量仅 {margin*100:.0f}%，偏紧",
                evidence + ('；建议留 ≥30% 裕量' if not assumed else '；情景假设')))
        else:
            r.findings.append(Finding(
                "info", "SIM-03",
                f"载流裕量 {margin*100:.0f}%，满足一阶校核", evidence))
        return r
