# -*- coding: utf-8 -*-
"""从真实 lceda-pro 编辑器会话抓取嘉立创 EDA 画布渲染图（非自绘示意）。

依赖官方扩展 API：eda.dmt_EditorControl.getCurrentRenderedAreaImage()
返回画布当前渲染区域的 PNG Blob；本模块把 Blob 转 base64 经 CLI 取回并落盘，
供桌面 GUI 预览框直接显示。无会话 / 未连接时如实返回错误原因，不伪造图像。
"""
import base64
import json
import os
import re
import subprocess
import tempfile
import time

DEFAULT_CLI = r'C:\Program Files\lceda-pro\lceda-pro.exe'
CACHE_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'data', 'cache')

JS_CAPTURE = r'''
const mode = __CLI__.args.mode;
const pageIdx = __CLI__.args.page || 0;
let tab = null;
if (mode === 'sch') {
  const pages = await eda.dmt_Schematic.getAllSchematicPagesInfo();
  if (!pages || !pages.length) return {err: '当前工程没有原理图页'};
  tab = await eda.dmt_EditorControl.openDocument(pages[Math.min(pageIdx, pages.length - 1)].uuid);
} else if (mode === 'pcb') {
  const pcbs = await eda.dmt_Pcb.getAllPcbsInfo();
  if (!pcbs || !pcbs.length) return {err: '当前工程没有 PCB 文档'};
  tab = await eda.dmt_EditorControl.openDocument(pcbs[0].uuid);
}
if (tab) {
  try { await eda.dmt_EditorControl.waitForDocumentReady(tab); } catch (e) {}
  try { await eda.dmt_EditorControl.zoomToAllPrimitives(); } catch (e) {}
  await new Promise(r => setTimeout(r, 900));
}
const blob = await eda.dmt_EditorControl.getCurrentRenderedAreaImage(tab || undefined);
if (!blob) return {err: 'EDA 画布未返回图像（可能未打开文档或渲染未就绪）', tab};
const buf = new Uint8Array(await blob.arrayBuffer());
let bin = '';
for (let i = 0; i < buf.length; i += 8192) {
  bin += String.fromCharCode.apply(null, buf.subarray(i, i + 8192));
}
return {tab, size: blob.size, mime: blob.type, b64: btoa(bin)};
'''


class RealView:
    def __init__(self, cli=DEFAULT_CLI):
        self.cli = cli
        os.makedirs(CACHE_DIR, exist_ok=True)

    def _run(self, *args, timeout=90):
        if not os.path.isfile(self.cli):
            return {'ok': False, 'error': '未找到 lceda-pro CLI：' + self.cli}
        try:
            p = subprocess.run([self.cli, *args], capture_output=True, text=True,
                               encoding='utf-8', errors='replace', timeout=timeout)
        except subprocess.TimeoutExpired:
            return {'ok': False, 'error': f'lceda-pro CLI 超时（{timeout}s）'}
        for line in reversed((p.stdout or '').strip().splitlines()):
            line = line.strip()
            if line.startswith('{'):
                try:
                    return json.loads(line)
                except ValueError:
                    pass
        return {'ok': False, 'error': (p.stdout or p.stderr or '')[-300:]}

    def doctor(self):
        return self._run('doctor', timeout=20)

    def connected(self):
        d = self.doctor()
        return bool(d.get('ok') and (d.get('value') or {}).get('connected'))

    def sessions(self):
        d = self._run('session', 'list', timeout=20)
        return (d.get('value') or []) if d.get('ok') else []

    def alive_session(self, path=None):
        alive = [s for s in self.sessions() if s.get('status') == 'alive']
        if path:
            norm = os.path.normcase(os.path.normpath(path)).replace('\\', '/')
            for s in alive:
                sp = os.path.normcase(os.path.normpath(s.get('path') or '')).replace('\\', '/')
                if norm == sp or norm.rstrip('/') == sp.rstrip('/'):
                    return s['sessionId']
        return alive[0]['sessionId'] if alive else None

    def open_project(self, path, timeout=45):
        """打开 .eprj3 工程并返回真实会话 id；已有同工程会话则复用。"""
        sid = self.alive_session(path)
        if sid:
            return sid, '复用已打开的 EDA 会话'
        if not os.path.isfile(self.cli):
            raise RuntimeError('未安装 lceda-pro：' + self.cli)
        r = self._run('open', '--path', path, '--no-headless', timeout=timeout)
        if not r.get('ok'):
            raise RuntimeError('lceda-pro 打开工程失败：' + json.dumps(r, ensure_ascii=False)[:300])
        sid = (r.get('value') or {}).get('sessionId')
        if not sid:
            raise RuntimeError('lceda-pro 未返回 sessionId')
        # 等待工程文档就绪
        t0 = time.time()
        while time.time() - t0 < 25:
            probe = self._invoke(sid,
                'const a = await eda.dmt_Schematic.getAllSchematicPagesInfo(); '
                'const b = await eda.dmt_Pcb.getAllPcbsInfo(); '
                'return {sch:(a||[]).length, pcb:(b||[]).length};', timeout=20)
            v = probe.get('value') if probe.get('ok') else None
            if isinstance(v, dict) and (v.get('sch') or v.get('pcb')):
                return sid, f'已在 EDA 打开工程（原理图 {v["sch"]} 页 / PCB {v["pcb"]} 个）'
            time.sleep(1.0)
        return sid, 'EDA 会话已打开，但文档尚未就绪'

    def _invoke(self, sid, code, timeout=90, args=None):
        fd, path = tempfile.mkstemp(suffix='.js', prefix='cr_realview_')
        os.close(fd)
        try:
            with open(path, 'w', encoding='utf-8') as f:
                f.write(code)
            cmd = [self.cli, 'invoke', '--session', sid,
                   '--code-file', path, '--timeout', str(int(timeout * 1000))]
            if args is not None:
                cmd += ['--args', json.dumps(args, ensure_ascii=False)]
            p = subprocess.run(cmd, capture_output=True, text=True,
                               encoding='utf-8', errors='replace', timeout=timeout + 10)
            for line in reversed((p.stdout or '').strip().splitlines()):
                line = line.strip()
                if line.startswith('{'):
                    try:
                        return json.loads(line)
                    except ValueError:
                        pass
            return {'ok': False, 'error': (p.stdout or p.stderr or '')[-300:]}
        finally:
            try:
                os.remove(path)
            except OSError:
                pass

    def capture(self, sid, mode='current', page=0):
        """抓真实画布 PNG。mode: current / sch / pcb。返回 (png_path, meta)。"""
        r = self._invoke(sid, JS_CAPTURE, timeout=90, args={'mode': mode, 'page': page})
        v = r.get('value') if r.get('ok') else {}
        if not isinstance(v, dict) or 'b64' not in v:
            msg = (v.get('err') if isinstance(v, dict) else None) or r.get('error') or '未知错误'
            raise RuntimeError(str(msg)[:300])
        data = base64.b64decode(v['b64'])
        fname = f'eda_{mode}_{int(time.time() * 1000)}.png'
        out = os.path.join(CACHE_DIR, fname)
        with open(out, 'wb') as f:
            f.write(data)
        return out, {'bytes': len(data), 'mime': v.get('mime', 'image/png'),
                     'tab': v.get('tab'), 'mode': mode}

    def pages(self, sid):
        r = self._invoke(sid,
            'const a = await eda.dmt_Schematic.getAllSchematicPagesInfo(); '
            'const b = await eda.dmt_Pcb.getAllPcbsInfo(); '
            'return {sch:(a||[]).map(x=>x.name||x.uuid), pcb:(b||[]).map(x=>x.name||x.uuid)};',
            timeout=30)
        return r.get('value') if r.get('ok') else {}
