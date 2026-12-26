# PDF Lite - aligera PDFs.
# Copyright (C) 2026 Miguel González Oreiro
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Interfaz gráfica para aligerar PDFs (Windows / Linux / macOS)."""
import os
import queue
import re
import sys
import threading
import tkinter as tk
import tkinter.font as tkfont
import webbrowser
from tkinter import filedialog, messagebox, simpledialog, ttk

import compressor
import i18n
import settings
import updater
from _version import __version__ as VERSION
from i18n import REPO_URL, t

try:  # arrastrar y soltar (opcional)
    from tkinterdnd2 import DND_FILES, TkinterDnD
    _Base = TkinterDnD.Tk
    HAS_DND = True
except Exception:  # noqa: BLE001
    _Base = tk.Tk
    HAS_DND = False

try:  # tema moderno (opcional)
    import sv_ttk
except Exception:  # noqa: BLE001
    sv_ttk = None
try:
    import darkdetect
except Exception:  # noqa: BLE001
    darkdetect = None

LEVELS = compressor.ORDER           # low, medium, high, extreme
OK_COLOR, ERR_COLOR, WARN_COLOR = "#2e9e5b", "#d9534f", "#d98e04"


def _ver(module: str, attr: str = "__version__") -> str:
    try:
        return str(getattr(__import__(module), attr))
    except Exception:  # noqa: BLE001
        return "?"


def about_text() -> str:
    return t("about_text", version=VERSION, repo=REPO_URL, pymupdf=_ver("pymupdf"),
             dnd=_ver("tkinterdnd2"), svttk=_ver("sv_ttk"), dd=_ver("darkdetect"))


def resource(*parts: str) -> str:
    """Ruta a un recurso, tanto desde el código como dentro del ejecutable."""
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, *parts)


def fmt(n: float) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.1f} {unit}" if unit != "B" else f"{int(n)} B"
        n /= 1024


def collect_pdfs(paths) -> list[str]:
    """Expande carpetas (recursivo) y filtra solo PDFs existentes, sin duplicados."""
    out: list[str] = []
    for p in paths:
        if os.path.isdir(p):
            for root, dirs, names in os.walk(p):
                dirs.sort()
                out += [os.path.join(root, n) for n in sorted(names)]
        else:
            out.append(p)
    seen, res = set(), []
    for p in out:
        if p.lower().endswith(".pdf") and os.path.isfile(p) and p not in seen:
            seen.add(p)
            res.append(p)
    return res


class App(_Base):
    def __init__(self, paths=()):
        super().__init__()
        self.cfg = settings.load()
        i18n.set_lang(self.cfg["lang"] or i18n.detect_lang())
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        w, h = min(840, sw - 40), min(660, sh - 130)      # deja sitio a la barra de tareas
        self.geometry(f"{w}x{h}+{(sw - w) // 2}+{max(10, (sh - h) // 2 - 30)}")
        self.minsize(min(780, w), min(600, h))
        try:
            self._icon = tk.PhotoImage(file=resource("assets", "icon.png"))
            self.iconphoto(True, self._icon)
            self._logo = self._icon.subsample(16, 16)    # 1024 px -> 64 px
        except Exception:  # noqa: BLE001
            self._logo = None

        self.files: list[str] = []
        self.rows: dict[str, tuple] = {}        # ruta -> (valores, etiqueta)
        self.passwords: dict[str, str] = {}
        self.q: queue.Queue = queue.Queue()
        self.cancel_ev = threading.Event()
        self.busy = False

        c = self.cfg
        self.v_preset = tk.StringVar(value=c["preset"] if c["preset"] in (*LEVELS, "target") else "medium")
        self.v_target = tk.StringVar(value=str(c["target_mb"]))
        self.v_outdir = tk.StringVar(value=c["outdir"])
        self.v_strip = tk.BooleanVar(value=c["strip_meta"])
        self.v_replace = tk.BooleanVar(value=c["replace"])
        self.v_theme = tk.StringVar(value=c["theme"])
        self.v_lang = tk.StringVar(value=i18n.lang())

        self._apply_theme()
        self._build()
        self.bind("<F1>", lambda e: self.help())
        self.protocol("WM_DELETE_WINDOW", self._close)
        self.after(100, self._poll)
        self.after(1500, lambda: self.check_updates(silent=True))
        if paths:
            self.add_paths(paths)

    # --- tema y construcción ----------------------------------------------
    def _apply_theme(self):
        name = self.v_theme.get()
        if name == "auto":
            try:
                name = (darkdetect.theme() or "Light").lower() if darkdetect else "light"
            except Exception:  # noqa: BLE001
                name = "light"
        self.dark = name == "dark"
        if sv_ttk:
            try:
                sv_ttk.set_theme(name)
            except Exception:  # noqa: BLE001
                pass
        style = ttk.Style(self)
        style.configure("Treeview", rowheight=30)
        base = tkfont.nametofont("TkDefaultFont")
        self.f_title = base.copy()
        self.f_title.configure(size=base.cget("size") + 8, weight="bold")
        self.f_big = base.copy()
        self.f_big.configure(size=base.cget("size") + 3, weight="bold")
        self.f_small = base.copy()
        self.f_small.configure(size=max(base.cget("size") - 1, 8))

    def _build(self):
        self.title(t("app_title"))
        self.dnd_widgets = [self]
        pad = {"padx": 18}

        # Cabecera
        head = ttk.Frame(self)
        head.pack(fill="x", padx=18, pady=(16, 8))
        if self._logo:
            ttk.Label(head, image=self._logo).pack(side="left", padx=(0, 12))
        titles = ttk.Frame(head)
        titles.pack(side="left")
        ttk.Label(titles, text="PDF Lite", font=self.f_title).pack(anchor="w")
        ttk.Label(titles, text=t("tagline"), font=self.f_small).pack(anchor="w")
        mb = ttk.Menubutton(head, text="☰  " + t("menu"))
        mb.pack(side="right")
        mb.configure(menu=self._menu(mb))

        # Barra de acciones
        bar = ttk.Frame(self)
        bar.pack(fill="x", pady=(0, 8), **pad)
        ttk.Button(bar, text=t("add"), style="Accent.TButton", command=self.add).pack(side="left")
        ttk.Button(bar, text=t("remove"), command=self.remove).pack(side="left", padx=8)
        ttk.Button(bar, text=t("clear"), command=self.clear).pack(side="left")

        # Lista + zona de soltar
        box = ttk.Frame(self)
        box.pack(fill="both", expand=True, **pad)
        cols = ("file", "before", "after", "saving")
        self.tree = ttk.Treeview(box, columns=cols, show="headings", selectmode="extended")
        for c, key, w, anchor in (("file", "col_file", 360, "w"), ("before", "col_before", 90, "e"),
                                  ("after", "col_after", 90, "e"), ("saving", "col_saving", 110, "e")):
            self.tree.heading(c, text=t(key))
            self.tree.column(c, width=w, anchor=anchor, stretch=(c == "file"))
        sb = ttk.Scrollbar(box, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.tree.pack(side="left", fill="both", expand=True)
        self.tree.tag_configure("ok", foreground=OK_COLOR)
        self.tree.tag_configure("err", foreground=ERR_COLOR)
        self.tree.tag_configure("warn", foreground=WARN_COLOR)
        self.hint = ttk.Frame(box)
        ttk.Label(self.hint, text="⇩", font=self.f_title).pack()
        ttk.Label(self.hint, text=t("drop_hint"), font=self.f_big).pack(pady=(2, 0))
        ttk.Label(self.hint, text=t("drop_sub"), font=self.f_small).pack()
        for w in (self.hint, *self.hint.winfo_children()):
            w.bind("<Button-1>", lambda e: self.add())
            w.configure(cursor="hand2") if isinstance(w, tk.Widget) else None
        self.dnd_widgets += [self.tree, self.hint, *self.hint.winfo_children()]

        # Opciones
        opts = ttk.LabelFrame(self, text=t("level_title"), padding=12)
        opts.pack(fill="x", padx=18, pady=(10, 6))
        for i, lv in enumerate(LEVELS):
            ttk.Radiobutton(opts, text=t("level_" + lv), value=lv, variable=self.v_preset
                            ).grid(row=0, column=i, sticky="w", padx=(0, 16), pady=3)
        trow = ttk.Frame(opts)
        trow.grid(row=1, column=0, columnspan=4, sticky="w", pady=3)
        ttk.Radiobutton(trow, text=t("level_target"), value="target", variable=self.v_preset
                        ).pack(side="left")
        ttk.Spinbox(trow, from_=0.1, to=10000, increment=0.5, width=7, textvariable=self.v_target
                    ).pack(side="left", padx=8)
        ttk.Label(trow, text=t("target_unit")).pack(side="left")
        ttk.Separator(opts).grid(row=2, column=0, columnspan=4, sticky="ew", pady=8)
        ttk.Checkbutton(opts, text=t("opt_strip"), variable=self.v_strip
                        ).grid(row=3, column=0, columnspan=2, sticky="w")
        ttk.Checkbutton(opts, text=t("opt_replace"), variable=self.v_replace
                        ).grid(row=3, column=2, columnspan=2, sticky="w")
        orow = ttk.Frame(opts)
        orow.grid(row=4, column=0, columnspan=4, sticky="ew", pady=(8, 0))
        ttk.Label(orow, text=t("save_in") + " (" + t("save_in_hint") + ")").pack(side="left")
        ttk.Entry(orow, textvariable=self.v_outdir).pack(side="left", fill="x", expand=True, padx=8)
        ttk.Button(orow, text="…", width=3, command=self.pick_dir).pack(side="left")
        for col in range(4):
            opts.columnconfigure(col, weight=1)

        # Acción
        act = ttk.Frame(self)
        act.pack(fill="x", pady=(6, 4), **pad)
        self.bar = ttk.Progressbar(act, mode="determinate")
        self.bar.pack(side="left", fill="x", expand=True)
        self.btn_est = ttk.Button(act, text=t("btn_estimate"), command=self.estimate)
        self.btn_est.pack(side="left", padx=(12, 0))
        self.btn_cancel = ttk.Button(act, text=t("btn_cancel"), command=self.cancel)
        self.btn_cancel.pack(side="left", padx=(8, 0))
        self.btn = ttk.Button(act, text=t("btn_run"), style="Accent.TButton", command=self.run)
        self.btn.pack(side="left", padx=(8, 0))
        self.status = ttk.Label(self, font=self.f_small,
                                text=t("status_count", n=len(self.files)) if self.files else t("status_ready"))
        self.status.pack(fill="x", padx=18, pady=(0, 12))

        # La lista cede altura: lo de abajo se empaqueta primero y siempre queda visible.
        for w in (opts, act, self.status, box):
            w.pack_forget()
        self.status.pack(side="bottom", fill="x", padx=18, pady=(0, 12))
        act.pack(side="bottom", fill="x", pady=(6, 4), **pad)
        opts.pack(side="bottom", fill="x", padx=18, pady=(10, 6))
        box.pack(fill="both", expand=True, **pad)

        self._refresh_rows()
        self._set_busy(self.busy)
        if HAS_DND:
            for w in self.dnd_widgets:
                w.drop_target_register(DND_FILES)
                w.dnd_bind("<<Drop>>", self.on_drop)

    def _menu(self, parent) -> tk.Menu:
        m = tk.Menu(parent, tearoff=False)
        lm, tm = tk.Menu(m, tearoff=False), tk.Menu(m, tearoff=False)
        for code, name in i18n.LANGS.items():
            lm.add_radiobutton(label=name, value=code, variable=self.v_lang, command=self._change_lang)
        for code in ("auto", "light", "dark"):
            tm.add_radiobutton(label=t("theme_" + code), value=code, variable=self.v_theme,
                               command=self._change_theme)
        m.add_cascade(label=t("menu_language"), menu=lm)
        m.add_cascade(label=t("menu_theme"), menu=tm)
        m.add_separator()
        m.add_command(label=t("menu_updates"), command=lambda: self.check_updates(silent=False))
        m.add_command(label=t("menu_help"), command=self.help)
        m.add_command(label=t("menu_about"), command=self.about)
        return m

    def _rebuild(self):
        for w in self.winfo_children():
            w.destroy()
        self._build()

    def _change_lang(self):
        i18n.set_lang(self.v_lang.get())
        self.cfg["lang"] = self.v_lang.get()
        self.after(20, self._rebuild)

    def _change_theme(self):
        self._apply_theme()
        self.after(20, self._rebuild)

    # --- lista de archivos ---------------------------------------------------
    def _refresh_rows(self):
        self.tree.delete(*self.tree.get_children())
        for p in self.files:
            vals, tag = self.rows.get(p, (None, ()))
            self.tree.insert("", "end", iid=p, values=vals or (os.path.basename(p), fmt(os.path.getsize(p)), "", ""),
                             tags=tag)
        self._toggle_hint()

    def _toggle_hint(self):
        if self.files:
            self.hint.place_forget()
        else:
            self.hint.place(relx=0.5, rely=0.5, anchor="center")

    def on_drop(self, event):
        self.add_paths(self.tk.splitlist(event.data))
        return event.action

    def add(self):
        self.add_paths(filedialog.askopenfilenames(filetypes=[("PDF", "*.pdf")]))

    def add_paths(self, paths):
        for p in collect_pdfs(paths):
            if p in self.files or not self._unlock(p):
                continue
            self.files.append(p)
            vals = (os.path.basename(p), fmt(os.path.getsize(p)), "", "")
            self.rows[p] = (vals, ())
            self.tree.insert("", "end", iid=p, values=vals)
        self._toggle_hint()
        self.status.configure(text=t("status_count", n=len(self.files)))

    def _unlock(self, p: str) -> bool:
        """Pide la contraseña si el PDF está protegido. False si el usuario desiste."""
        try:
            if not compressor.needs_password(p):
                return True
        except Exception:  # noqa: BLE001 - ilegible: se informará al procesarlo
            return True
        for _ in range(3):
            pw = simpledialog.askstring(t("pw_title"), t("pw_prompt", name=os.path.basename(p)),
                                        show="*", parent=self)
            if pw is None:
                return False
            if compressor.check_password(p, pw):
                self.passwords[p] = pw
                return True
            messagebox.showwarning(t("pw_title"), t("pw_wrong"), parent=self)
        return False

    def remove(self):
        for iid in self.tree.selection():
            self.files.remove(iid)
            self.rows.pop(iid, None)
            self.tree.delete(iid)
        self._toggle_hint()

    def clear(self):
        self.files.clear()
        self.rows.clear()
        self.tree.delete(*self.tree.get_children())
        self._toggle_hint()

    def pick_dir(self):
        d = filedialog.askdirectory()
        if d:
            self.v_outdir.set(d)

    # --- ayuda / acerca de ---------------------------------------------------
    def _text_window(self, title: str, body: str, size: str, links: bool = False):
        win = tk.Toplevel(self)
        win.title(title)
        win.geometry(size)
        win.transient(self)
        st = ttk.Style(self)
        bg = st.lookup("TFrame", "background") or ("#1c1c1c" if self.dark else "#fafafa")
        fg = st.lookup("TLabel", "foreground") or ("#ffffff" if self.dark else "#000000")
        win.configure(background=bg)
        ttk.Button(win, text=t("close"), command=win.destroy).pack(side="bottom", pady=10)
        txt = tk.Text(win, wrap="word", padx=16, pady=12, relief="flat", borderwidth=0,
                      background=bg, foreground=fg, insertbackground=fg, font=self.f_small.copy())
        txt.pack(fill="both", expand=True)
        txt.insert("1.0", body)
        if links:
            txt.tag_configure("link", foreground="#4da3ff" if self.dark else "#0b57d0", underline=True)
            start = "1.0"
            while True:
                pos = txt.search("https://", start, stopindex="end")
                if not pos:
                    break
                end = txt.search(r"[\s)]", pos, stopindex="end", regexp=True) or "end"
                url = txt.get(pos, end).rstrip(".,")
                tag = f"url{pos}"
                txt.tag_add("link", pos, end)
                txt.tag_add(tag, pos, end)
                txt.tag_bind(tag, "<Button-1>", lambda e, u=url: webbrowser.open(u))
                txt.tag_bind(tag, "<Enter>", lambda e: txt.configure(cursor="hand2"))
                txt.tag_bind(tag, "<Leave>", lambda e: txt.configure(cursor=""))
                start = end
        txt.configure(state="disabled")

    def help(self):
        self._text_window(t("help_title"), t("help_text", version=VERSION), "620x640")

    def about(self):
        self._text_window(t("about_title"), about_text(), "680x640", links=True)

    # --- procesado -------------------------------------------------------------
    def _target_bytes(self):
        try:
            mb = float(self.v_target.get().replace(",", "."))
        except ValueError:
            return None
        return int(mb * 1024 * 1024) if mb > 0 else None

    def _set_busy(self, busy: bool):
        self.busy = busy
        self.btn.state(["disabled"] if busy else ["!disabled"])
        self.btn_est.state(["disabled"] if busy else ["!disabled"])
        self.btn_cancel.state(["!disabled"] if busy else ["disabled"])

    def run(self):
        if not self.files:
            messagebox.showinfo("PDF Lite", t("msg_add_one"), parent=self)
            return
        preset, target = self.v_preset.get(), None
        if preset == "target":
            target = self._target_bytes()
            if target is None:
                messagebox.showwarning("PDF Lite", t("msg_target_invalid"), parent=self)
                return
        if self.v_replace.get() and not messagebox.askokcancel("PDF Lite", t("msg_replace_confirm"),
                                                               parent=self):
            return
        self._save()
        for p in self.files:
            self.rows[p] = ((os.path.basename(p), fmt(os.path.getsize(p)), "", ""), ())
        self._refresh_rows()
        self.cancel_ev.clear()
        self._set_busy(True)
        self.bar.configure(maximum=len(self.files), value=0)
        opts = dict(preset=preset, target=target, outdir=self.v_outdir.get().strip(),
                    strip=self.v_strip.get(), replace=self.v_replace.get())
        threading.Thread(target=self._work, args=(list(self.files), opts, dict(self.passwords)),
                         daemon=True).start()

    def cancel(self):
        self.cancel_ev.set()
        self.status.configure(text=t("status_cancelling"))

    def _work(self, files, o, passwords):
        n = tb = ta = 0
        for i, p in enumerate(files, 1):
            if self.cancel_ev.is_set():
                break
            self.q.put(("progress", i, len(files)))
            dst = compressor.default_output(p)
            if o["outdir"] and not o["replace"]:
                dst = os.path.join(o["outdir"], os.path.basename(dst))
            if os.path.abspath(dst) == os.path.abspath(p):
                self.q.put(("err", p, t("err_same")))
                continue
            try:
                res = compressor.compress(p, dst, o["preset"], password=passwords.get(p),
                                          strip_meta=o["strip"], target_bytes=o["target"],
                                          cancel=self.cancel_ev.is_set)
                if o["replace"]:
                    if res.size_after < res.size_before:
                        compressor.replace_original(p, dst)
                    elif os.path.exists(dst):
                        os.remove(dst)
                n, tb, ta = n + 1, tb + res.size_before, ta + res.size_after
                self.q.put(("ok", p, res))
            except compressor.Cancelled:
                if os.path.exists(dst):
                    os.remove(dst)
                break
            except compressor.PasswordError:
                self.q.put(("err", p, t("err_password")))
            except Exception as e:  # noqa: BLE001
                self.q.put(("err", p, f"{t('err_generic')}: {e}"[:80]))
        self.q.put(("done", self.cancel_ev.is_set(), (n, tb, ta)))

    def _set_row(self, p, vals, tag):
        self.rows[p] = (vals, (tag,) if tag else ())
        if self.tree.exists(p):
            self.tree.item(p, values=vals, tags=self.rows[p][1])

    # --- estimación ---------------------------------------------------------
    def estimate(self):
        if not self.files:
            messagebox.showinfo("PDF Lite", t("msg_add_one"), parent=self)
            return
        sel = self.tree.selection()
        p = sel[0] if sel else self.files[0]
        self._set_busy(True)
        self.btn_cancel.state(["disabled"])
        self.status.configure(text=t("status_estimating"))
        pw, strip = self.passwords.get(p), self.v_strip.get()

        def work():
            try:
                self.q.put(("est", p, compressor.estimate(p, pw, strip)))
            except Exception as e:  # noqa: BLE001
                self.q.put(("est", p, str(e)))
        threading.Thread(target=work, daemon=True).start()

    def _show_estimate(self, p, data):
        self._set_busy(False)
        self.status.configure(text=t("status_count", n=len(self.files)))
        if isinstance(data, str):
            messagebox.showwarning(t("est_title"), t("est_none", err=data), parent=self)
            return
        orig = os.path.getsize(p)
        lines = [t("est_head", name=os.path.basename(p), size=fmt(orig)), ""]
        for lv in LEVELS:
            lines.append(t("est_row", level=t("level_" + lv), size=fmt(data[lv]),
                           pct=max(0.0, (1 - data[lv] / orig) * 100)))
        messagebox.showinfo(t("est_title"), "\n".join(lines), parent=self)

    # --- actualizaciones -------------------------------------------------------
    def check_updates(self, silent: bool):
        def work():
            self.q.put(("upd", silent, updater.check_latest(VERSION)))
        threading.Thread(target=work, daemon=True).start()

    def _offer_update(self, silent: bool, info):
        if info is None:
            if not silent:
                messagebox.showinfo(t("upd_title"), t("upd_none", version=VERSION), parent=self)
            return
        notes = re.sub(r"[#*`]", "", info.notes.split("## Descargas")[0]).strip()
        if len(notes) > 600:
            notes = notes[:600] + "…"
        kw = dict(new=info.version, version=VERSION, notes=notes)
        if updater.can_self_update() and info.installer_url:
            if messagebox.askyesno(t("upd_available"), t("upd_self", **kw), parent=self):
                self.status.configure(text=t("upd_downloading"))
                threading.Thread(target=self._download, args=(info.installer_url,), daemon=True).start()
        elif messagebox.askyesno(t("upd_available"), t("upd_page", **kw), parent=self):
            webbrowser.open(info.page_url)

    def _download(self, url: str):
        try:
            self.q.put(("dl", updater.download_installer(url), None))
        except Exception as e:  # noqa: BLE001
            self.q.put(("dlerr", str(e), None))

    # --- cola de eventos del hilo de trabajo -----------------------------------
    def _poll(self):
        try:
            while True:
                kind, p, data = self.q.get_nowait()
                if kind == "upd":
                    self._offer_update(p, data)
                elif kind == "dl":
                    self._save()
                    updater.launch_installer(p)
                    self.destroy()
                    return
                elif kind == "dlerr":
                    self.status.configure(text=t("status_ready"))
                    messagebox.showerror(t("upd_title"), t("upd_dlerr", err=p), parent=self)
                elif kind == "est":
                    self._show_estimate(p, data)
                elif kind == "progress":
                    self.status.configure(text=t("status_working", i=p, n=data))
                elif kind == "ok":
                    tag = "warn" if data.target_met is False else "ok"
                    saving = f"{data.saved_pct:.0f}%" if data.target_met is not False else \
                        f"{data.saved_pct:.0f}% ⚠"
                    self._set_row(p, (os.path.basename(p), fmt(data.size_before),
                                      fmt(data.size_after), saving), tag)
                    self.bar.step(1)
                elif kind == "err":
                    self._set_row(p, (os.path.basename(p), fmt(os.path.getsize(p)) if os.path.exists(p) else "",
                                      "✖", data), "err")
                    self.bar.step(1)
                elif kind == "done":
                    self._set_busy(False)
                    n, tb, ta = data
                    pct = (1 - ta / tb) * 100 if tb else 0
                    key = "status_cancelled" if p else "status_done"
                    self.status.configure(text=t(key, n=n, before=fmt(tb), after=fmt(ta), pct=pct))
                    # Si se reemplazaron originales, los tamaños de la lista ya no son los de antes.
        except queue.Empty:
            pass
        self.after(100, self._poll)

    # --- ajustes ------------------------------------------------------------------
    def _save(self):
        try:
            target = float(self.v_target.get().replace(",", "."))
        except ValueError:
            target = self.cfg["target_mb"]
        self.cfg.update(preset=self.v_preset.get(), target_mb=target, outdir=self.v_outdir.get().strip(),
                        strip_meta=self.v_strip.get(), replace=self.v_replace.get(),
                        theme=self.v_theme.get())
        settings.save(self.cfg)

    def _close(self):
        self._save()
        self.destroy()


if __name__ == "__main__":
    App(sys.argv[1:]).mainloop()
