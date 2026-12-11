#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
✿ VK Sniper ✿  v2 — вкладки: «Поставить новый» и «Активные».
Можно запускать сколько угодно адресов параллельно.
Нужно только: pip install requests   (tkinter идёт вместе с Python)
"""
import json
import math
import queue
import threading
import time
import tkinter as tk
from collections import deque
from datetime import datetime
from pathlib import Path
from tkinter import messagebox

import requests
from requests.adapters import HTTPAdapter

VK_URL = "https://api.vk.com/method/groups.edit"
VK_V = "5.192"
CONFIG = Path(__file__).with_name("vk_sniper_config.json")

# Ошибки, после которых продолжать бессмысленно (токен заморожен/невалиден и т.п.)
FATAL = {5, 7, 15, 17, 27, 28, 203}

# Палитра
BG = "#fff0f6"
CARD = "#ffe3ee"
PINK = "#ff8fb8"
PINK_D = "#e6679a"
TEXT = "#6b3a52"
CON_BG = "#2a1a2e"
GREEN = "#1fa75f"
RED = "#d93b5a"
GREY = "#9a8a93"


def parse_proxy(s: str):
    s = (s or "").strip()
    if not s:
        return None
    if "://" not in s:
        parts = s.split(":")
        if len(parts) == 4:          # ip:port:user:pass
            ip, port, user, pw = parts
            s = f"http://{user}:{pw}@{ip}:{port}"
        else:
            s = f"http://{s}"
    return {"http": s, "https": s}


# ============================================================ ДВИЖОК
class Engine:
    """Многопоточный отправитель запросов с ограничением RPS (одна цель)."""

    def __init__(self, cfg, log, get_rps, on_finish):
        self.cfg = cfg
        self.log = log
        self.get_rps = get_rps
        self.on_finish = on_finish
        self.stop = threading.Event()
        self.lock = threading.Lock()
        self.next_slot = 0.0
        self.pause_until = 0.0
        self.sent = 0
        self.errors = 0
        self.found = False
        self.workers = []
        self.tg_proxy = parse_proxy(cfg["tg_proxy"])

    # ---------- Telegram ----------
    def send_tg(self, text):
        tok, chat = self.cfg["tg_token"], self.cfg["tg_chat"]
        if not tok or not chat:
            return
        url = f"https://api.telegram.org/bot{tok}/sendMessage"
        for attempt in range(3):
            try:
                r = requests.post(
                    url,
                    json={"chat_id": chat, "text": text, "parse_mode": "HTML"},
                    proxies=self.tg_proxy,
                    timeout=15,
                )
                r.raise_for_status()
                self.log("ok", "Telegram: уведомление отправлено ♡")
                return
            except Exception as e:
                self.log("warn", f"Telegram (попытка {attempt + 1}/3): {e}")
                time.sleep(1.5)

    def send_tg_async(self, text):
        threading.Thread(target=self.send_tg, args=(text,), daemon=True).start()

    # ---------- управление ----------
    def start(self):
        self.ensure_workers()

    def ensure_workers(self):
        if self.stop.is_set():
            return
        need = min(64, max(2, math.ceil(self.get_rps() * 0.5) + 1))
        while len(self.workers) < need:
            t = threading.Thread(target=self._worker, daemon=True)
            self.workers.append(t)
            t.start()

    def halt(self):
        self.stop.set()

    # ---------- рабочий поток ----------
    def _slot(self):
        """Ждём своей очереди по RPS. False — пора выходить."""
        while not self.stop.is_set():
            with self.lock:
                rps = max(1, self.get_rps())
                now = time.monotonic()
                t = max(self.next_slot, self.pause_until)
                if now >= t:
                    self.next_slot = max(t, now - 0.05) + 1.0 / rps
                    return True
                wait = t - now
            self.stop.wait(min(wait, 0.02))
        return False

    def _worker(self):
        c = self.cfg
        session = requests.Session()
        session.mount("https://", HTTPAdapter(pool_connections=4, pool_maxsize=4, max_retries=0))
        session.headers.update({"Connection": "keep-alive"})
        net_fail = 0

        while self._slot():
            with self.lock:
                self.sent += 1
                n = self.sent
            t0 = time.perf_counter()
            try:
                r = session.post(
                    VK_URL,
                    data={
                        "access_token": c["token"],
                        "group_id": c["group_id"],
                        "screen_name": c["vanity"],
                        "v": VK_V,
                    },
                    timeout=(3, 6),
                )
                data = r.json()
                net_fail = 0
            except Exception as e:
                with self.lock:
                    self.errors += 1
                net_fail += 1
                self.log("err", f"#{n} сеть/ответ: {type(e).__name__}: {str(e)[:90]}")
                self.stop.wait(min(0.2 * net_fail, 2.0))
                continue

            ms = (time.perf_counter() - t0) * 1000

            if data.get("response") == 1:
                with self.lock:
                    if self.found:
                        return
                    self.found = True
                self.stop.set()
                self.log("ok", f"#{n} ✿✿✿ УСПЕХ! Адрес «{c['vanity']}» занят! ({ms:.0f} мс)")
                self.send_tg(
                    "✅ <b>Successfully</b>\n\n"
                    f"Занятый ID: <code>{c['group_id']}</code>\n"
                    f"Screen name: <code>{c['vanity']}</code>\n"
                    f"Время: {datetime.now():%Y-%m-%d %H:%M:%S}\n"
                    f"Запросов: {n}"
                )
                self.on_finish("found", "")
                return

            err = data.get("error")
            if err:
                code = err.get("error_code", 0)
                text = err.get("error_msg", "unknown")
                with self.lock:
                    self.errors += 1
                if code in FATAL:
                    with self.lock:
                        first = not self.stop.is_set()
                        self.stop.set()
                    if first:
                        self.log("err", f"#{n} ФАТАЛЬНО [{code}] {text} — токен/доступ недоступен, стоп.")
                        self.send_tg(
                            "⚠️ <b>VK Sniper остановлен</b>\n"
                            f"Адрес: <code>{c['vanity']}</code>\n"
                            f"Ошибка [{code}]: {text}\n"
                            f"Запросов: {n}"
                        )
                        self.on_finish("fatal", f"[{code}] {text}")
                    return
                if code == 6:      # слишком часто
                    self.pause_until = time.monotonic() + 0.35
                    self.log("warn", f"#{n} [6] лимит запросов VK, короткая пауза ({ms:.0f} мс)")
                elif code == 9:    # flood control
                    self.pause_until = time.monotonic() + 2.0
                    self.log("warn", f"#{n} [9] flood control, пауза 2с")
                elif code == 14:   # captcha
                    self.pause_until = time.monotonic() + 5.0
                    self.log("warn", f"#{n} [14] капча, пауза 5с (реши её вручную в VK)")
                else:
                    self.log("info", f"#{n} [{code}] {text[:80]} ({ms:.0f} мс)")
            else:
                self.log("warn", f"#{n} странный ответ: {str(data)[:100]}")


# ============================================================ ЗАДАЧА
class Task:
    _next_id = 1

    def __init__(self, cfg, rps):
        self.id = Task._next_id
        Task._next_id += 1
        self.cfg = cfg
        self.rps = rps
        self.name = cfg["vanity"][:1].upper() + cfg["vanity"][1:]
        self.status = "active"      # active | found | fatal | stopped
        self.detail = ""
        self.engine = None
        self.logs = deque(maxlen=3000)
        self.last_sent = 0
        self.last_t = time.monotonic()
        self.real_rps = 0.0


class TaskCard:
    """Карточка задачи во вкладке «Активные»."""

    def __init__(self, app, parent, task):
        self.app, self.task = app, task
        self.frame = tk.Frame(parent, bg="#fff", highlightbackground=PINK, highlightthickness=2,
                              cursor="hand2")
        self.frame.pack(fill="x", padx=6, pady=4)

        top = tk.Frame(self.frame, bg="#fff")
        top.pack(fill="x", padx=8, pady=(6, 0))
        self.name_l = tk.Label(top, text=task.name, bg="#fff", fg=TEXT, font=("Segoe UI", 13, "bold"))
        self.name_l.pack(side="left")
        self.status_l = tk.Label(top, text="", bg="#fff", font=("Segoe UI", 12, "bold"))
        self.status_l.pack(side="left", padx=12)

        self.info_l = tk.Label(self.frame, text="", bg="#fff", fg=TEXT, font=("Consolas", 9), anchor="w")
        self.info_l.pack(fill="x", padx=8)

        bot = tk.Frame(self.frame, bg="#fff")
        bot.pack(fill="x", padx=8, pady=(0, 6))
        tk.Label(bot, text="RPS", bg="#fff", fg=TEXT, font=("Segoe UI", 9, "bold")).pack(side="left")
        self.rps_l = tk.Label(bot, text=str(task.rps), width=4, bg="#fff", fg=PINK_D,
                              font=("Consolas", 11, "bold"))
        self.rps_l.pack(side="left")
        self.scale = tk.Scale(bot, from_=1, to=200, orient="horizontal", showvalue=False, length=170,
                              bg="#fff", troughcolor=CARD, highlightthickness=0,
                              activebackground=PINK_D, command=self._on_rps)
        self.scale.set(task.rps)
        self.scale.pack(side="left", padx=6)

        self.del_b = self._btn(bot, "🗑", self._delete)
        self.del_b.pack(side="right", padx=2)
        self.toggle_b = self._btn(bot, "■ Стоп", self._toggle)
        self.toggle_b.pack(side="right", padx=2)

        for w in (self.frame, top, self.name_l, self.status_l, self.info_l, bot):
            w.bind("<Button-1>", lambda e: app.select(task))
        self.refresh()

    def _btn(self, parent, text, cmd):
        return tk.Button(parent, text=text, command=cmd, bg=CARD, fg=PINK_D, relief="flat",
                         font=("Segoe UI", 9, "bold"), padx=8, cursor="hand2")

    def _on_rps(self, v):
        self.task.rps = int(float(v))
        self.rps_l.config(text=str(self.task.rps))

    def _toggle(self):
        self.app.toggle_task(self.task)

    def _delete(self):
        self.app.delete_task(self.task)

    def set_selected(self, sel):
        self.frame.config(highlightbackground=PINK_D if sel else PINK,
                          highlightthickness=3 if sel else 2)

    def refresh(self):
        t = self.task
        e = t.engine
        txt, col = {
            "active": ("Активно", GREEN),
            "found": ("Занят ✅", PINK_D),
            "fatal": ("Ошибка ⛔", RED),
            "stopped": ("Остановлено", GREY),
        }[t.status]
        self.status_l.config(text=txt, fg=col)
        sent = e.sent if e else 0
        errs = e.errors if e else 0
        info = (f"группа {t.cfg['group_id']} | запросов {sent} | ошибок {errs} | "
                f"~{t.real_rps:.1f} rps")
        if t.detail:
            info += f" | {t.detail}"
        self.info_l.config(text=info)
        self.toggle_b.config(text="■ Стоп" if t.status == "active" else "▶ Старт",
                             state="disabled" if t.status == "found" else "normal")

    def destroy(self):
        self.frame.destroy()


# ============================================================ ПРИЛОЖЕНИЕ
class App:
    def __init__(self, root):
        self.root = root
        root.title("✿ VK Sniper ✿")
        root.configure(bg=BG)
        root.geometry("1000x780")
        root.minsize(860, 640)

        self.q = queue.Queue()
        self.tasks = []
        self.cards = {}
        self.selected = None
        self.rps = 10
        self.vars = {}
        self.pages = {}
        self.nav_btns = {}

        self._build()
        self._load()
        self.show("new")
        root.protocol("WM_DELETE_WINDOW", self._close)
        root.after(40, self._pump)
        root.after(500, self._tick)

    # ---------- каркас ----------
    def _build(self):
        side = tk.Frame(self.root, bg=CARD, width=200, highlightbackground=PINK, highlightthickness=2)
        side.pack(side="left", fill="y", padx=(10, 0), pady=10)
        side.pack_propagate(False)
        tk.Label(side, text="✿ VK Sniper ✿", font=("Segoe UI", 15, "bold"), bg=CARD,
                 fg=PINK_D).pack(pady=(16, 2))
        tk.Label(side, text="(≧◡≦) ♡", font=("Segoe UI", 11), bg=CARD, fg=TEXT).pack(pady=(0, 14))

        self.nav_btns["new"] = self._nav(side, "➕  Поставить новый", lambda: self.show("new"))
        self.nav_btns["active"] = self._nav(side, "🌸  Активные (0)", lambda: self.show("active"))

        tk.Label(side, text="･ﾟ✧ ٩(◕‿◕｡)۶ ✧ﾟ･\nловим адреса\nвместе ♡", bg=CARD, fg=TEXT,
                 font=("Segoe UI", 10)).pack(side="bottom", pady=16)

        self.content = tk.Frame(self.root, bg=BG)
        self.content.pack(side="left", fill="both", expand=True)
        self.pages["new"] = self._build_new(self.content)
        self.pages["active"] = self._build_active(self.content)

    def _nav(self, parent, text, cmd):
        b = tk.Button(parent, text=text, command=cmd, anchor="w", relief="flat", bg=CARD, fg=TEXT,
                      activebackground=PINK, activeforeground="white", font=("Segoe UI", 11, "bold"),
                      padx=14, pady=10, cursor="hand2")
        b.pack(fill="x", padx=8, pady=3)
        return b

    def show(self, name):
        for k, p in self.pages.items():
            p.pack_forget()
        self.pages[name].pack(fill="both", expand=True)
        for k, b in self.nav_btns.items():
            b.config(bg=PINK if k == name else CARD, fg="white" if k == name else TEXT)

    # ---------- вкладка «Поставить новый» ----------
    def _build_new(self, parent):
        page = tk.Frame(parent, bg=BG)
        tk.Label(page, text="➕ Новая цель", font=("Segoe UI", 18, "bold"), bg=BG,
                 fg=PINK_D).pack(pady=(14, 0))
        tk.Label(page, text="жми «Запустить» сколько хочешь раз — каждая цель появится в «Активных»",
                 font=("Segoe UI", 10), bg=BG, fg=TEXT).pack(pady=(0, 10))

        card = tk.Frame(page, bg=CARD, highlightbackground=PINK, highlightthickness=2)
        card.pack(fill="x", padx=14, pady=4)
        self._field(card, 0, "🔑 VK токен", "token", show="•")
        self._field(card, 1, "🌸 ID группы", "group_id")
        self._field(card, 2, "💌 Желаемый адрес", "vanity")
        self._field(card, 3, "🤖 Telegram бот-токен", "tg_token", show="•")
        self._field(card, 4, "💬 Telegram chat id", "tg_chat")
        self._field(card, 5, "🛡 Прокси для TG (необяз.)", "tg_proxy")
        card.columnconfigure(1, weight=1)

        self.show_var = tk.BooleanVar(value=False)
        tk.Checkbutton(card, text="показать токены", variable=self.show_var, command=self._toggle_show,
                       bg=CARD, fg=TEXT, activebackground=CARD, selectcolor="#fff",
                       font=("Segoe UI", 9)).grid(row=6, column=1, sticky="w", padx=8)
        tk.Label(card, text="прокси: user:pass@ip:port  или  ip:port:user:pass", bg=CARD, fg=GREY,
                 font=("Segoe UI", 8)).grid(row=7, column=1, sticky="w", padx=10, pady=(0, 6))

        rp = tk.Frame(page, bg=CARD, highlightbackground=PINK, highlightthickness=2)
        rp.pack(fill="x", padx=14, pady=8)
        tk.Label(rp, text="⚡ RPS для новой цели:", bg=CARD, fg=TEXT,
                 font=("Segoe UI", 10, "bold")).pack(side="left", padx=10, pady=8)
        self.rps_label = tk.Label(rp, text="10", width=4, bg="#fff", fg=PINK_D,
                                  font=("Consolas", 13, "bold"))
        self.rps_label.pack(side="right", padx=10)
        self.scale = tk.Scale(rp, from_=1, to=200, orient="horizontal", showvalue=False, bg=CARD,
                              troughcolor="#fff", highlightthickness=0, activebackground=PINK_D,
                              command=self._on_rps)
        self.scale.set(10)
        self.scale.pack(side="left", fill="x", expand=True, padx=6)

        bar = tk.Frame(page, bg=BG)
        bar.pack(fill="x", padx=14, pady=6)
        tk.Button(bar, text="▶ ЗАПУСТИТЬ", command=self.start_new, bg=PINK, fg="white",
                  activebackground=PINK_D, activeforeground="white", relief="flat",
                  font=("Segoe UI", 13, "bold"), padx=22, pady=8, cursor="hand2").pack(side="left")
        tk.Button(bar, text="📨 Тест Telegram", command=self.test_tg, bg="#fff", fg=PINK_D,
                  relief="flat", font=("Segoe UI", 10), padx=12, pady=8,
                  cursor="hand2").pack(side="left", padx=10)

        self.toast_l = tk.Label(page, text="", bg=BG, fg=PINK_D, font=("Segoe UI", 11, "bold"))
        self.toast_l.pack(pady=10)
        return page

    def _field(self, parent, row, label, key, show=None):
        tk.Label(parent, text=label, bg=CARD, fg=TEXT, font=("Segoe UI", 10, "bold"),
                 anchor="w").grid(row=row, column=0, sticky="w", padx=10, pady=5)
        v = tk.StringVar()
        e = tk.Entry(parent, textvariable=v, show=show or "", relief="flat", bg="#fff", fg=TEXT,
                     font=("Consolas", 10), highlightbackground=PINK, highlightthickness=1)
        e.grid(row=row, column=1, sticky="ew", padx=10, pady=5, ipady=3)
        e._masked = bool(show)
        self.vars[key] = (v, e)

    def _toggle_show(self):
        for _, e in self.vars.values():
            if e._masked:
                e.config(show="" if self.show_var.get() else "•")

    def _on_rps(self, val):
        self.rps = int(float(val))
        self.rps_label.config(text=str(self.rps))

    def toast(self, text):
        self.toast_l.config(text=text)

    # ---------- вкладка «Активные» ----------
    def _build_active(self, parent):
        page = tk.Frame(parent, bg=BG)
        tk.Label(page, text="🌸 Активные цели", font=("Segoe UI", 18, "bold"), bg=BG,
                 fg=PINK_D).pack(pady=(14, 6))

        holder = tk.Frame(page, bg=BG, height=290)
        holder.pack(fill="x", padx=14)
        holder.pack_propagate(False)
        self.canvas = tk.Canvas(holder, bg=BG, highlightthickness=0)
        vsb = tk.Scrollbar(holder, command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=vsb.set)
        vsb.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)
        self.inner = tk.Frame(self.canvas, bg=BG)
        win = self.canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self.inner.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfig(win, width=e.width))
        self.canvas.bind("<Enter>", lambda e: self.canvas.bind_all(
            "<MouseWheel>", lambda ev: self.canvas.yview_scroll(int(-ev.delta / 120), "units")))
        self.canvas.bind("<Leave>", lambda e: self.canvas.unbind_all("<MouseWheel>"))

        self.empty_l = tk.Label(self.inner, text="Пока пусто ♡\nдобавь первую цель во вкладке «Поставить новый»",
                                bg=BG, fg=TEXT, font=("Segoe UI", 11))
        self.empty_l.pack(pady=40)

        self.log_title = tk.Label(page, text="📜 Консоль (выбери цель кликом по карточке)", bg=BG,
                                  fg=TEXT, font=("Segoe UI", 10, "bold"), anchor="w")
        self.log_title.pack(fill="x", padx=16, pady=(8, 2))

        cf = tk.Frame(page, bg=PINK, padx=2, pady=2)
        cf.pack(fill="both", expand=True, padx=14, pady=(0, 12))
        self.console = tk.Text(cf, bg=CON_BG, fg="#f5e1ef", font=("Consolas", 9), wrap="none",
                               borderwidth=0, insertbackground="#fff")
        sb = tk.Scrollbar(cf, command=self.console.yview)
        self.console.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.console.pack(fill="both", expand=True)
        self.console.tag_config("ok", foreground="#7dffb0", font=("Consolas", 9, "bold"))
        self.console.tag_config("err", foreground="#ff6b8b")
        self.console.tag_config("warn", foreground="#ffd36b")
        self.console.tag_config("info", foreground="#cdb4ff")
        return page

    # ---------- конфиг ----------
    def _get(self, key):
        return self.vars[key][0].get().strip()

    def _load(self):
        try:
            d = json.loads(CONFIG.read_text(encoding="utf-8"))
            for k, (v, _) in self.vars.items():
                v.set(d.get(k, ""))
            self.scale.set(d.get("rps", 10))
        except Exception:
            pass

    def _save(self):
        try:
            d = {k: v.get().strip() for k, (v, _) in self.vars.items()}
            d["vanity"] = ""
            d["rps"] = self.rps
            CONFIG.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception:
            pass

    # ---------- логи ----------
    def task_log(self, task, tag, text):
        line = f"[{datetime.now():%H:%M:%S.%f}"[:-3] + f"] {text}\n"
        task.logs.append((tag, line))
        if task is self.selected:
            self.q.put((tag, line))

    def _pump(self):
        """Пачками выводим логи выбранной цели, чтобы окно не лагало."""
        items = []
        try:
            while len(items) < 300:
                items.append(self.q.get_nowait())
        except queue.Empty:
            pass
        if items:
            at_bottom = self.console.yview()[1] > 0.98
            for tag, line in items:
                self.console.insert("end", line, tag)
            lines = int(self.console.index("end-1c").split(".")[0])
            if lines > 3000:
                self.console.delete("1.0", f"{lines - 2500}.0")
            if at_bottom:
                self.console.see("end")
        self.root.after(40, self._pump)

    def select(self, task):
        self.selected = task
        while True:                      # сбросить очередь от прошлой цели
            try:
                self.q.get_nowait()
            except queue.Empty:
                break
        self.console.delete("1.0", "end")
        if task:
            for tag, line in list(task.logs)[-1500:]:
                self.console.insert("end", line, tag)
            self.console.see("end")
            self.log_title.config(text=f"📜 Консоль: {task.name}")
        else:
            self.log_title.config(text="📜 Консоль (выбери цель кликом по карточке)")
        for tid, card in self.cards.items():
            card.set_selected(task is not None and tid == task.id)

    # ---------- задачи ----------
    def start_new(self):
        cfg = {k: self._get(k) for k in self.vars}
        if not cfg["token"] or not cfg["vanity"] or not cfg["group_id"]:
            messagebox.showwarning("Ой!", "Заполни токен, ID группы и адрес ♡")
            return
        try:
            cfg["group_id"] = abs(int(cfg["group_id"]))
        except ValueError:
            messagebox.showwarning("Ой!", "ID группы должен быть числом ♡")
            return
        for t in self.tasks:
            if (t.status == "active" and t.cfg["vanity"].lower() == cfg["vanity"].lower()
                    and t.cfg["group_id"] == cfg["group_id"]):
                messagebox.showinfo("Уже ловим", f"«{cfg['vanity']}» для этой группы уже активно ♡")
                return

        task = Task(cfg, self.rps)
        self.tasks.append(task)
        self._launch(task)
        self.empty_l.pack_forget()
        self.cards[task.id] = TaskCard(self, self.inner, task)
        self.select(task)
        self._save()
        self.vars["vanity"][0].set("")            # готово к следующему адресу
        self.vars["vanity"][1].focus_set()
        self.toast(f"✿ {task.name} запущен! Вставляй следующий ♡")
        self._update_nav()

    def _launch(self, task):
        task.status, task.detail = "active", ""
        task.last_sent, task.last_t = 0, time.monotonic()
        task.engine = Engine(
            task.cfg,
            lambda tag, text, t=task: self.task_log(t, tag, text),
            lambda t=task: t.rps,
            lambda why, detail, t=task: self.root.after(0, self._finished, t, why, detail),
        )
        self.task_log(task, "info", f"Старт: «{task.cfg['vanity']}», группа {task.cfg['group_id']}, "
                                    f"RPS {task.rps} — работаю бесконечно, пока не займу ✧")
        task.engine.start()

    def _finished(self, task, why, detail):
        task.status = "found" if why == "found" else "fatal"
        task.detail = detail
        if task.id in self.cards:
            self.cards[task.id].refresh()
        self._update_nav()

    def toggle_task(self, task):
        if task.status == "active":
            task.engine.halt()
            task.status = "stopped"
            self.task_log(task, "warn", "Остановлено вручную")
        elif task.status in ("stopped", "fatal"):
            self._launch(task)
        self.cards[task.id].refresh()
        self._update_nav()

    def delete_task(self, task):
        if task.engine:
            task.engine.halt()
        self.tasks.remove(task)
        card = self.cards.pop(task.id, None)
        if card:
            card.destroy()
        if self.selected is task:
            self.select(self.tasks[-1] if self.tasks else None)
        if not self.tasks:
            self.empty_l.pack(pady=40)
        self._update_nav()

    def _update_nav(self):
        n = sum(1 for t in self.tasks if t.status == "active")
        self.nav_btns["active"].config(text=f"🌸  Активные ({n})")

    def _tick(self):
        now = time.monotonic()
        for t in self.tasks:
            e = t.engine
            if e is None:
                continue
            if t.status == "active":
                e.ensure_workers()
            d = e.sent - t.last_sent
            t.real_rps = d / max(now - t.last_t, 0.001) if t.status == "active" else 0.0
            t.last_sent, t.last_t = e.sent, now
            card = self.cards.get(t.id)
            if card:
                card.refresh()
        self.root.after(500, self._tick)

    # ---------- Telegram тест ----------
    def test_tg(self):
        cfg = {k: self._get(k) for k in self.vars}
        eng = Engine(cfg, lambda tag, text: self.root.after(0, self.toast, text),
                     lambda: 1, lambda *a: None)
        eng.send_tg_async("🌸 VK Sniper: тестовое сообщение, всё работает!")

    def _close(self):
        for t in self.tasks:
            if t.engine:
                t.engine.halt()
        self._save()
        self.root.destroy()


if __name__ == "__main__":
    root = tk.Tk()
    App(root)
    root.mainloop()
