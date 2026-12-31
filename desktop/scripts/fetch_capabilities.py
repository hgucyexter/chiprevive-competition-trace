"""离线抓取板厂工艺能力页并生成版本化只读快照（D16 / 004-2 / 005）。

用法：python scripts/fetch_capabilities.py [--out <path>]
仅在人工执行时联网；运行时 process_capability/rules.py 只读快照，
绝不联网、绝不自动更新。快照含 source/version/fetched_at/sha256/
source_excerpt/source_exact/update_policy/derivation，sha256 覆盖
除 sha256 自身外的全部快照内容（改任一阈值或原文均会校验失败并回退内置）。
"""
import argparse
import datetime
import hashlib
import json
import os
import re
import sys
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_CAP_DIR = 'src' if os.path.isdir(os.path.join(ROOT, 'src')) else 'core'
OUT = os.path.join(ROOT, _CAP_DIR, 'process_capability',
                   'capabilities_snapshot.json')
SOURCE = 'https://jlcpcb.com/capabilities/'


def fetch(url=SOURCE, timeout=20):
    req = urllib.request.Request(url, headers={
        'User-Agent': 'ChipRevive-CapabilitySniffer/1.0'})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode('utf-8', errors='ignore')


def _text(html):
    return re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', html))


def parse_thresholds(html):
    """从能力页提取 1oz/2oz × 1-2L/多层 的最小线宽/间距原文；失败返回 None。"""
    text = _text(html)
    m1 = re.search(
        r'Min\.?\s*track width and spacing \(1 oz\)\s*'
        r'(\d+\.\d+)\s*/\s*(\d+\.\d+)\s*mm.*?'
        r'1- and 2-layer:\s*(\d+\.\d+)\s*/\s*(\d+\.\d+)\s*mm.*?'
        r'Multilayer:\s*(\d+\.\d+)\s*/\s*(\d+\.\d+)\s*mm', text, re.I)
    m2 = re.search(
        r'Min\.?\s*track width and spacing \(2 oz\)\s*'
        r'(\d+\.\d+)\s*/\s*(\d+\.\d+)\s*mm.*?'
        r'2-layer:\s*(\d+\.\d+)\s*/\s*(\d+\.\d+)\s*mm.*?'
        r'Multilayer:\s*(\d+\.\d+)\s*/\s*(\d+\.\d+)\s*mm', text, re.I)
    if not (m1 and m2):
        return None
    exact = {
        '1oz_1-2L': (float(m1.group(3)), float(m1.group(4)), m1.group(0).strip()),
        '1oz_4L+': (float(m1.group(5)), float(m1.group(6)), m1.group(0).strip()),
        '2oz_1-2L': (float(m2.group(3)), float(m2.group(4)), m2.group(0).strip()),
        '2oz_4L+': (float(m2.group(5)), float(m2.group(6)), m2.group(0).strip()),
    }
    return exact, m1.group(0).strip()


def canonical_sha256(payload: dict) -> str:
    """对除 sha256 外的快照内容做规范序列化哈希（键排序、UTF-8）。"""
    body = {k: v for k, v in payload.items() if k != 'sha256'}
    return hashlib.sha256(
        json.dumps(body, ensure_ascii=False, sort_keys=True).encode('utf-8')
    ).hexdigest()


def main():
    ap = argparse.ArgumentParser(description='抓取板厂能力页生成版本化只读快照')
    ap.add_argument('--out', default=OUT, help='快照输出路径')
    args = ap.parse_args()
    try:
        html = fetch()
    except Exception as exc:
        print('抓取失败（不伪造快照）:', exc)
        return 2
    vals = parse_thresholds(html)
    if not vals:
        print('页面未解析到 1oz/2oz 线宽/间距阈值，拒绝生成快照')
        return 3
    exact, excerpt = vals
    now = datetime.datetime.now(datetime.timezone.utc).isoformat()
    base = {'source': SOURCE, 'version': now[:10], 'fetched_at': now}
    # 常规机械钻孔 0.20mm（0.10mm 为加价极限，不作默认门槛）；
    # PTH 环宽：1oz 2L 绝对最小 0.18mm，4L+ 推荐 0.20mm，2oz 0.254mm。
    specs = (
        ('JLCPCB_FR4_1oz_1-2L', '1oz_1-2L', 0.20, 0.18),
        ('JLCPCB_FR4_1oz_4L+', '1oz_4L+', 0.20, 0.20),
        ('JLCPCB_FR4_2oz_1-2L', '2oz_1-2L', 0.25, 0.254),
        ('JLCPCB_FR4_2oz_4L+', '2oz_4L+', 0.25, 0.254),
    )
    profiles = []
    for name, key, drill, ring in specs:
        w, sp, raw = exact[key]
        profiles.append(dict(
            base, name=name,
            min_trace_width_mm=w, min_trace_spacing_mm=sp,
            min_drill_diameter_mm=drill, min_annular_ring_mm=ring,
            derivation='page_exact', source_excerpt=raw,
        ))
    snap = {
        'source': SOURCE, 'fetched_at': now, 'version': now[:10],
        'source_excerpt': excerpt,
        'source_exact': {
            k: {'min_trace_width_mm': v[0], 'min_trace_spacing_mm': v[1],
                'excerpt': v[2]}
            for k, v in exact.items()
        },
        'update_policy': '仅人工执行本脚本时联网刷新；运行时只读快照，绝不自动更新',
        'profiles': profiles,
    }
    snap['sha256'] = canonical_sha256(snap)
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, 'w', encoding='utf-8') as f:
        json.dump(snap, f, ensure_ascii=False, indent=2)
    print('快照已写入:', args.out, '| sha256:', snap['sha256'])
    for name, key, _, _ in specs:
        w, sp, _ = exact[key]
        print(f'  {name}: {w:.2f} / {sp:.2f} mm (page_exact)')
    return 0


if __name__ == '__main__':
    sys.exit(main())
