"""ChipRevive 桌面版 GUI（tkinter，标准库；仅调用真实后端）。"""
import json
import os
import queue
import sys
import threading
import time
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import backend

BG = '#12161f'
PANEL = '#1b2130'
LINE = '#2c3548'
TEXT = '#e6ecf5'
MUTED = '#9aa8bf'
ACCENT = '#3b82f6'
GREEN = '#22c55e'
AMBER = '#f59e0b'
RED = '#ef4444'


class App:
    def __init__(self, root):
        self.root = root
        self.root.title('ChipRevive 桌面版 · 真实 API 生产工作台')
        self.root.geometry('1180x780')
        self.root.configure(bg=BG)
        try:
            self._icon = tk.PhotoImage(file=os.path.join(HERE, 'icon256.png'))
            self.root.iconphoto(True, self._icon)
        except Exception:
            pass
        self.q = queue.Queue()
        self.running = False
        self.last_result = None
        self._build()
        self.root.after(120, self._drain)
        threading.Thread(target=self._probe_all, daemon=True).start()

    def _card(self, parent, title):
        f = tk.Frame(parent, bg=PANEL, highlightbackground=LINE,
                     highlightthickness=1, padx=12, pady=8)
        tk.Label(f, text=title, bg=PANEL, fg=MUTED,
                 font=('Microsoft YaHei UI', 9, 'bold')).pack(anchor='w')
        v = tk.Label(f, text='检测中…', bg=PANEL, fg=TEXT,
                     font=('Microsoft YaHei UI', 9), justify='left', wraplength=320)
        v.pack(anchor='w', pady=(4, 0))
        return f, v

    def _build(self):
        style = ttk.Style()
        try:
            style.theme_use('clam')
        except tk.TclError:
            pass
        style.configure('Treeview', background=PANEL, foreground=TEXT,
                        fieldbackground=PANEL, rowheight=26)
        style.configure('Treeview.Heading', background='#243049', foreground=TEXT)
        style.configure('TNotebook', background=BG, borderwidth=0)
        style.configure('TNotebook.Tab', background=PANEL, foreground=MUTED, padding=(14, 6))
        style.map('TNotebook.Tab', background=[('selected', '#243049')],
                  foreground=[('selected', TEXT)])

        top = tk.Frame(self.root, bg=BG)
        top.pack(fill='x', padx=14, pady=(12, 6))
        tk.Label(top, text='ChipRevive 桌面版', bg=BG, fg=TEXT,
                 font=('Microsoft YaHei UI', 16, 'bold')).pack(side='left')
        tk.Label(top, text='  真实 LLM · 真实立创 MCP · 真实 lceda-pro ｜ 无 Mock',
                 bg=BG, fg=MUTED, font=('Microsoft YaHei UI', 9)).pack(side='left', pady=(6, 0))
        ttk.Button(top, text='重新检测 API', command=lambda: threading.Thread(
            target=self._probe_all, daemon=True).start()).pack(side='right')

        cards = tk.Frame(self.root, bg=BG)
        cards.pack(fill='x', padx=14, pady=4)
        self.c_llm, self.v_llm = self._card(cards, '① LLM 接口')
        self.c_lcsc, self.v_lcsc = self._card(cards, '② 立创商城 MCP')
        self.c_eda, self.v_eda = self._card(cards, '③ 嘉立创 EDA CLI')
        for c in (self.c_llm, self.c_lcsc, self.c_eda):
            c.pack(side='left', fill='x', expand=True, padx=(0, 8))

        proj = tk.Frame(self.root, bg=PANEL, highlightbackground=LINE,
                        highlightthickness=1, padx=12, pady=10)
        proj.pack(fill='x', padx=14, pady=(8, 6))
        tk.Label(proj, text='工程文件（.kicad_pcb / .eprj3 目录）', bg=PANEL, fg=MUTED,
                 font=('Microsoft YaHei UI', 9, 'bold')).pack(anchor='w')
        row = tk.Frame(proj, bg=PANEL)
        row.pack(fill='x', pady=(6, 0))
        self.path_var = tk.StringVar(value=os.path.join(backend.SAMPLES, 'pic_programmer.kicad_pcb'))
        tk.Entry(row, textvariable=self.path_var, bg='#0e131c', fg=TEXT,
                 insertbackground=TEXT, relief='flat').pack(side='left', fill='x', expand=True, ipady=5)
        ttk.Button(row, text='浏览…', command=self._browse).pack(side='left', padx=6)
        ttk.Button(row, text='浏览 .eprj3 工程…', command=self._browse_dir).pack(side='left', padx=(0, 6))
        self.run_btn = ttk.Button(row, text='▶ 运行真实流水线', command=self._start_run)
        self.run_btn.pack(side='left')
        sample = tk.Frame(proj, bg=PANEL)
        sample.pack(fill='x', pady=(6, 0))
        tk.Label(sample, text='内置真实样例：', bg=PANEL, fg=MUTED,
                 font=('Microsoft YaHei UI', 8)).pack(side='left')
        for name in ('pic_programmer.kicad_pcb', 'demo_sensor.eprj3', 'consistency.eprj3'):
            ttk.Button(sample, text=name, command=lambda n=name: self.path_var.set(
                os.path.join(backend.SAMPLES, n))).pack(side='left', padx=4)

        nb = ttk.Notebook(self.root)
        nb.pack(fill='both', expand=True, padx=14, pady=6)

        # 日志页
        logf = tk.Frame(nb, bg=PANEL)
        nb.add(logf, text='实时日志')
        self.log = tk.Text(logf, bg='#0e131c', fg=TEXT, relief='flat',
                           font=('Consolas', 10), wrap='word', padx=10, pady=8)
        self.log.tag_configure('ok', foreground=GREEN)
        self.log.tag_configure('warn', foreground=AMBER)
        self.log.tag_configure('err', foreground=RED)
        self.log.pack(fill='both', expand=True, padx=8, pady=8)

        # 查料页
        supf = tk.Frame(nb, bg=PANEL)
        nb.add(supf, text='立创查料明细')
        self.sup_tree = ttk.Treeview(supf, columns=('ref', 'value', 'status'), show='headings')
        for k, t in (('ref', '位号'), ('value', '器件 / 查询键'), ('status', '真实状态')):
            self.sup_tree.heading(k, text=t)
        self.sup_tree.column('ref', width=90)
        self.sup_tree.column('value', width=420)
        self.sup_tree.column('status', width=160)
        self.sup_tree.pack(fill='both', expand=True, padx=8, pady=8)

        # RI 页
        rif = tk.Frame(nb, bg=PANEL)
        nb.add(rif, text='RI 评分与诊断')
        head = tk.Frame(rif, bg=PANEL)
        head.pack(fill='x', padx=10, pady=(8, 4))
        self.ri_var = tk.StringVar(value='RI：尚未运行')
        tk.Label(head, textvariable=self.ri_var, bg=PANEL, fg=ACCENT,
                 font=('Microsoft YaHei UI', 14, 'bold')).pack(side='left')
        self.ri_tree = ttk.Treeview(rif, columns=('dim', 'score', 'weight'), show='headings', height=5)
        for k, t in (('dim', '维度'), ('score', '得分'), ('weight', '权重')):
            self.ri_tree.heading(k, text=t)
        self.ri_tree.column('dim', width=180)
        self.ri_tree.column('score', width=120)
        self.ri_tree.column('weight', width=120)
        self.ri_tree.pack(fill='x', padx=10, pady=6)
        tk.Label(rif, text='诊断事件（不可删除，含降级与失败）', bg=PANEL, fg=MUTED,
                 font=('Microsoft YaHei UI', 9, 'bold')).pack(anchor='w', padx=10)
        self.diag_txt = tk.Text(rif, bg='#0e131c', fg=TEXT, relief='flat',
                                font=('Consolas', 9), height=8)
        self.diag_txt.pack(fill='both', expand=True, padx=10, pady=6)

        # 真实回写页
        edaf = tk.Frame(nb, bg=PANEL)
        nb.add(edaf, text='真实 EDA 回写（需批准）')
        tk.Label(edaf, text='需先在 lceda-pro 打开工程并建立会话；未勾选批准绝不写入。',
                 bg=PANEL, fg=AMBER, font=('Microsoft YaHei UI', 9)).pack(anchor='w', padx=10, pady=(10, 4))
        form = tk.Frame(edaf, bg=PANEL)
        form.pack(fill='x', padx=10)
        tk.Label(form, text='session_id', bg=PANEL, fg=MUTED).grid(row=0, column=0, sticky='w', pady=4)
        self.sid_var = tk.StringVar()
        tk.Entry(form, textvariable=self.sid_var, bg='#0e131c', fg=TEXT, relief='flat', width=42).grid(
            row=0, column=1, padx=6, pady=4)
        tk.Label(form, text='project_id', bg=PANEL, fg=MUTED).grid(row=1, column=0, sticky='w', pady=4)
        self.pid_var = tk.StringVar()
        tk.Entry(form, textvariable=self.pid_var, bg='#0e131c', fg=TEXT, relief='flat', width=42).grid(
            row=1, column=1, padx=6, pady=4)
        tk.Label(form, text='变更操作 JSON', bg=PANEL, fg=MUTED).grid(row=2, column=0, sticky='nw', pady=4)
        self.op_txt = tk.Text(form, bg='#0e131c', fg=TEXT, relief='flat', height=4, width=52)
        self.op_txt.insert('1.0', '{"dimension": "document", "action": "review_note", "basis": "ChipRevive GUI"}')
        self.op_txt.grid(row=2, column=1, padx=6, pady=4)
        self.approve = tk.BooleanVar(value=False)
        tk.Checkbutton(edaf, text='我确认授权对当前 EDA 工程执行真实写入（HITL 门控）',
                       variable=self.approve, bg=PANEL, fg=TEXT, selectcolor=PANEL,
                       activebackground=PANEL).pack(anchor='w', padx=10, pady=8)
        ttk.Button(edaf, text='执行真实回写', command=self._start_writeback).pack(anchor='w', padx=10)
        self.wb_txt = tk.Text(edaf, bg='#0e131c', fg=TEXT, relief='flat', font=('Consolas', 9))
        self.wb_txt.pack(fill='both', expand=True, padx=10, pady=8)

        bar = tk.Frame(self.root, bg='#0e131c')
        bar.pack(fill='x', padx=14, pady=(0, 10))
        self.status = tk.StringVar(value='就绪｜所有状态均来自真实 API 探测')
        tk.Label(bar, textvariable=self.status, bg='#0e131c', fg=MUTED,
                 font=('Microsoft YaHei UI', 9)).pack(side='left', padx=8, pady=5)
        ttk.Button(bar, text='打开最新报告', command=self._open_latest).pack(side='right', padx=(6, 0))
        ttk.Button(bar, text='打开报告目录', command=lambda: os.startfile(backend.REPORTS)
                   if os.path.isdir(backend.REPORTS) else None).pack(side='right', padx=6)

    def _set_card(self, label, var, info, color=None):
        var.config(text=info.get('label', ''), fg=color or (GREEN if info.get('ready') else AMBER))

    def _probe_all(self):
        backend.load_user_env()
        for fn, var in ((backend.llm_status, self.v_llm),
                        (lambda: backend.lcsc_status(), self.v_lcsc),
                        (backend.eda_status, self.v_eda)):
            try:
                info = fn()
                color = GREEN if info.get('ready') else (AMBER if '未连接' in str(info.get('label')) else RED)
                self.q.put(('card', (var, info, color)))
            except Exception as e:
                self.q.put(('log', ('API 探测失败：' + str(e)[:200], 'err')))

    def _log(self, msg, tag=None):
        self.log.insert('end', msg + '\n', tag or '')
        self.log.see('end')

    def _browse(self):
        p = filedialog.askopenfilename(filetypes=[('工程文件', '*.kicad_pcb'), ('所有文件', '*.*')])
        if p:
            self.path_var.set(p)

    def _browse_dir(self):
        p = filedialog.askdirectory(title='选择 .eprj3 工程目录（文件夹内含同名 .eprj3 文件）')
        if not p:
            return
        has = any(f.endswith('.eprj3') for f in os.listdir(p)
                  if os.path.isfile(os.path.join(p, f)))
        if not has and not messagebox.askyesno(
                '确认', '该目录下没有 .eprj3 工程文件，仍要使用它吗？'):
            return
        self.path_var.set(p)

    def _open_latest(self):
        d = backend.REPORTS
        if not os.path.isdir(d):
            messagebox.showinfo('暂无报告', '还没有生成过报告，先运行一次真实流水线。')
            return
        cands = sorted((os.path.getmtime(os.path.join(d, f)), os.path.join(d, f))
                       for f in os.listdir(d)
                       if f.endswith(('.md', '.json'))
                       and os.path.isfile(os.path.join(d, f)))
        if cands:
            os.startfile(max(cands)[1])
        else:
            messagebox.showinfo('暂无报告', '还没有生成过报告，先运行一次真实流水线。')

    def _start_run(self):
        if self.running:
            return
        path = self.path_var.get().strip()
        if not os.path.exists(path):
            messagebox.showerror('工程不存在', path)
            return
        self.running = True
        self.run_btn.config(state='disabled')
        for tree in (self.sup_tree, self.ri_tree):
            for i in tree.get_children():
                tree.delete(i)
        self.status.set('运行中｜正在调用真实 API…')
        threading.Thread(target=self._worker, args=(path,), daemon=True).start()

    def _worker(self, path):
        t0 = time.time()
        try:
            res = backend.run_project(path, log=lambda m: self.q.put(('log', (m, None))))
            self.last_result = res
            rep = res['report']
            self.q.put(('result', res))
            self.q.put(('log', (f"真实链路完成，总耗时 {int((time.time()-t0)*1000)} ms", 'ok')))
            self.q.put(('status', f"完成｜RI {rep['initial']['ri']} → {rep['final']['ri']}（{rep['final']['grade']}）｜"
                                  f"报告 {res['json_path']}"))
        except Exception as e:
            self.q.put(('log', ('运行失败：' + repr(e), 'err')))
            self.q.put(('status', '运行失败｜详见日志'))
        finally:
            self.running = False
            self.q.put(('enable_run', None))

    def _start_writeback(self):
        if not self.approve.get():
            messagebox.showwarning('未批准', '请先勾选批准真实写入')
            return
        try:
            op = json.loads(self.op_txt.get('1.0', 'end'))
        except ValueError as e:
            messagebox.showerror('JSON 无效', str(e))
            return
        sid, pid = self.sid_var.get().strip(), self.pid_var.get().strip()
        if not sid or not pid:
            messagebox.showerror('缺少参数', '需要真实 session_id 与 project_id')
            return
        def work():
            try:
                r = backend.real_eda_writeback(sid, pid, op, approved=True,
                                               log=lambda m: self.q.put(('wb', m)))
                self.q.put(('wb', json.dumps(r, ensure_ascii=False, indent=2)))
            except Exception as e:
                self.q.put(('wb', '真实回写失败：' + repr(e)))
        threading.Thread(target=work, daemon=True).start()

    def _drain(self):
        try:
            while True:
                item = self.q.get_nowait()
                kind, val = item
                if kind == 'log':
                    msg, tag = val
                    self._log(msg, tag)
                elif kind == 'card':
                    var, info, color = val
                    var.config(text=info.get('label', ''), fg=color)
                elif kind == 'status':
                    self.status.set(val)
                elif kind == 'enable_run':
                    self.run_btn.config(state='normal')
                elif kind == 'wb':
                    self.wb_txt.insert('end', val + '\n')
                    self.wb_txt.see('end')
                elif kind == 'result':
                    res = val
                    rep = res['report']
                    self.ri_var.set(f"RI：{rep['initial']['ri']} → {rep['final']['ri']}（{rep['final']['grade']}）"
                                    f"｜LLM {'真实' if res['real_flags']['llm'] else '降级'}"
                                    f"｜立创 {'真实' if res['real_flags']['lcsc'] else '降级'}")
                    for k, v in rep['final']['sub'].items():
                        self.ri_tree.insert('', 'end', values=(k, v['score'], v['weight']))
                    for line in res['supply_lines']:
                        cells = [c.strip() for c in line.strip('|').split('|')]
                        if len(cells) == 3:
                            self.sup_tree.insert('', 'end', values=cells)
                    self.diag_txt.delete('1.0', 'end')
                    for e in rep.get('diagnostics') or []:
                        self.diag_txt.insert('end', f"{e['code']}: {e['message']}\n")
                    if not rep.get('diagnostics'):
                        self.diag_txt.insert('end', '无诊断事件\n')
        except queue.Empty:
            pass
        self.root.after(120, self._drain)


if __name__ == '__main__':
    backend.load_user_env()
    root = tk.Tk()
    App(root)
    root.mainloop()
