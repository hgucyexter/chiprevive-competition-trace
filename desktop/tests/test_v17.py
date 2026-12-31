"""v1.7 真复刻：repro 纯逻辑 + 层数修复 + 编辑器保存产物归一化。

运行：PYTHONDONTWRITEBYTECODE=1 python3 tests/test_v17.py
离线、无网络、无 LLM；样例为仓库自带 demo_sensor 与一次真实复刻产物。
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, 'core'))

from readers import read  # noqa: E402
import repro  # noqa: E402

SRC = os.path.join(ROOT, 'data', 'samples', 'demo_sensor.eprj3')
REPRO = os.path.join(ROOT, 'data', 'samples', 'demo_sensor_repro_result.eprj3')
REPORT = os.path.join(ROOT, 'data', 'samples', 'demo_sensor_repro_report.json')
_RESULTS = []


def check(label, cond):
    _RESULTS.append((label, bool(cond)))
    print(('PASS - ' if cond else 'FAIL - ') + label)


def main():
    # V17-1 源工程网表
    src = read(SRC)
    exp = repro.netlist_of(src)
    check('V17-1 源工程 demo_sensor 网表 = 3 器件/6 引脚/3 网络',
          exp == {'R1': {'1': 'VCC', '2': 'SIG'},
                  'R2': {'1': 'SIG', '2': 'GND'},
                  'J1': {'1': 'VCC', '2': 'GND'}})

    # V17-2 复刻产物读回：网表与原工程 100% 等价
    gen = read(REPRO)
    act = repro.netlist_of(gen)
    diff = repro.netlist_diff(exp, act)
    check('V17-2 复刻产物网表与原工程逐引脚等价（3 器件/6 引脚/3 网络）',
          diff['equal'] and diff['pins'] == 6 and diff['nets'] == 3
          and len(gen.components) == 3)

    # V17-3 层数修复：PCB 模板写出 32 个 use=false 的 Inner 占位层，不得计成 34 层
    raw_pcb = os.path.join(REPRO, 'pcb', 'PCB1.epcb2')
    text = open(raw_pcb, encoding='utf-8').read()
    n_inner_unused = text.count('"layerType":"SIGNAL","layerName"') + \
        sum(1 for l in text.splitlines()
            if '"type":"LAYER"' in l and '"layerType":"SIGNAL"' in l
            and '"use":false' in l)
    check('V17-3 复刻 PCB 层数=2（原始文件含未启用内层占位 use=false）',
          gen.stackup.layers == 2 and src.stackup.layers == 2
          and n_inner_unused > 0)

    # V17-4 网表差异检测：改一个引脚网络即判不等
    bad = json.loads(json.dumps(exp))
    bad['R1']['2'] = 'VCC'
    d2 = repro.netlist_diff(exp, bad)
    check('V17-4 网表差异可检出（R1.2 网络不一致）',
          (not d2['equal']) and any('R1.2' in x for x in d2['diffs']))

    # V17-5 归一化：补齐缺失必填字段 + 修尾记录缺 '|'，输出每条为合法记录
    sample = '\n'.join([
        '{"type":"ATTR","ticket":1,"id":"a"}||{"key":"Designator","value":"R1"}|',
        '{"type":"PAD","ticket":2,"id":"p"}||{"num":"1","centerX":0,"centerY":0}|',
        '{"type":"PAD_NET","ticket":3,"id":["PAD_NET","c","1","p"]}||{"padNet":"VCC"}|',
        '{"type":"PRIMITIVE","ticket":4,"id":"x"}||{"color":"#FFCC00"}|',
        '{"type":"PREFERENCE","ticket":5,"id":"PREFERENCE"}||{"snap":true}|',
        '{"type":"LINE","ticket":6,"id":"l"}||{"startX":1,"startY":2,"endX":3,"endY":4,"width":10}',
    ]) + '\n'
    fixed, stats = repro.normalize_generated_source(sample)
    lines = fixed.splitlines()
    ok_json = all(json.loads(l.split('||')[1].rstrip('|')) for l in lines)
    ok_pipe = all(l.endswith('|') for l in lines)
    p0 = json.loads(lines[0].split('||')[1].rstrip('|'))
    p1 = json.loads(lines[1].split('||')[1].rstrip('|'))
    p2 = json.loads(lines[2].split('||')[1].rstrip('|'))
    p4 = json.loads(lines[4].split('||')[1].rstrip('|'))
    check('V17-5 归一化补齐 bold/italic/display/padLen/preferenceConfig 并修复尾行 |',
          ok_json and ok_pipe
          and p0.get('bold') is False and p0.get('italic') is False
          and p1.get('display') is True and p1.get('padLen') is None
          and p2.get('padLen') is None
          and p4.get('preferenceConfig') == ''
          and stats.get('trailing_pipe') == 1)

    # V17-6 幂等且不改已有值
    fixed2, stats2 = repro.normalize_generated_source(fixed)
    check('V17-6 归一化幂等（二次调用 0 变更，已有值保持不变）',
          stats2 == {} and fixed2 == fixed)

    # V17-7 真实运行报告：REPRO_OK + 网表等价 + DRC 0 违规 + 校验 0 error
    rep = json.load(open(REPORT, encoding='utf-8'))
    val = rep['validate']
    check('V17-7 复刻报告 REPRO_OK/网表等价/DRC passed/校验 0 error/5 段走线',
          rep['result'] == 'REPRO_OK'
          and rep['schematic']['diff']['equal'] and rep['reopen']['netlist_diff']['equal']
          and rep['reopen']['pcb']['drc']['state'] == 'passed'
          and rep['reopen']['pcb']['drc']['totalCount'] == 0
          and val['sch']['summary']['error'] == 0 and val['pcb']['summary']['error'] == 0
          and len(rep['reopen']['pcb']['tracks']) == 5)

    # V17-8 报告里的真实料号与 LAYOUT 规格一致（按立创编号选真器件）
    sp = json.load(open(os.path.join(ROOT, 'data', 'samples',
                                     'demo_sensor.repro.json'), encoding='utf-8'))
    lcsc = {p['ref']: p['lcsc'] for p in rep['placed']['parts']}
    check('V17-8 复刻用真实立创料号：R1/R2=C25804、J1=C124375（来自系统库解析）',
          lcsc == {'R1': 'C25804', 'R2': 'C25804', 'J1': 'C124375'}
          and lcsc == {k: v['lcsc'] for k, v in sp['parts'].items()}
          and all(p.get('ok') for p in rep['placed']['parts']))

    failed = [name for name, ok in _RESULTS if not ok]
    print(f"\nv1.7 新增套件：{len(_RESULTS) - len(failed)}/{len(_RESULTS)} 通过")
    if failed:
        print('失败:', failed)
        sys.exit(1)


if __name__ == '__main__':
    main()
