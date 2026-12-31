"""按指挥端显式批准生成料号审批单（004-1，不自动下单/不臆造）。

用法：
  python3 scripts/apply_partno_approval.py --groups A,B1,B2,C1,C2,C3,C4,C5 \
      --approved-by "指挥端" [--override C4=Cxxxx,D10=Cyyyy]
  python3 scripts/apply_partno_approval.py --clear

每个 --override 料号均经真实立创 MCP 核对 productCode + 现货后才写入；
未给出的 C6/C7（C4=0、D10=SCHOTTKY）保持留空，S 维诚实扣分。
"""
import argparse
import datetime
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'src'))
from mcp_client import MCPClient  # noqa: E402
from partno import approval_path  # noqa: E402

CRED = os.path.join(os.environ.get('LOCALAPPDATA', ''), 'ChipRevive',
                    'lcsc_oauth.json')
SAMPLE = os.path.join(ROOT, 'data', 'samples', 'pic_programmer.kicad_pcb')
REVIEW = os.path.join(ROOT, 'reports', 'pic_programmer_partno_review.json')


def _items(raw):
    try:
        obj = json.loads(raw['content'][0]['text'])
        return [x.get('productVO', x)
                for x in obj['result']['searchResult']['items']]
    except (KeyError, TypeError, ValueError, IndexError):
        return []


def _stock(vo):
    try:
        return int(vo.get('stockNumber') or 0)
    except (TypeError, ValueError):
        return 0


def _verify_code(client, code):
    """用真实 MCP 按编号查询并核对现货；不通过返回 None。"""
    raw = client.call_tool('search_components',
                           {'keyword': code, 'page_size': 10})
    hit = next((v for v in _items(raw)
                if v.get('productCode') == code), None)
    if (hit and _stock(hit) > 0
            and hit.get('stockStatus') in ('有货', '充足')):
        return {'product_code': hit['productCode'],
                'model': hit.get('productModel', ''),
                'package': hit.get('encapsulationModel', ''),
                'stock_status': hit.get('stockStatus', ''),
                'stock_number': _stock(hit),
                'query': code,
                'basis': f'真 MCP search_components({code}) 现货核对'}
    return None


def main():
    ap = argparse.ArgumentParser(description='生成指挥端显式批准的料号审批单')
    ap.add_argument('--groups', default='', help='批准分组 ID，逗号分隔')
    ap.add_argument('--approved-by', default='', help='批准人/指挥端标识（必填）')
    ap.add_argument('--override', default='',
                    help='额外指定 REF=立创编号，逗号分隔（经真 MCP 现货核对）')
    ap.add_argument('--clear', action='store_true', help='删除审批单')
    args = ap.parse_args()
    out = approval_path(SAMPLE)
    if args.clear:
        if os.path.exists(out):
            os.remove(out)
            print('已删除审批单:', out)
        return 0
    if not args.approved_by.strip():
        ap.error('--approved-by 必填：审批必须可追溯到指挥端')
    review = json.load(open(REVIEW, encoding='utf-8'))
    groups = {g['group_id']: g for g in review['groups']}
    chosen = [x.strip() for x in args.groups.split(',') if x.strip()]
    unknown = [g for g in chosen if g not in groups]
    if unknown:
        ap.error('未知分组: ' + ', '.join(unknown))
    refs = {}
    applied_groups = []
    for gid in chosen:
        g = groups[gid]
        if g['status'] != 'ready' or not g['candidate']:
            print(f'跳过 {gid}：无真 MCP 现货候选，需指挥端给出明确型号/容量')
            continue
        applied_groups.append(gid)
        for ref in g['refs']:
            refs[ref] = dict(g['candidate'], status='approved',
                             approved_by=args.approved_by.strip(),
                             reason=g['reason'])
    overrides = [x.strip() for x in args.override.split(',') if x.strip()]
    if overrides:
        cred = json.load(open(CRED, encoding='utf-8'))
        client = MCPClient('https://agent.szlcsc.com/mcp',
                           token=cred['access_token'])
        client.initialize()
        for ov in overrides:
            if '=' not in ov:
                ap.error('override 格式应为 REF=Cxxxx: ' + ov)
            ref, code = ov.split('=', 1)
            rec = _verify_code(client, code.strip())
            if not rec:
                print(f'拒绝 {ref}={code}：真 MCP 未核对到现货')
                continue
            refs[ref.strip()] = dict(rec, status='approved',
                                     approved_by=args.approved_by.strip(),
                                     reason='指挥端显式指定具体料号并经真 MCP 现货核对')
    data = {
        'sample': 'pic_programmer.kicad_pcb',
        'policy': '仅含指挥端显式批准的型号/封装变更与等效替代；未批准项保持无料号',
        'approved_by': args.approved_by.strip(),
        'approved_at': datetime.datetime.now(datetime.timezone.utc).isoformat(),
        'groups': applied_groups,
        'ref_count': len(refs),
        'refs': refs,
    }
    with open(out, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    print('审批单已写入:', out, '| 批准分组:', applied_groups,
          '| 批准位号:', len(refs))
    return 0


if __name__ == '__main__':
    sys.exit(main())
