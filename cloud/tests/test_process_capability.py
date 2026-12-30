"""M5 工艺能力库离线测试（规则/特征构建/M 真实评分，零 LLM）。"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'src'))

from board_ir import BoardIR, ManufacturingFeatures
from process_capability import (DEFAULT_PROFILE, available_profiles,
                                ManufacturingFeaturesBuilder,
                                score_manufacturing, SOURCE_URL)


def main():
    n = 0

    # 1) profile 纯数据完整且带来源/版本
    p = DEFAULT_PROFILE
    assert p.min_trace_width_mm == 0.10
    assert p.min_trace_spacing_mm == 0.10
    assert p.min_drill_diameter_mm == 0.20
    assert p.min_annular_ring_mm == 0.18
    assert p.source == SOURCE_URL and p.version
    n += 1; print("PASS - P1 工艺 profile 阈值/来源/版本完整")

    # 2) available_profiles 确定性
    # v1.4 口径变更（004-2）：启用只读能力快照后，快照 profile 的 version/
    # fetched_at 为抓取当日值，故按同名 profile 核对阈值一致而非对象全等。
    profs = available_profiles()
    same = next((x for x in profs if x.name == DEFAULT_PROFILE.name), None)
    assert len(profs) >= 2 and same is not None
    for attr in ('min_trace_width_mm', 'min_trace_spacing_mm',
                 'min_drill_diameter_mm', 'min_annular_ring_mm'):
        assert getattr(same, attr) == getattr(DEFAULT_PROFILE, attr)
    assert all(p.source and p.version and p.fetched_at for p in profs)
    n += 1; print("PASS - P2 快照/内置 profile 多档且阈值一致、元信息完整（004-2口径）")

    # 3) builder 收集与排序，忽略非正值
    b = ManufacturingFeaturesBuilder()
    b.add_trace_width(0.3); b.add_trace_width(0.1); b.add_trace_width(0)
    b.add_hole(0.6); b.add_hole(0.2)
    b.add_annular_ring(0.5)
    b.add_clearance(0.25)
    f = b.build()
    assert f.trace_widths_mm == [0.1, 0.3]
    assert f.hole_diameters_mm == [0.2, 0.6]
    assert f.annular_rings_mm == [0.5]
    assert f.clearances_mm == [0.25]
    n += 1; print("PASS - P3 特征构建器收集/排序/过滤")

    # 4) 派生极值与计数
    assert f.min_trace_width_mm == 0.1 and f.n_traces == 2
    assert f.min_hole_diameter_mm == 0.2 and f.n_holes == 2
    assert f.min_annular_ring_mm == 0.5 and f.n_annular == 1
    assert f.min_clearance_mm == 0.25 and f.has_clearance
    n += 1; print("PASS - P4 派生极值与计数")

    # 5) annular_from_pad
    assert b.annular_from_pad(1.6, 0.6) == 0.5
    n += 1; print("PASS - P5 环宽公式 (size-hole)/2")

    # 6) 无几何 -> 0 且显式注明（满分占位被消除）
    empty = BoardIR()
    s0 = score_manufacturing(empty)
    assert s0.score == 0.0 and s0.weight == 25
    assert '无法评估' in s0.details[0]
    n += 1; print("PASS - P6 无几何显式判 0，杜绝满分占位")

    # 7) 全部满足 -> 满分 25
    ok = BoardIR()
    ok.manufacturing = ManufacturingFeatures(
        trace_widths_mm=[0.2, 0.3], hole_diameters_mm=[0.6],
        annular_rings_mm=[0.5], clearances_mm=[0.25])
    s7 = score_manufacturing(ok)
    assert s7.score == 25.0
    n += 1; print("PASS - P7 全部合规真实满分 25")

    # 8) 违规按比例扣分且明细可追溯
    bad = BoardIR()
    bad.manufacturing = ManufacturingFeatures(
        trace_widths_mm=[0.05, 0.2], hole_diameters_mm=[0.1, 0.6],
        annular_rings_mm=[0.1, 0.5], clearances_mm=[0.05, 0.3])
    s8 = score_manufacturing(bad)
    assert 0 < s8.score < 25
    assert any('低于门槛' in d for d in s8.details)
    n += 1; print("PASS - P8 违规按比例扣分且明细可追溯")

    # 9) 缺类图元不参与计分（归一化仍以 25 为满分）
    partial = BoardIR()
    partial.manufacturing = ManufacturingFeatures(
        hole_diameters_mm=[0.6], annular_rings_mm=[0.5])
    s9 = score_manufacturing(partial)
    assert s9.score == 11.0
    assert any('coverage=0.44' in d for d in s9.details)
    assert any('未评估' in d for d in s9.details)
    n += 1; print("PASS - P9 缺类记0且披露 coverage（D13口径）")

    # 10) 自定义 profile 注入生效
    from process_capability.rules import ProcessProfile
    strict = ProcessProfile('strict', 0.3, 0.3, 0.5, 0.4, 'test', 'v1')
    st = BoardIR()
    st.manufacturing = ManufacturingFeatures(trace_widths_mm=[0.2, 0.4])
    s10 = score_manufacturing(st, strict)
    assert s10.score < 25  # 0.2 < 0.3 一处违规
    n += 1; print("PASS - P10 自定义 profile 注入生效")

    print(f"\n========== {n}/{n} 通过 ==========")
    return n


if __name__ == '__main__':
    main()
