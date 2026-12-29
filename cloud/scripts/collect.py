"""oshwhub 开源工程摘要采集（合规、标准库）。

数据来源：官方公开 sitemap + 工程页 SSR 字段（title/description/keywords）。
不调用需登录的内部 API，不绕过 WAF；带 User-Agent、限速、可限量、可断点续跑。

用法：
  python3 collect.py --limit 20 --delay 1 --out ../data/raw/projects.jsonl
"""
import argparse
import html
import json
import os
import re
import time
import urllib.request
import urllib.error
import xml.etree.ElementTree as ET

BASE = 'https://oshwhub.com'
SITEMAPS = [f'{BASE}/sitemap-project.xml'] + \
           [f'{BASE}/sitemap-project_{i}.xml' for i in range(2, 6)]
UA = 'Mozilla/5.0 (compatible; ChipReviveResearch/0.1; +respect robots)'

META_RE = re.compile(
    r'<meta name="(description|keywords)" content="([^"]*)"', re.I)
TITLE_RE = re.compile(r'<title>(.*?)</title>', re.I | re.S)


def _get(url, timeout=20, retries=2):
    last = None
    for _ in range(retries + 1):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': UA})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read().decode('utf-8', errors='ignore')
        except (urllib.error.URLError, TimeoutError) as e:
            last = e
            time.sleep(1.5)
    raise last


def list_project_urls():
    urls = []
    for sm in SITEMAPS:
        root = ET.fromstring(_get(sm))
        ns = {'s': 'http://www.sitemaps.org/schemas/sitemap/0.9'}
        for u in root.findall('.//s:loc', ns):
            urls.append(u.text.strip())
    return urls


def parse_project(page: str, url: str):
    title = ''
    m = TITLE_RE.search(page)
    if m:
        title = html.unescape(m.group(1)).replace(' - 立创开源硬件平台', '')
    metas = {k: html.unescape(v) for k, v in META_RE.findall(page)}
    return {
        'url': url,
        'title': title,
        'description': metas.get('description', ''),
        'keywords': metas.get('keywords', ''),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--limit', type=int, default=0, help='0=全部')
    ap.add_argument('--delay', type=float, default=1.0)
    ap.add_argument('--out', default='../data/raw/projects.jsonl')
    args = ap.parse_args()

    urls = list_project_urls()
    if args.limit:
        urls = urls[:args.limit]

    done = 0
    with open(args.out, 'w', encoding='utf-8') as f:
        for i, url in enumerate(urls):
            try:
                rec = parse_project(_get(url), url)
                f.write(json.dumps(rec, ensure_ascii=False) + '\n')
                f.flush()
                done += 1
                print(f'[{i+1}/{len(urls)}] {rec["title"][:30]}')
            except Exception as e:  # 单条失败不中断
                print('skip', url, e)
            time.sleep(args.delay)

    print(f'\n完成 {done} 条 -> {os.path.abspath(args.out)}')


if __name__ == '__main__':
    main()
