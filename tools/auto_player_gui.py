#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
成语接龙 · 独立自动化测试程序图形界面（Tkinter）

可直接双击或运行：
    python3 tools/auto_player_gui.py
"""
from __future__ import annotations

import queue
import sys
import threading
from pathlib import Path
from typing import Optional

_TOOLS_DIR = Path(__file__).resolve().parent
if str(_TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(_TOOLS_DIR))

from auto_player import (  # noqa: E402
    _DEFAULT_URL,
    MoveRecord,
    ReferenceDict,
    RunReport,
    VocabMatcher,
    WebAutoPlayer,
)


def launch_gui() -> None:
    import tkinter as tk
    from tkinter import filedialog, messagebox, scrolledtext, ttk

    root = tk.Tk()
    root.title("成语接龙 · 独立自动接龙测试程序")
    root.geometry("920x700")
    root.minsize(780, 580)
    root.configure(bg="#f7f4ee")

    style = ttk.Style()
    try:
        style.theme_use("clam")
    except Exception:
        pass
    style.configure("TFrame", background="#f7f4ee")
    style.configure("Card.TFrame", background="#fffdf8", relief="solid", borderwidth=1)
    style.configure("TLabel", background="#f7f4ee", foreground="#2b2b2b")
    style.configure("Card.TLabel", background="#fffdf8", foreground="#2b2b2b")
    style.configure("Title.TLabel", background="#f7f4ee", foreground="#1f3864", font=("", 14, "bold"))

    ref_dict = ReferenceDict.auto_discover()
    ui_queue: "queue.Queue[tuple]" = queue.Queue()
    stop_event_box: dict = {"ev": None}
    worker_box: dict = {"thread": None}
    matcher_box: dict = {"matcher": None, "vocab_path": None}

    # ---------- 变量 ----------
    var_url = tk.StringVar(value=_DEFAULT_URL)
    var_acct = tk.StringVar(value="")
    var_mode = tk.StringVar(value="保持网页当前")
    var_tone = tk.StringVar(value="保持网页当前")
    var_interval = tk.StringVar(value="0.0")
    var_interval_max = tk.StringVar(value="")
    var_rounds = tk.StringVar(value="3")
    var_on_stuck = tk.StringVar(value="认输记入画像")
    var_cdp = tk.StringVar(value="")
    var_headless = tk.BooleanVar(value=False)

    var_vocab_stat = tk.StringVar(value="尚未导入词库（支持导入 .txt/.csv/.json 或直接在下方粘贴成语）")
    var_metrics = tk.StringVar(value="局数：0  |  手数：0  |  最近反应：—  |  平均反应：—  |  最高反应：—")

    # ---------- 顶部标题 ----------
    hdr = ttk.Frame(root, padding=(14, 12, 14, 6))
    hdr.pack(fill="x")
    ttk.Label(hdr, text="成语接龙 · 独立自动测试程序", style="Title.TLabel").pack(side="left")
    ref_txt = (
        f"本地参考词典已就绪（{len(ref_dict.entries)} 条）"
        if ref_dict and ref_dict.entries
        else "未检测到本地参考词典（启动浏览器后将自动从网页提取）"
    )
    ttk.Label(hdr, text=ref_txt, foreground="#8a8272").pack(side="right")

    # ---------- 参数配置区 ----------
    cfg = ttk.Frame(root, padding=(14, 4, 14, 6))
    cfg.pack(fill="x")

    r1 = ttk.Frame(cfg)
    r1.pack(fill="x", pady=3)
    ttk.Label(r1, text="网页地址：", width=10).pack(side="left")
    ttk.Entry(r1, textvariable=var_url).pack(side="left", fill="x", expand=True, padx=(0, 6))
    ttk.Button(r1, text="选择本地网页", command=lambda: choose_local_html()).pack(side="left")

    r2 = ttk.Frame(cfg)
    r2.pack(fill="x", pady=3)
    ttk.Label(r2, text="测试账号：", width=10).pack(side="left")
    ttk.Entry(r2, textvariable=var_acct, width=14).pack(side="left", padx=(0, 12))
    ttk.Label(r2, text="模式：").pack(side="left")
    ttk.Combobox(
        r2, textvariable=var_mode, width=12, state="readonly",
        values=("保持网页当前", "学习模式(study)", "对抗模式(battle)")
    ).pack(side="left", padx=(0, 12))
    ttk.Label(r2, text="声调：").pack(side="left")
    ttk.Combobox(
        r2, textvariable=var_tone, width=12, state="readonly",
        values=("保持网页当前", "允许谐音", "严格同调")
    ).pack(side="left", padx=(0, 12))
    ttk.Label(r2, text="卡住处理：").pack(side="left")
    ttk.Combobox(
        r2, textvariable=var_on_stuck, width=13, state="readonly",
        values=("认输记入画像", "直接新一轮", "停在当前")
    ).pack(side="left")

    r3 = ttk.Frame(cfg)
    r3.pack(fill="x", pady=3)
    ttk.Label(r3, text="作答间隔(秒)：", width=11).pack(side="left")
    ttk.Entry(r3, textvariable=var_interval, width=7).pack(side="left", padx=(0, 8))
    ttk.Label(r3, text="~ 上限(可选)：").pack(side="left")
    ttk.Entry(r3, textvariable=var_interval_max, width=7).pack(side="left", padx=(0, 12))
    ttk.Label(r3, text="连续局数(0=持续)：").pack(side="left")
    ttk.Entry(r3, textvariable=var_rounds, width=6).pack(side="left", padx=(0, 12))
    ttk.Label(r3, text="CDP 端口(可选)：").pack(side="left")
    ttk.Entry(r3, textvariable=var_cdp, width=20).pack(side="left", padx=(0, 8))
    ttk.Checkbutton(r3, text="后台无头", variable=var_headless).pack(side="left")

    # ---------- 词库导入与编辑 ----------
    vframe = ttk.Frame(root, padding=(14, 4, 14, 6))
    vframe.pack(fill="both", expand=False)

    vbar = ttk.Frame(vframe)
    vbar.pack(fill="x", pady=(0, 4))
    ttk.Label(vbar, text="个人词库：", font=("", 10, "bold")).pack(side="left")
    ttk.Button(vbar, text="导入文件 (.txt/.csv/.json)", command=lambda: load_vocab_file()).pack(side="left", padx=(4, 6))
    ttk.Button(vbar, text="加载示例词库(600词)", command=lambda: load_sample_vocab()).pack(side="left", padx=(0, 6))
    ttk.Button(vbar, text="解析文本框词库", command=lambda: parse_textbox_vocab()).pack(side="left", padx=(0, 10))
    ttk.Label(vbar, textvariable=var_vocab_stat, foreground="#1f3864").pack(side="left", fill="x", expand=True)

    txt_vocab = scrolledtext.ScrolledText(vframe, height=8, font=("", 10), bg="#fffdf8")
    txt_vocab.pack(fill="x")
    txt_vocab.insert("1.0", "# 在此粘贴成语（每行一条，或点击上方「导入文件」/「加载示例词库」）\n")

    # ---------- 启动控制与指标 ----------
    cbar = ttk.Frame(root, padding=(14, 6, 14, 4))
    cbar.pack(fill="x")
    btn_start = tk.Button(
        cbar, text="开始自动接龙", bg="#1f3864", fg="#ffffff",
        relief="flat", padx=14, pady=5, command=lambda: start_run()
    )
    btn_start.pack(side="left", padx=(0, 8))
    btn_stop = tk.Button(
        cbar, text="停止", bg="#a34a3a", fg="#ffffff",
        relief="flat", padx=14, pady=5, state="disabled", command=lambda: stop_run()
    )
    btn_stop.pack(side="left", padx=(0, 14))
    ttk.Label(cbar, textvariable=var_metrics, font=("", 10, "bold"), foreground="#2f4f8f").pack(side="left")

    # ---------- 实时日志 ----------
    lframe = ttk.Frame(root, padding=(14, 2, 14, 12))
    lframe.pack(fill="both", expand=True)
    txt_log = scrolledtext.ScrolledText(lframe, height=12, font=("", 10), bg="#ffffff", state="disabled")
    txt_log.pack(fill="both", expand=True)

    def append_log(line: str) -> None:
        txt_log.configure(state="normal")
        txt_log.insert("end", line + "\n")
        txt_log.see("end")
        txt_log.configure(state="disabled")

    def choose_local_html() -> None:
        p = filedialog.askopenfilename(
            title="选择本地网页 index.html",
            filetypes=[("HTML 网页", "*.html *.htm"), ("所有文件", "*.*")],
        )
        if p:
            var_url.set(p)

    def _update_matcher(m: VocabMatcher, label: str) -> None:
        matcher_box["matcher"] = m
        var_vocab_stat.set(
            f"{label}：有效 {m.stats.loaded} 条（覆盖 {m.stats.covered_syls} 音节，"
            f"去重 {m.stats.duplicates}，待网页定音 {m.stats.unresolved}）"
        )

    def load_vocab_file() -> None:
        p = filedialog.askopenfilename(
            title="导入个人词库文件",
            filetypes=[
                ("支持格式", "*.txt *.csv *.json"),
                ("文本词库", "*.txt"),
                ("CSV 表格", "*.csv"),
                ("JSON 文件", "*.json"),
                ("所有文件", "*.*"),
            ],
        )
        if not p:
            return
        try:
            m = VocabMatcher.from_file(p, ref_dict=ref_dict)
            matcher_box["vocab_path"] = p
            _update_matcher(m, f"文件 {Path(p).name}")
            preview_lines = [e.word for e in m.entries[:80]]
            if len(m.entries) > 80:
                preview_lines.append(f"# ...（其余 {len(m.entries) - 80} 条已在内存中就绪，未全部展开显示）")
            if m.pending_words:
                preview_lines.append(f"# 待联网/打开网页后自动识别读音：{len(m.pending_words)} 条")
            txt_vocab.delete("1.0", "end")
            txt_vocab.insert("1.0", "\n".join(preview_lines))
            append_log(f"[词库] 已导入 {p}（有效 {m.stats.loaded} 条）")
        except Exception as exc:
            messagebox.showerror("导入失败", str(exc))

    def load_sample_vocab() -> None:
        sample = _TOOLS_DIR / "sample_vocab.txt"
        if not sample.exists():
            messagebox.showwarning("提示", f"未找到示例词库：{sample}")
            return
        raw = sample.read_text(encoding="utf-8")
        txt_vocab.delete("1.0", "end")
        txt_vocab.insert("1.0", raw)
        m = VocabMatcher.from_text(raw, ref_dict=ref_dict)
        matcher_box["vocab_path"] = str(sample)
        _update_matcher(m, "示例词库")
        append_log(f"[词库] 已加载示例词库：{sample}（有效 {m.stats.loaded} 条）")

    def parse_textbox_vocab() -> Optional[VocabMatcher]:
        raw = txt_vocab.get("1.0", "end").strip()
        if not raw:
            messagebox.showwarning("提示", "词库文本框为空，请先导入文件或粘贴成语。")
            return None
        m = VocabMatcher.from_text(raw, ref_dict=ref_dict)
        _update_matcher(m, "文本框词库")
        append_log(f"[词库] 解析文本框完成：有效 {m.stats.loaded} 条（覆盖 {m.stats.covered_syls} 音节）")
        return m

    def start_run() -> None:
        if worker_box["thread"] and worker_box["thread"].is_alive():
            return
        raw_box = txt_vocab.get("1.0", "end").strip()
        # 如果用户导入了 >80 条且没改动预览标记，则直接复用已有 matcher；否则按文本框内容解析
        if matcher_box["matcher"] and "# ...（其余" in raw_box:
            m = matcher_box["matcher"]
        else:
            m = parse_textbox_vocab()
        if not m or (m.stats.loaded == 0 and m.stats.unresolved == 0):
            messagebox.showwarning("无法启动", "词库里没有可用成语，请先导入或输入词库。")
            return

        try:
            interval = float(var_interval.get().strip() or "0")
            imax_s = var_interval_max.get().strip()
            interval_max = float(imax_s) if imax_s else None
            rounds = int(var_rounds.get().strip() or "1")
        except ValueError:
            messagebox.showerror("参数错误", "作答间隔与局数请填写合法数字。")
            return

        mode_map = {"保持网页当前": None, "学习模式(study)": "study", "对抗模式(battle)": "battle"}
        tone_map = {"保持网页当前": None, "允许谐音": True, "严格同调": False}
        stuck_map = {"认输记入画像": "giveup", "直接新一轮": "new", "停在当前": "stop"}

        ev = threading.Event()
        stop_event_box["ev"] = ev
        reacts: list = []

        btn_start.configure(state="disabled")
        btn_stop.configure(state="normal")
        append_log(f"=== 开始运行 | 目标：{var_url.get().strip()} | 间隔：{interval}s | 局数：{rounds or '持续'} ===")

        player = WebAutoPlayer(
            matcher=m,
            url=var_url.get().strip(),
            interval=interval,
            interval_max=interval_max,
            rounds=rounds,
            account=var_acct.get().strip() or None,
            mode=mode_map.get(var_mode.get()),
            allow_tone=tone_map.get(var_tone.get()),
            on_stuck=stuck_map.get(var_on_stuck.get(), "giveup"),
            headless=bool(var_headless.get()),
            cdp_url=var_cdp.get().strip() or None,
            stop_event=ev,
            on_log=lambda s: ui_queue.put(("log", s)),
            on_move=lambda rec: ui_queue.put(("move", rec)),
        )

        def _worker() -> None:
            try:
                rep = player.run()
                ui_queue.put(("done", rep))
            except Exception as exc:
                ui_queue.put(("error", str(exc)))

        t = threading.Thread(target=_worker, daemon=True)
        worker_box["thread"] = t
        t.start()

        def poll_metrics(rec: MoveRecord) -> None:
            reacts.append(rec.react_ms)
            avg = sum(reacts) / len(reacts)
            mx = max(reacts)
            var_metrics.set(
                f"局数：{rec.round_no}  |  本局手数：{rec.turn_no}  |  "
                f"最近反应：{rec.react_ms:.1f} ms  |  平均：{avg:.1f} ms  |  最高：{mx:.1f} ms"
            )

        root._poll_metrics_fn = poll_metrics  # type: ignore[attr-defined]

    def stop_run() -> None:
        if stop_event_box["ev"]:
            stop_event_box["ev"].set()
            append_log("[控制] 已发送停止信号，等待当前步骤安全退出…")

    def drain_queue() -> None:
        try:
            while True:
                kind, val = ui_queue.get_nowait()
                if kind == "log":
                    append_log(val)
                elif kind == "move":
                    fn = getattr(root, "_poll_metrics_fn", None)
                    if fn:
                        fn(val)
                elif kind == "done":
                    rep: RunReport = val
                    append_log(
                        f"=== 运行结束 | 完成 {rep.rounds_completed} 局 | 总接词 {len(rep.react_ms_list)} 手 | "
                        f"平均反应 {rep.avg_react_ms:.1f} ms | 最大反应 {rep.max_react_ms:.1f} ms ==="
                    )
                    btn_start.configure(state="normal")
                    btn_stop.configure(state="disabled")
                elif kind == "error":
                    append_log(f"[错误] {val}")
                    btn_start.configure(state="normal")
                    btn_stop.configure(state="disabled")
                    messagebox.showerror("运行出错", val)
        except queue.Empty:
            pass
        root.after(80, drain_queue)

    root.after(80, drain_queue)
    root.mainloop()


if __name__ == "__main__":
    launch_gui()
