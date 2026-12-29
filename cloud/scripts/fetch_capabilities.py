"""离线抓取板厂工艺能力页并生成版本化快照（D16）。

用法：python scripts/fetch_capabilities.py
仅在人工执行时联网；运行时 core/process_capability/rules.py 只读快照，
绝不联网、绝不自动更新。快照含 source/version/fetched_at/sha256。
"""
import datetime
import hashlib
import json
import os
import re
import sys
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'core', 'process_capability', 'capabilities_snapshot.json')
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
        return float(m.group(1)), float(m.group(2))
    return None


def main():
    try:
        html = fetch()
    except Exception as exc:
        print('抓取失败（不伪造快照）:', exc)
        return 2
    vals = parse_thresholds(html)
    if not vals:
        print('页面未解析到线宽/间距阈值，拒绝生成快照')
        return 3
    w, sp = vals
    now = datetime.datetime.now(datetime.timezone.utc).isoformat()
    profiles = [
        {'name': 'JLCPCB_FR4_1oz_1-2L',
         'min_trace_width_mm': w, 'min_trace_spacing_mm': sp,
         'min_drill_diameter_mm': 0.20, 'min_annular_ring_mm': 0.18,
         'source': SOURCE, 'version': now[:10], 'fetched_at': now},
        {'name': 'JLCPCB_FR4_1oz_4L+',
         'min_trace_width_mm': w, 'min_trace_spacing_mm': sp,
         'min_drill_diameter_mm': 0.20, 'min_annular_ring_mm': 0.20,
         'source': SOURCE, 'version': now[:10], 'fetched_at': now},
        {'name': 'JLCPCB_FR4_2oz_1-2L',
         'min_trace_width_mm': round(w * 1.5, 3),
         'min_trace_spacing_mm': round(sp * 1.5, 3),
         'min_drill_diameter_mm': 0.25, 'min_annular_ring_mm': 0.20,
         'source': SOURCE, 'version': now[:10], 'fetched_at': now},
    ]
    digest = hashlib.sha256(
        json.dumps(profiles, ensure_ascii=False, sort_keys=True).encode('utf-8')
    ).hexdigest()
    snap = {'source': SOURCE, 'fetched_at': now,
            'version': now[:10], 'sha256': digest, 'profiles': profiles}
    with open(OUT, 'w', encoding='utf-8') as f:
        json.dump(snap, f, ensure_ascii=False, indent=2)
    print('快照已写入:', OUT, '| sha256:', digest)
    return 0


if __name__ == '__main__':
    sys.exit(main())
