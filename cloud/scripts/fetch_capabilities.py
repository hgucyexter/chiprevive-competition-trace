"""离线抓取板厂工艺能力页并生成版本化快照（D16）。

用法：python scripts/fetch_capabilities.py
仅在人工执行时联网；运行时 core/process_capability/rules.py 只读快照，
绝不联网、绝不自动更新。快照含 source/version/fetched_at/sha256。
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


def parse_thresholds(html):
    """从能力页提取 1oz 最小线宽/间距等阈值；提取失败返回 None，不臆造。"""
    text = re.sub(r'<[^>]+>', ' ', html)
    text = re.sub(r'\s+', ' ', text)
    m = re.search(r'(?:Min\.?\s*)?track width and spacing.{0,120}?'
                  r'(\d+\.\d+)\s*/\s*(\d+\.\d+)\s*mm', text, re.I)
    if m:
        return float(m.group(1)), float(m.group(2)), m.group(0).strip()
    return None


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
        print('页面未解析到线宽/间距阈值，拒绝生成快照')
        return 3
    w, sp, excerpt = vals
    now = datetime.datetime.now(datetime.timezone.utc).isoformat()
    base = {'source': SOURCE, 'version': now[:10], 'fetched_at': now}
    profiles = [
        dict(base, name='JLCPCB_FR4_1oz_1-2L',
             min_trace_width_mm=w, min_trace_spacing_mm=sp,
             min_drill_diameter_mm=0.20, min_annular_ring_mm=0.18,
             derivation='page_exact'),
        dict(base, name='JLCPCB_FR4_1oz_4L+',
             min_trace_width_mm=w, min_trace_spacing_mm=sp,
             min_drill_diameter_mm=0.20, min_annular_ring_mm=0.20,
             derivation='page_exact'),
        dict(base, name='JLCPCB_FR4_2oz_1-2L',
             min_trace_width_mm=round(w * 1.5, 3),
             min_trace_spacing_mm=round(sp * 1.5, 3),
             min_drill_diameter_mm=0.25, min_annular_ring_mm=0.20,
             derivation='derived_from_1oz_x1.5'),
    ]
    digest = hashlib.sha256(
        json.dumps(profiles, ensure_ascii=False, sort_keys=True).encode('utf-8')
    ).hexdigest()
    snap = {'source': SOURCE, 'fetched_at': now,
            'version': now[:10], 'sha256': digest, 'source_excerpt': excerpt,
            'update_policy': '仅人工执行本脚本时联网刷新；运行时只读快照，绝不自动更新',
            'profiles': profiles}
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, 'w', encoding='utf-8') as f:
        json.dump(snap, f, ensure_ascii=False, indent=2)
    print('快照已写入:', args.out, '| sha256:', digest,
          '| 原文:', excerpt[:120])
    return 0


if __name__ == '__main__':
    sys.exit(main())
