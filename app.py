# PDF Lite - aligera PDFs.
# Copyright (C) 2026 Miguel González Oreiro
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Interfaz gráfica para aligerar PDFs (Windows / Linux / macOS)."""
import base64
import multiprocessing
import os
import queue
import re
import subprocess
import sys
import threading
import tkinter as tk
import tkinter.font as tkfont
import webbrowser
from tkinter import filedialog, messagebox, simpledialog, ttk

import compressor
import diag
import i18n
import instance
import jobs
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
OVERRIDES = [*LEVELS, "target"]
OK_COLOR, ERR_COLOR, WARN_COLOR, RUN_COLOR = "#2e9e5b", "#d9534f", "#d98e04", "#4d8fd6"
PROFILE_KEYS = ("preset", "target_mb", "strip_meta", "replace", "outdir")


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


def open_path(path: str) -> None:
    """Abre un archivo o carpeta con el programa predeterminado del sistema."""
    try:
        if sys.platform == "win32":
            os.startfile(path)  # noqa: S606
        elif sys.platform == "darwin":
            subprocess.Popen(["open", path])
        else:
            subprocess.Popen(["xdg-open", path])
    except Exception as e:  # noqa: BLE001
        diag.log.error("No se pudo abrir %s: %s", path, e)


def reveal(path: str) -> None:
    """Muestra el archivo seleccionado en el explorador del sistema."""
    try:
        if sys.platform == "win32":
            subprocess.Popen(["explorer", "/select,", os.path.normpath(path)])
        elif sys.platform == "darwin":
            subprocess.Popen(["open", "-R", path])
        else:
            subprocess.Popen(["xdg-open", os.path.dirname(path)])
    except Exception as e:  # noqa: BLE001
        diag.log.error("No se pudo mostrar %s: %s", path, e)


class App(_Base):
    def __init__(self, paths=(), server=None):
        super().__init__()
        self.cfg = settings.load()
        self.server = server
        i18n.set_lang(self.cfg["lang"] or i18n.detect_lang())
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        w, h = min(860, sw - 40), min(680, sh - 130)      # deja sitio a la barra de tareas
        self.geometry(f"{w}x{h}+{(sw - w) // 2}+{max(10, (sh - h) // 2 - 30)}")
        self.minsize(min(800, w), min(620, h))
        try:
            self._icon = tk.PhotoImage(file=resource("assets", "icon.png"))
            self.iconphoto(True, self._icon)
            self._logo = self._icon.subsample(16, 16)    # 1024 px -> 64 px
        except Exception:  # noqa: BLE001
            self._logo = None

        self.files: list[str] = []
        self.size0: dict[str, int] = {}          # tamaño original al añadir
        self.kind: dict[str, str] = {}           # scan | text | mixed
        self.override: dict[str, str] = {}       # nivel propio de un archivo
        self.res: dict[str, tuple] = {}          # ruta -> (después, ahorro, etiqueta)
        self.passwords: dict[str, str] = {}
        self.prog: dict[str, float] = {}
        self.done = 0
        self.last_out = ""
        self.q: queue.Queue = queue.Queue()
        self.cancel_ev = threading.Event()
        self.busy = False
        self._prev = None
        self._prev_token = 0

        c = self.cfg
        self.v_preset = tk.StringVar(value=c["preset"] if c["preset"] in OVERRIDES else "medium")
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

    def report_callback_exception(self, exc, val, tb):
        diag.log.error("Error en la interfaz", exc_info=(exc, val, tb))
        try:
            self.status.configure(text=t("unexpected"))
        except Exception:  # noqa: BLE001
            pass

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
        self.btn_est = ttk.Button(bar, text=t("btn_estimate"), command=self.estimate)
        self.btn_est.pack(side="right")
        self.btn_prev = ttk.Button(bar, text=t("btn_preview"), command=self.preview)
        self.btn_prev.pack(side="right", padx=8)

        # Lista + zona de soltar
        box = ttk.Frame(self)
        cols = ("file", "kind", "level", "before", "after", "saving")
        self.tree = ttk.Treeview(box, columns=cols, show="headings", selectmode="extended")
        for c, key, w, anchor in (("file", "col_file", 280, "w"), ("kind", "col_kind", 90, "w"),
                                  ("level", "col_level", 100, "w"), ("before", "col_before", 80, "e"),
                                  ("after", "col_after", 90, "e"), ("saving", "col_saving", 80, "e")):
            self.tree.heading(c, text=t(key))
            self.tree.column(c, width=w, anchor=anchor, stretch=(c == "file"))
        sb = ttk.Scrollbar(box, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.tree.pack(side="left", fill="both", expand=True)
        for tag, color in (("ok", OK_COLOR), ("err", ERR_COLOR), ("warn", WARN_COLOR), ("run", RUN_COLOR)):
            self.tree.tag_configure(tag, foreground=color)
        for ev in ("<Button-3>", "<Button-2>", "<Control-Button-1>"):
            self.tree.bind(ev, self._context_menu)
        self.hint = ttk.Frame(box)
        ttk.Label(self.hint, text="⇩", font=self.f_title).pack()
        ttk.Label(self.hint, text=t("drop_hint"), font=self.f_big).pack(pady=(2, 0))
        ttk.Label(self.hint, text=t("drop_sub"), font=self.f_small).pack()
        for w in (self.hint, *self.hint.winfo_children()):
            w.bind("<Button-1>", lambda e: self.add())
            w.configure(cursor="hand2")
        self.dnd_widgets += [self.tree, self.hint, *self.hint.winfo_children()]

        # Opciones
        opts = ttk.LabelFrame(self, text=t("level_title"), padding=12)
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
        self.bar = ttk.Progressbar(act, mode="determinate")
        self.bar.pack(side="left", fill="x", expand=True)
        self.btn_folder = ttk.Button(act, text=t("btn_open_folder"), command=self.open_out)
        self.btn_folder.pack(side="left", padx=(12, 0))
        self.btn_cancel = ttk.Button(act, text=t("btn_cancel"), command=self.cancel)
        self.btn_cancel.pack(side="left", padx=(8, 0))
        self.btn = ttk.Button(act, text=t("btn_run"), style="Accent.TButton", command=self.run)
        self.btn.pack(side="left", padx=(8, 0))
        self.status = ttk.Label(self, font=self.f_small,
                                text=t("status_count", n=len(self.files)) if self.files else t("status_ready"))

        # La lista cede altura: lo de abajo se empaqueta primero y siempre queda visible.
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
        pm = tk.Menu(m, tearoff=False, postcommand=lambda: self._fill_profiles(pm))
        m.add_cascade(label=t("menu_profiles"), menu=pm)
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

    # --- perfiles ------------------------------------------------------------------
    def _fill_profiles(self, menu: tk.Menu):
        menu.delete(0, "end")
        profiles = self.cfg.get("profiles", {})
        menu.add_command(label=t("profile_save"), command=self.save_profile)
        menu.add_separator()
        if not profiles:
            menu.add_command(label=t("profile_none"), state="disabled")
        for name in sorted(profiles):
            menu.add_command(label=name, command=lambda n=name: self.apply_profile(n))
        if profiles:
            menu.add_separator()
            dm = tk.Menu(menu, tearoff=False)
            for name in sorted(profiles):
                dm.add_command(label=name, command=lambda n=name: self.delete_profile(n))
            menu.add_cascade(label=t("profile_delete"), menu=dm)

    def _current_profile(self) -> dict:
        try:
            target = float(self.v_target.get().replace(",", "."))
        except ValueError:
            target = self.cfg["target_mb"]
        return dict(preset=self.v_preset.get(), target_mb=target, strip_meta=self.v_strip.get(),
                    replace=self.v_replace.get(), outdir=self.v_outdir.get().strip())

    def save_profile(self):
        name = simpledialog.askstring(t("profile_name_title"), t("profile_name_prompt"), parent=self)
        if name and name.strip():
            self.cfg.setdefault("profiles", {})[name.strip()[:40]] = self._current_profile()
            settings.save(self.cfg)

    def apply_profile(self, name: str):
        p = self.cfg.get("profiles", {}).get(name)
        if not p:
            return
        if p.get("preset") in OVERRIDES:
            self.v_preset.set(p["preset"])
        self.v_target.set(str(p.get("target_mb", 10.0)))
        self.v_strip.set(bool(p.get("strip_meta", False)))
        self.v_replace.set(bool(p.get("replace", False)))
        self.v_outdir.set(str(p.get("outdir", "")))

    def delete_profile(self, name: str):
        self.cfg.get("profiles", {}).pop(name, None)
        settings.save(self.cfg)

    # --- lista de archivos ---------------------------------------------------
    def _level_text(self, p: str) -> str:
        o = self.override.get(p)
        return t("level_" + o).split(" · ")[0] if o else "—"

    def _vals(self, p: str) -> tuple:
        after, saving, _ = self.res.get(p, ("", "", ""))
        kind = self.kind.get(p)
        return (os.path.basename(p), t("kind_" + kind) if kind else "", self._level_text(p),
                fmt(self.size0.get(p, 0)), after, saving)

    def _refresh_row(self, p: str):
        if self.tree.exists(p):
            tag = self.res.get(p, ("", "", ""))[2]
            self.tree.item(p, values=self._vals(p), tags=(tag,) if tag else ())

    def _refresh_rows(self):
        self.tree.delete(*self.tree.get_children())
        for p in self.files:
            self.tree.insert("", "end", iid=p, values=self._vals(p))
            self._refresh_row(p)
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
        new = []
        for p in collect_pdfs(paths):
            if p in self.files or not self._unlock(p):
                continue
            self.files.append(p)
            self.size0[p] = os.path.getsize(p)
            self.tree.insert("", "end", iid=p, values=self._vals(p))
            new.append(p)
        self._toggle_hint()
        self.status.configure(text=t("status_count", n=len(self.files)))
        if new:
            pw = {p: self.passwords.get(p) for p in new}
            threading.Thread(target=self._analyze, args=(new, pw), daemon=True).start()

    def _analyze(self, paths, pws):
        for p in paths:
            try:
                self.q.put(("kind", p, compressor.analyze(p, pws.get(p))))
            except Exception as e:  # noqa: BLE001 - ilegible: se informará al procesarlo
                diag.log.info("No se pudo analizar %s: %s", p, e)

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

    def _drop_file(self, p: str):
        if p in self.files:
            self.files.remove(p)
        for d in (self.size0, self.kind, self.override, self.res, self.passwords, self.prog):
            d.pop(p, None)

    def remove(self):
        for iid in self.tree.selection():
            self._drop_file(iid)
            self.tree.delete(iid)
        self._toggle_hint()

    def clear(self):
        for p in list(self.files):
            self._drop_file(p)
        self.tree.delete(*self.tree.get_children())
        self._toggle_hint()

    def pick_dir(self):
        d = filedialog.askdirectory()
        if d:
            self.v_outdir.set(d)

    def open_out(self):
        if self.last_out and os.path.exists(self.last_out):
            reveal(self.last_out)

    # --- menú contextual de la lista --------------------------------------------
    def _context_menu(self, event):
        iid = self.tree.identify_row(event.y)
        if not iid:
            return
        if iid not in self.tree.selection():
            self.tree.selection_set(iid)
        sel = list(self.tree.selection())
        m = tk.Menu(self, tearoff=False)
        m.add_command(label=t("ctx_open"), command=lambda: open_path(sel[0]))
        m.add_command(label=t("ctx_show"), command=lambda: reveal(sel[0]))
        lm = tk.Menu(m, tearoff=False)
        cur = tk.StringVar(value=self.override.get(sel[0], ""))
        lm.add_radiobutton(label=t("level_default"), value="", variable=cur,
                           command=lambda: self._set_override(sel, ""))
        for lv in OVERRIDES:
            lm.add_radiobutton(label=t("level_" + lv), value=lv, variable=cur,
                               command=lambda lv=lv: self._set_override(sel, lv))
        m.add_cascade(label=t("ctx_level"), menu=lm)
        m.add_separator()
        m.add_command(label=t("ctx_remove"), command=self.remove)
        m.tk_popup(event.x_root, event.y_root)

    def _set_override(self, paths, level: str):
        for p in paths:
            if level:
                self.override[p] = level
            else:
                self.override.pop(p, None)
            self._refresh_row(p)

    # --- ayuda / acerca de ---------------------------------------------------
    def _text_window(self, title: str, body: str, size: str, links: bool = False, buttons=()):
        win = tk.Toplevel(self)
        win.title(title)
        win.geometry(size)
        win.transient(self)
        st = ttk.Style(self)
        bg = st.lookup("TFrame", "background") or ("#1c1c1c" if self.dark else "#fafafa")
        fg = st.lookup("TLabel", "foreground") or ("#ffffff" if self.dark else "#000000")
        win.configure(background=bg)
        row = ttk.Frame(win)
        row.pack(side="bottom", pady=10)
        for label, cmd in buttons:
            ttk.Button(row, text=label, command=cmd).pack(side="left", padx=4)
        ttk.Button(row, text=t("close"), command=win.destroy).pack(side="left", padx=4)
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
        self._text_window(t("help_title"), t("help_text", version=VERSION), "640x680")

    def about(self):
        self._text_window(t("about_title"), about_text(), "700x660", links=True,
                          buttons=[(t("diag_copy"), self.copy_diag), (t("diag_log"), self.open_log_dir)])

    def copy_diag(self):
        self.clipboard_clear()
        self.clipboard_append(diag.info_text(VERSION, i18n.lang()))
        messagebox.showinfo(t("diag_copy"), t("diag_copied"), parent=self)

    def open_log_dir(self):
        d = os.path.dirname(diag.log_path())
        os.makedirs(d, exist_ok=True)
        open_path(d)

    # --- procesado -------------------------------------------------------------
    def _target_bytes(self):
        try:
            mb = float(self.v_target.get().replace(",", "."))
        except ValueError:
            return None
        return int(mb * 1024 * 1024) if mb > 0 else None

    def _set_busy(self, busy: bool, cancellable: bool | None = None):
        self.busy = busy
        off, on = ["disabled"], ["!disabled"]
        self.btn.state(off if busy else on)
        self.btn_est.state(off if busy else on)
        self.btn_prev.state(off if busy else on)
        self.btn_cancel.state(on if (busy if cancellable is None else cancellable) else off)
        self.btn_folder.state(on if (self.last_out and not busy) else off)

    def _effective(self, p: str) -> str:
        return self.override.get(p) or self.v_preset.get()

    def run(self):
        if not self.files:
            messagebox.showinfo("PDF Lite", t("msg_add_one"), parent=self)
            return
        target = None
        if any(self._effective(p) == "target" for p in self.files):
            target = self._target_bytes()
            if target is None:
                messagebox.showwarning("PDF Lite", t("msg_target_invalid"), parent=self)
                return
        harsh = [self._effective(p) for p in self.files
                 if self.kind.get(p) == "scan" and self._effective(p) in ("high", "extreme")]
        if harsh and not messagebox.askyesno("PDF Lite", t("warn_scan", level=t("level_" + harsh[0]).split(" · ")[0]),
                                             parent=self):
            return
        if self.v_replace.get() and not messagebox.askokcancel("PDF Lite", t("msg_replace_confirm"),
                                                               parent=self):
            return
        self._save()
        outdir, replace = self.v_outdir.get().strip(), self.v_replace.get()
        joblist, used, immediate = [], set(), []
        for p in self.files:
            dst = compressor.default_output(p)
            if outdir and not replace:
                dst = os.path.join(outdir, os.path.basename(dst))
            base, ext = os.path.splitext(dst)
            n = 2
            while dst in used:                      # mismo nombre desde carpetas distintas
                dst, n = f"{base}_{n}{ext}", n + 1
            used.add(dst)
            self.res.pop(p, None)
            if os.path.abspath(dst) == os.path.abspath(p):
                immediate.append(p)
                continue
            joblist.append(jobs.Job(p, dst, self._effective(p), self.passwords.get(p),
                                    self.v_strip.get(), target, replace))
        self._refresh_rows()
        for p in immediate:
            self.q.put(("err", p, t("err_same")))
        self.cancel_ev.clear()
        self.prog.clear()
        self.done = 0
        self.last_out = ""
        self._set_busy(True)
        self.bar.configure(maximum=len(self.files), value=0)
        threading.Thread(target=self._work, args=(joblist, len(immediate)), daemon=True).start()

    def cancel(self):
        self.cancel_ev.set()
        self.status.configure(text=t("status_cancelling"))

    def _work(self, joblist, skipped):
        n = tb = ta = 0

        def on_event(kind, job, data):
            nonlocal n, tb, ta
            p = job.src
            if kind == "ok":
                n, tb, ta = n + 1, tb + data.size_before, ta + data.size_after
                self.q.put(("ok", p, (data, job.replace)))
            elif kind == "pw":
                self.q.put(("err", p, t("err_password")))
            elif kind == "err":
                diag.log.error("Error procesando un PDF: %s", data)
                self.q.put(("err", p, f"{t('err_generic')}: {data}"[:80]))
            else:                                   # start | prog | cancelled
                self.q.put((kind, p, data))
        try:
            jobs.run_jobs(joblist, on_event, self.cancel_ev)
        except Exception:  # noqa: BLE001
            diag.log.exception("Fallo en el ejecutor de procesos")
        self.q.put(("done", self.cancel_ev.is_set(), (n, tb, ta)))

    # --- estimación ---------------------------------------------------------
    def _selected_or_first(self):
        sel = self.tree.selection()
        return sel[0] if sel else (self.files[0] if self.files else None)

    def estimate(self):
        p = self._selected_or_first()
        if not p:
            messagebox.showinfo("PDF Lite", t("msg_add_one"), parent=self)
            return
        self.cancel_ev.clear()
        self._set_busy(True)
        self.status.configure(text=t("status_estimating"))
        pw, strip = self.passwords.get(p), self.v_strip.get()

        def work():
            try:
                self.q.put(("est", p, compressor.estimate(p, pw, strip, cancel=self.cancel_ev.is_set)))
            except compressor.Cancelled:
                self.q.put(("est", p, None))
            except Exception as e:  # noqa: BLE001
                diag.log.error("Error estimando: %s", e)
                self.q.put(("est", p, str(e)))
        threading.Thread(target=work, daemon=True).start()

    def _show_estimate(self, p, data):
        self._set_busy(False)
        self.status.configure(text=t("status_count", n=len(self.files)))
        if data is None:
            return
        if isinstance(data, str):
            messagebox.showwarning(t("est_title"), t("est_none", err=data), parent=self)
            return
        orig = os.path.getsize(p)
        lines = [t("est_head", name=os.path.basename(p), size=fmt(orig)), ""]
        for lv in LEVELS:
            lines.append(t("est_row", level=t("level_" + lv), size=fmt(data[lv]),
                           pct=max(0.0, (1 - data[lv] / orig) * 100)))
        messagebox.showinfo(t("est_title"), "\n".join(lines), parent=self)

    # --- vista previa -------------------------------------------------------------
    def preview(self):
        p = self._selected_or_first()
        if not p:
            messagebox.showinfo("PDF Lite", t("msg_add_one"), parent=self)
            return
        if self._prev and self._prev["win"].winfo_exists():
            self._prev["win"].destroy()
        win = tk.Toplevel(self)
        win.title(t("prev_title", name=os.path.basename(p)))
        win.transient(self)
        top = ttk.Frame(win)
        top.pack(fill="x", padx=14, pady=(12, 6))
        ttk.Label(top, text=t("prev_level")).pack(side="left")
        cur = self._effective(p)
        names = {lv: t("level_" + lv) for lv in LEVELS}
        level_var = tk.StringVar(value=names[cur if cur in LEVELS else "medium"])
        cb = ttk.Combobox(top, textvariable=level_var, values=list(names.values()), state="readonly", width=26)
        cb.pack(side="left", padx=(6, 18))
        ttk.Label(top, text=t("prev_page")).pack(side="left")
        page_var = tk.StringVar(value="1")
        sp = ttk.Spinbox(top, from_=1, to=9999, width=5, textvariable=page_var)
        sp.pack(side="left", padx=6)
        total_lbl = ttk.Label(top, text="")
        total_lbl.pack(side="left")
        info = ttk.Label(win, text=t("prev_loading"), font=self.f_small)
        info.pack(fill="x", padx=14)
        imgs = ttk.Frame(win)
        imgs.pack(padx=14, pady=8)
        left, right = ttk.Label(imgs), ttk.Label(imgs)
        ttk.Label(imgs, text=t("prev_orig"), font=self.f_big).grid(row=0, column=0)
        ttk.Label(imgs, text=t("prev_new"), font=self.f_big).grid(row=0, column=1)
        left.grid(row=1, column=0, padx=6)
        right.grid(row=1, column=1, padx=6)
        self._prev = {"win": win, "left": left, "right": right, "info": info, "total": total_lbl,
                      "path": p, "names": names, "level": level_var, "page": page_var, "photos": []}

        def refresh(*_):
            self._request_preview()
        cb.bind("<<ComboboxSelected>>", refresh)
        sp.bind("<Return>", refresh)
        sp.bind("<FocusOut>", refresh)
        sp.configure(command=refresh)
        self._request_preview()

    def _request_preview(self):
        pv = self._prev
        if not pv or not pv["win"].winfo_exists():
            return
        inv = {v: k for k, v in pv["names"].items()}
        level = inv.get(pv["level"].get(), "medium")
        try:
            page = int(pv["page"].get()) - 1
        except ValueError:
            page = 0
        self._prev_token += 1
        token = self._prev_token
        pv["info"].configure(text=t("prev_loading"))
        path, pw = pv["path"], self.passwords.get(pv["path"])

        def work():
            try:
                self.q.put(("prev", token, compressor.preview(path, level, page, pw, width=340)))
            except Exception as e:  # noqa: BLE001
                diag.log.error("Error en la vista previa: %s", e)
                self.q.put(("prev", token, str(e)))
        threading.Thread(target=work, daemon=True).start()

    def _show_preview(self, token, data):
        pv = self._prev
        if token != self._prev_token or not pv or not pv["win"].winfo_exists():
            return                                  # respuesta antigua o ventana cerrada
        if isinstance(data, str):
            pv["info"].configure(text=t("prev_error", err=data))
            return
        pv["photos"] = [tk.PhotoImage(data=base64.b64encode(data[k]).decode("ascii"))
                        for k in ("orig_png", "new_png")]
        pv["left"].configure(image=pv["photos"][0])
        pv["right"].configure(image=pv["photos"][1])
        pv["info"].configure(text=t("prev_sizes", a=fmt(data["orig_size"]), b=fmt(data["new_size"])))
        pv["total"].configure(text=f"/ {data['pages']}")
        pv["page"].set(str(data["page"] + 1))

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
        if updater.can_self_update(info):
            if messagebox.askyesno(t("upd_available"), t("upd_self", **kw), parent=self):
                self.status.configure(text=t("upd_downloading"))
                self._upd_page = info.page_url
                threading.Thread(target=self._download, args=(info.installer_url, info.sums_url),
                                 daemon=True).start()
        elif messagebox.askyesno(t("upd_available"), t("upd_page", **kw), parent=self):
            webbrowser.open(info.page_url)

    def _download(self, url: str, sums_url: str):
        try:
            self.q.put(("dl", updater.download_installer(url, sums_url), None))
        except Exception as e:  # noqa: BLE001
            diag.log.error("Descarga de la actualización fallida: %s", e)
            self.q.put(("dlerr", str(e), None))

    # --- cola de eventos de los hilos de trabajo ---------------------------------
    def _bar_update(self):
        self.bar["value"] = self.done + sum(self.prog.values())

    def _present(self):
        """Trae la ventana al frente (cuando otra instancia le envía archivos)."""
        try:
            self.deiconify()
            self.lift()
            self.attributes("-topmost", True)
            self.after(300, lambda: self.attributes("-topmost", False))
            self.focus_force()
        except tk.TclError:
            pass

    def _poll(self):
        if self.server is not None:
            try:
                while True:
                    self.add_paths(self.server.inbox.get_nowait())
                    self._present()
            except queue.Empty:
                pass
        try:
            while True:
                kind, p, data = self.q.get_nowait()
                if kind == "upd":
                    self._offer_update(p, data)
                elif kind == "dl":
                    self._save()
                    updater.launch_installer(p)
                    self._shutdown()
                    return
                elif kind == "dlerr":
                    self.status.configure(text=t("status_ready"))
                    page = getattr(self, "_upd_page", "")
                    msg = t("upd_dlerr", err=p)
                    if page:                    # ofrece la descarga manual desde el navegador
                        if messagebox.askyesno(t("upd_title"), f"{msg}\n\n{t('upd_open_page')}", parent=self):
                            webbrowser.open(page)
                    else:
                        messagebox.showerror(t("upd_title"), msg, parent=self)
                elif kind == "est":
                    self._show_estimate(p, data)
                elif kind == "prev":
                    self._show_preview(p, data)
                elif kind == "kind":
                    if p in self.files:
                        self.kind[p] = data
                        self._refresh_row(p)
                elif kind == "start":
                    if p in self.files:
                        self.prog[p] = 0.0
                        self.res[p] = ("⏳ 0%", "", "run")
                        self._refresh_row(p)
                        self.status.configure(text=t("status_working", done=self.done, n=len(self.files)))
                elif kind == "prog":
                    if p in self.prog:
                        self.prog[p] = data
                        self.res[p] = (f"⏳ {data * 100:.0f}%", "", "run")
                        self._refresh_row(p)
                        self._bar_update()
                elif kind == "ok":
                    res, replaced = data
                    self.prog.pop(p, None)
                    self.done += 1
                    warn = res.target_met is False
                    saving = f"{res.saved_pct:.0f}%" + (" ⚠" if warn else "")
                    self.res[p] = (fmt(res.size_after), saving, "warn" if warn else "ok")
                    self._refresh_row(p)
                    self.last_out = p if replaced else res.dst
                    self._bar_update()
                    self.status.configure(text=t("status_working", done=self.done, n=len(self.files)))
                elif kind == "err":
                    self.prog.pop(p, None)
                    self.done += 1
                    self.res[p] = ("✖", data, "err")
                    self._refresh_row(p)
                    self._bar_update()
                elif kind == "cancelled":
                    self.prog.pop(p, None)
                    self.res.pop(p, None)
                    self._refresh_row(p)
                elif kind == "done":
                    self.prog.clear()
                    self._set_busy(False)
                    n, tb, ta = data
                    pct = (1 - ta / tb) * 100 if tb else 0
                    key = "status_cancelled" if p else "status_done"
                    self.status.configure(text=t(key, n=n, before=fmt(tb), after=fmt(ta), pct=pct))
        except queue.Empty:
            pass
        self.after(100, self._poll)

    # --- ajustes y cierre ------------------------------------------------------------
    def _save(self):
        prof = self._current_profile()
        self.cfg.update(preset=prof["preset"], target_mb=prof["target_mb"], outdir=prof["outdir"],
                        strip_meta=prof["strip_meta"], replace=prof["replace"],
                        theme=self.v_theme.get())
        settings.save(self.cfg)

    def _shutdown(self):
        self.cancel_ev.set()                       # mata los procesos en marcha
        if self.server is not None:
            self.server.close()
        self.destroy()

    def _close(self):
        self._save()
        self._shutdown()


def selftest(outfile: str) -> int:
    """Autocomprobación del programa empaquetado: abre la ventana con su tema, comprime con
    procesos hijo y escribe «ok» (o el motivo del fallo) en `outfile`. Código 0 si todo va bien."""
    import tempfile
    try:
        import pymupdf
        work = tempfile.mkdtemp(prefix="pdflite_selftest_")
        joblist = []
        for i in range(2):
            src = os.path.join(work, f"t{i}.pdf")
            doc = pymupdf.open()
            pix = pymupdf.Pixmap(pymupdf.csRGB, 900, 700, bytes([90, 120, 200]) * (900 * 700), False)
            doc.new_page().insert_image(pymupdf.Rect(0, 0, 595, 842), pixmap=pix)
            doc.save(src)
            doc.close()
            joblist.append(jobs.Job(src, src[:-4] + "_l.pdf", "high"))
        events = []
        jobs.run_jobs(joblist, lambda k, j, d: events.append(k), threading.Event(), 2)
        if events.count("ok") != 2:
            raise RuntimeError(f"procesos hijo: {events}")
        if sv_ttk is not None and not os.path.exists(os.path.join(os.path.dirname(sv_ttk.__file__), "sv.tcl")):
            raise RuntimeError("falta el tema sv.tcl")
        updater.ssl_context()                      # el módulo ssl y los certificados se cargan
        a = App()
        a.update()
        a.destroy()
        msg = "ok"
    except BaseException as e:  # noqa: BLE001
        msg = f"fallo: {type(e).__name__}: {e}"
    with open(outfile, "w", encoding="utf-8") as f:
        f.write(msg)
    return 0 if msg == "ok" else 1


def main():
    multiprocessing.freeze_support()              # imprescindible en los ejecutables de Windows
    if len(sys.argv) == 3 and sys.argv[1] == "--selftest":
        sys.exit(selftest(sys.argv[2]))
    diag.setup()
    diag.log.info("Inicio de PDF Lite %s", VERSION)
    server, forwarded = instance.acquire(sys.argv[1:])
    if forwarded:                                  # ya hay una ventana: se le han pasado los PDFs
        return
    App(sys.argv[1:], server).mainloop()


if __name__ == "__main__":
    main()
