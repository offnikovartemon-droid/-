#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Klaimer — менеджер занятия коротких адресов групп VK.
Нужно только: pip install requests   (tkinter идёт вместе с Python)
"""
import json
import math
import queue
import random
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
CONFIG = Path(__file__).with_name("klaimer_config.json")

# Ошибки, после которых продолжать бессмысленно (токен заморожен/невалиден и т.п.)
FATAL = {5, 7, 15, 17, 27, 28, 203}

# Палитра «blood»
BG = "#0b0708"
PANEL = "#140a0c"
CARD = "#1b0e11"
FIELD = "#0e0708"
EDGE = "#6e0b13"
BLOOD = "#b3121d"
BLOOD_L = "#e5383b"
TEXT = "#ecdcdc"
GREY = "#8c7b7d"
CON_BG = "#060304"
GREEN = "#3ddc84"
AMBER = "#ffb703"

IMG_B64 = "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"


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
                self.log("ok", "Telegram: уведомление отправлено")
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
                self.log("ok", f"#{n} УСПЕХ. Адрес «{c['vanity']}» занят ({ms:.0f} мс)")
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
                        self.log("err", f"#{n} ФАТАЛЬНО [{code}] {text} — токен/доступ недоступен, стоп")
                        self.send_tg(
                            "⚠️ <b>Klaimer остановлен</b>\n"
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
        self.status = "active"      # active | found | fatal | stopped | released
        self.detail = ""
        self.engine = None
        self.logs = deque(maxlen=3000)
        self.last_sent = 0
        self.last_t = time.monotonic()
        self.real_rps = 0.0


def flat_btn(parent, text, cmd, bg=CARD, fg=TEXT, size=9, padx=10, pady=3):
    return tk.Button(parent, text=text, command=cmd, bg=bg, fg=fg, activebackground=BLOOD,
                     activeforeground="#fff", relief="flat", bd=0, highlightthickness=1,
                     highlightbackground=EDGE, font=("Segoe UI", size, "bold"), padx=padx,
                     pady=pady, cursor="hand2", disabledforeground="#4a3b3d")


class TaskCard:
    """Карточка задачи во вкладке «Активные»."""

    def __init__(self, app, parent, task):
        self.app, self.task = app, task
        self.frame = tk.Frame(parent, bg=CARD, highlightbackground=EDGE, highlightthickness=2,
                              cursor="hand2")
        self.frame.pack(fill="x", padx=6, pady=4)

        top = tk.Frame(self.frame, bg=CARD)
        top.pack(fill="x", padx=10, pady=(8, 0))
        self.name_l = tk.Label(top, text=task.name, bg=CARD, fg=TEXT, font=("Segoe UI", 14, "bold"))
        self.name_l.pack(side="left")
        self.status_l = tk.Label(top, text="", bg=CARD, font=("Segoe UI", 12, "bold"))
        self.status_l.pack(side="left", padx=14)

        self.info_l = tk.Label(self.frame, text="", bg=CARD, fg=GREY, font=("Consolas", 9), anchor="w")
        self.info_l.pack(fill="x", padx=10, pady=(2, 0))

        bot = tk.Frame(self.frame, bg=CARD)
        bot.pack(fill="x", padx=10, pady=(4, 8))
        tk.Label(bot, text="RPS", bg=CARD, fg=GREY, font=("Segoe UI", 9, "bold")).pack(side="left")
        self.rps_l = tk.Label(bot, text=str(task.rps), width=4, bg=CARD, fg=BLOOD_L,
                              font=("Consolas", 11, "bold"))
        self.rps_l.pack(side="left")
        self.scale = tk.Scale(bot, from_=1, to=200, orient="horizontal", showvalue=False, length=150,
                              bg=CARD, troughcolor=FIELD, highlightthickness=0, bd=0,
                              activebackground=BLOOD_L, command=self._on_rps)
        self.scale.set(task.rps)
        self.scale.pack(side="left", padx=6)

        self.del_b = flat_btn(bot, "Удалить", self._delete)
        self.del_b.pack(side="right", padx=2)
        self.toggle_b = flat_btn(bot, "Стоп", self._toggle)
        self.toggle_b.pack(side="right", padx=2)
        self.minus_b = flat_btn(bot, "−  Снять", self._release, bg=BLOOD, fg="#fff", size=10)
        self.minus_b.pack(side="right", padx=2)

        for w in (self.frame, top, self.name_l, self.status_l, self.info_l, bot):
            w.bind("<Button-1>", lambda e: app.select(task))
        self.refresh()

    def _on_rps(self, v):
        self.task.rps = int(float(v))
        self.rps_l.config(text=str(self.task.rps))

    def _toggle(self):
        self.app.toggle_task(self.task)

    def _delete(self):
        self.app.delete_task(self.task)

    def _release(self):
        self.app.release_task(self.task)

    def set_selected(self, sel):
        self.frame.config(highlightbackground=BLOOD_L if sel else EDGE)

    def refresh(self):
        t = self.task
        e = t.engine
        txt, col = {
            "active": ("● Активно", BLOOD_L),
            "found": ("● Занят", GREEN),
            "fatal": ("● Ошибка", AMBER),
            "stopped": ("● Остановлено", GREY),
            "released": ("● Снят", GREY),
        }[t.status]
        self.status_l.config(text=txt, fg=col)
        sent = e.sent if e else 0
        errs = e.errors if e else 0
        info = (f"группа {t.cfg['group_id']}  |  запросов {sent}  |  ошибок {errs}  |  "
                f"~{t.real_rps:.1f} rps")
        if t.detail:
            info += f"  |  {t.detail}"
        self.info_l.config(text=info)
        self.toggle_b.config(text="Стоп" if t.status == "active" else "Старт",
                             state="disabled" if t.status == "found" else "normal")
        self.minus_b.config(state="normal" if t.status == "found" else "disabled")

    def destroy(self):
        self.frame.destroy()


# ============================================================ ПРИЛОЖЕНИЕ
class App:
    def __init__(self, root):
        self.root = root
        root.title("Klaimer")
        root.configure(bg=BG)
        sw, sh = root.winfo_screenwidth(), root.winfo_screenheight()
        w, h = min(1000, sw - 30), min(780, sh - 90)
        root.geometry(f"{w}x{h}+{max((sw - w) // 2, 0)}+{max((sh - h) // 2 - 20, 0)}")
        root.minsize(min(760, w), min(560, h))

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
        side = tk.Frame(self.root, bg=PANEL, width=216, highlightbackground=EDGE, highlightthickness=2)
        side.pack(side="left", fill="y", padx=(10, 0), pady=10)
        side.pack_propagate(False)

        try:
            self.img = tk.PhotoImage(data=IMG_B64)
            holder = tk.Frame(side, bg=BLOOD, padx=2, pady=2)
            holder.pack(pady=(14, 8))
            tk.Label(holder, image=self.img, bd=0, bg=BG).pack()
        except Exception:
            pass

        tk.Label(side, text="KLAIMER", font=("Segoe UI", 20, "bold"), bg=PANEL,
                 fg=BLOOD_L).pack(pady=(2, 10))

        self.nav_btns["new"] = self._nav(side, "Новый", lambda: self.show("new"))
        self.nav_btns["active"] = self._nav(side, "Активные (0)", lambda: self.show("active"))

        self.content = tk.Frame(self.root, bg=BG)
        self.content.pack(side="left", fill="both", expand=True)

        # шапка с кровавыми подтёками
        self.drip = tk.Canvas(self.content, height=40, bg=BG, highlightthickness=0)
        self.drip.pack(fill="x")
        self.drip.bind("<Configure>", self._draw_drips)

        body = tk.Frame(self.content, bg=BG)
        body.pack(fill="both", expand=True)
        self.pages["new"] = self._build_new(body)
        self.pages["active"] = self._build_active(body)

    def _draw_drips(self, e):
        c = self.drip
        c.delete("all")
        w = e.width
        c.create_rectangle(0, 0, w, 9, fill=BLOOD, outline=BLOOD)
        rnd = random.Random(7)
        x = 6
        while x < w:
            dw = rnd.choice((4, 5, 6, 8))
            dl = rnd.randint(8, 30)
            c.create_rectangle(x, 0, x + dw, dl, fill=BLOOD, outline=BLOOD)
            c.create_oval(x - 1, dl - dw // 2 - 1, x + dw + 1, dl + dw // 2 + 2, fill=BLOOD, outline=BLOOD)
            x += rnd.randint(14, 48)

    def _nav(self, parent, text, cmd):
        b = tk.Button(parent, text=text, command=cmd, anchor="w", relief="flat", bd=0, bg=PANEL,
                      fg=TEXT, activebackground=BLOOD, activeforeground="#fff",
                      font=("Segoe UI", 12, "bold"), padx=16, pady=10, cursor="hand2")
        b.pack(fill="x", padx=10, pady=3)
        return b

    def show(self, name):
        for p in self.pages.values():
            p.pack_forget()
        self.pages[name].pack(fill="both", expand=True)
        for k, b in self.nav_btns.items():
            b.config(bg=BLOOD if k == name else PANEL, fg="#fff" if k == name else TEXT)

    # ---------- вкладка «Новый» ----------
    def _build_new(self, parent):
        page = tk.Frame(parent, bg=BG)
        tk.Label(page, text="Новая цель", font=("Segoe UI", 18, "bold"), bg=BG,
                 fg=TEXT).pack(anchor="w", padx=18, pady=(4, 8))

        card = tk.Frame(page, bg=CARD, highlightbackground=EDGE, highlightthickness=2)
        card.pack(fill="x", padx=14, pady=4)
        card.columnconfigure(0, weight=1, uniform="c")
        card.columnconfigure(1, weight=1, uniform="c")

        self._field(card, 0, 0, 2, "VK токен", "token", show="•")
        self._field(card, 1, 0, 1, "ID группы", "group_id")
        self._field(card, 1, 1, 1, "Желаемый адрес", "vanity")
        self._field(card, 2, 0, 1, "Telegram бот-токен", "tg_token", show="•")
        self._field(card, 2, 1, 1, "Telegram chat id", "tg_chat")
        self._field(card, 3, 0, 2, "Прокси для Telegram (необязательно): user:pass@ip:port или ip:port:user:pass",
                    "tg_proxy")

        self.show_var = tk.BooleanVar(value=False)
        tk.Checkbutton(card, text="показать токены", variable=self.show_var, command=self._toggle_show,
                       bg=CARD, fg=GREY, activebackground=CARD, activeforeground=TEXT,
                       selectcolor=FIELD, font=("Segoe UI", 9)).grid(row=4, column=0, sticky="w",
                                                                    padx=10, pady=(0, 8))

        rp = tk.Frame(page, bg=CARD, highlightbackground=EDGE, highlightthickness=2)
        rp.pack(fill="x", padx=14, pady=8)
        tk.Label(rp, text="RPS", bg=CARD, fg=TEXT, font=("Segoe UI", 11, "bold")).pack(side="left", padx=12, pady=10)
        self.rps_label = tk.Label(rp, text="10", width=4, bg=FIELD, fg=BLOOD_L,
                                  font=("Consolas", 13, "bold"))
        self.rps_label.pack(side="right", padx=12)
        self.scale = tk.Scale(rp, from_=1, to=200, orient="horizontal", showvalue=False, bg=CARD,
                              troughcolor=FIELD, highlightthickness=0, bd=0,
                              activebackground=BLOOD_L, command=self._on_rps)
        self.scale.set(10)
        self.scale.pack(side="left", fill="x", expand=True, padx=6)

        bar = tk.Frame(page, bg=BG)
        bar.pack(fill="x", padx=14, pady=6)
        tk.Button(bar, text="ЗАПУСТИТЬ", command=self.start_new, bg=BLOOD, fg="#fff",
                  activebackground=BLOOD_L, activeforeground="#fff", relief="flat", bd=0,
                  font=("Segoe UI", 13, "bold"), padx=26, pady=9, cursor="hand2").pack(side="left")
        flat_btn(bar, "Тест Telegram", self.test_tg, size=10, padx=14, pady=9).pack(side="left", padx=10)

        self.toast_l = tk.Label(page, text="", bg=BG, fg=BLOOD_L, font=("Segoe UI", 11, "bold"),
                                wraplength=620, justify="left")
        self.toast_l.pack(anchor="w", padx=18, pady=10)
        return page

    def _field(self, parent, row, col, span, label, key, show=None):
        f = tk.Frame(parent, bg=CARD)
        f.grid(row=row, column=col, columnspan=span, sticky="ew", padx=10, pady=(8, 2))
        tk.Label(f, text=label, bg=CARD, fg=GREY, font=("Segoe UI", 9, "bold"),
                 anchor="w").pack(fill="x")
        v = tk.StringVar()
        e = tk.Entry(f, textvariable=v, show=show or "", relief="flat", bg=FIELD, fg=TEXT,
                     insertbackground=BLOOD_L, font=("Consolas", 11), highlightbackground=EDGE,
                     highlightcolor=BLOOD_L, highlightthickness=1)
        e.pack(fill="x", ipady=4, pady=(2, 0))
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
        tk.Label(page, text="Активные", font=("Segoe UI", 18, "bold"), bg=BG,
                 fg=TEXT).pack(anchor="w", padx=18, pady=(4, 6))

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

        self.empty_l = tk.Label(self.inner, text="Пока пусто.\nДобавь цель во вкладке «Новый».",
                                bg=BG, fg=GREY, font=("Segoe UI", 11))
        self.empty_l.pack(pady=40)

        self.log_title = tk.Label(page, text="Консоль  (кликни по карточке, чтобы выбрать цель)", bg=BG,
                                  fg=GREY, font=("Segoe UI", 10, "bold"), anchor="w")
        self.log_title.pack(fill="x", padx=16, pady=(8, 2))

        cf = tk.Frame(page, bg=EDGE, padx=2, pady=2)
        cf.pack(fill="both", expand=True, padx=14, pady=(0, 12))
        self.console = tk.Text(cf, bg=CON_BG, fg="#e8d6d6", font=("Consolas", 9), wrap="none",
                               borderwidth=0, insertbackground="#fff")
        sb = tk.Scrollbar(cf, command=self.console.yview)
        self.console.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.console.pack(fill="both", expand=True)
        self.console.tag_config("ok", foreground=GREEN, font=("Consolas", 9, "bold"))
        self.console.tag_config("err", foreground="#ff5c6c")
        self.console.tag_config("warn", foreground=AMBER)
        self.console.tag_config("info", foreground="#b9a3a6")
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
            self.log_title.config(text=f"Консоль: {task.name}")
        else:
            self.log_title.config(text="Консоль  (кликни по карточке, чтобы выбрать цель)")
        for tid, card in self.cards.items():
            card.set_selected(task is not None and tid == task.id)

    # ---------- задачи ----------
    def start_new(self):
        cfg = {k: self._get(k) for k in self.vars}
        if not cfg["token"] or not cfg["vanity"] or not cfg["group_id"]:
            messagebox.showwarning("Klaimer", "Заполни токен, ID группы и адрес.")
            return
        try:
            cfg["group_id"] = abs(int(cfg["group_id"]))
        except ValueError:
            messagebox.showwarning("Klaimer", "ID группы должен быть числом.")
            return
        for t in self.tasks:
            if (t.status == "active" and t.cfg["vanity"].lower() == cfg["vanity"].lower()
                    and t.cfg["group_id"] == cfg["group_id"]):
                messagebox.showinfo("Klaimer", f"«{cfg['vanity']}» для этой группы уже активно.")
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
        self.toast(f"{task.name} запущен.")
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
                                    f"RPS {task.rps}")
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
        elif task.status in ("stopped", "fatal", "released"):
            self._launch(task)
        self.cards[task.id].refresh()
        self._update_nav()

    def release_task(self, task):
        """Снять (очистить) короткий адрес у группы."""
        if task.status != "found":
            return
        if not messagebox.askyesno("Klaimer", f"Снять адрес «{task.cfg['vanity']}» с группы {task.cfg['group_id']}?"):
            return
        self.task_log(task, "info", "Снимаю адрес...")
        threading.Thread(target=self._release_worker, args=(task,), daemon=True).start()

    def _release_worker(self, task):
        c = task.cfg
        try:
            r = requests.post(
                VK_URL,
                data={"access_token": c["token"], "group_id": c["group_id"],
                      "screen_name": "", "v": VK_V},
                timeout=(5, 10),
            )
            data = r.json()
        except Exception as e:
            self.task_log(task, "err", f"Не удалось снять адрес: {type(e).__name__}: {str(e)[:90]}")
            return
        if data.get("response") == 1:
            self.task_log(task, "ok", f"Адрес «{c['vanity']}» снят с группы {c['group_id']}")
            task.status, task.detail = "released", ""
            self.root.after(0, lambda: (self.cards[task.id].refresh() if task.id in self.cards else None,
                                        self._update_nav()))
        else:
            err = data.get("error", {})
            self.task_log(task, "err",
                          f"Не удалось снять адрес [{err.get('error_code', '?')}] {err.get('error_msg', data)}")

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
        self.nav_btns["active"].config(text=f"Активные ({n})")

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
        eng.send_tg_async("Klaimer: тестовое сообщение")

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
