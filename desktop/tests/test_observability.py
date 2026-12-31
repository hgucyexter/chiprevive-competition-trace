"""M6 可观测性/配置离线测试（零第三方依赖，确定性）。"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                '..', 'core'))

from observability import Diagnostics, DEFAULTS, resolve


def main():
    n = 0
    d = Diagnostics()

    # 1) 记录与计数
    d.record('A', 'first')
    d.record('A', 'second')
    d.record('B', 'third')
    assert d.count() == 3
    assert d.count('A') == 2
    assert d.count('B') == 1
    assert d.has('A') and not d.has('Z')
    n += 1; print("PASS - O1 诊断记录与计数")

    # 2) codes 聚合
    assert d.codes() == {'A': 2, 'B': 1}
    n += 1; print("PASS - O2 事件码聚合")

    # 3) to_list 结构稳定
    lst = d.to_list()
    assert set(lst[0]) == {'code', 'message', 'source', 'line_no', 'context'}
    assert lst[0]['code'] == 'A'
    n += 1; print("PASS - O3 诊断序列化结构")

    # 4) 带 source/line/context
    d.record('C', 'x', source='f.epcb2', line_no=42, context=99)
    last = d.events[-1]
    assert last.source == 'f.epcb2' and last.line_no == 42 and last.context == '99'
    n += 1; print("PASS - O4 诊断来源/行号/上下文")

    # 5) 集中默认值与历史一致
    assert DEFAULTS.copper_um == 35.0
    assert DEFAULTS.default_current_a == 2.0
    assert DEFAULTS.default_trace_width_mm == 0.5
    assert DEFAULTS.enclosure_gap_mm == 1.5
    assert DEFAULTS.enclosure_wall_mm == 1.5
    assert DEFAULTS.enclosure_inset_mm == 3.5
    n += 1; print("PASS - O5 集中默认与历史行为一致")

    # 6) resolve 注入优先、缺失回退
    assert resolve({'k': 7}, 'k', 1) == 7
    assert resolve({}, 'k', 1) == 1
    assert resolve({'k': None}, 'k', 1) == 1
    n += 1; print("PASS - O6 resolve 注入优先与回退")

    print(f"\n========== {n}/{n} 通过 ==========")
    return n


if __name__ == '__main__':
    main()
