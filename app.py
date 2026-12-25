# PDF Lite - aligera PDFs.
# Copyright (C) 2026 Miguel González Oreiro <mgoreiro@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Interfaz gráfica para aligerar PDFs (Windows / Linux / macOS)."""
import os
import queue
import sys
import threading
import tkinter as tk
import webbrowser
from tkinter import filedialog, messagebox, ttk

from compressor import PRESETS, compress, default_output
import updater

try:  # arrastrar y soltar (opcional)
    from tkinterdnd2 import DND_FILES, TkinterDnD
    _Base = TkinterDnD.Tk
    HAS_DND = True
except Exception:  # noqa: BLE001
    _Base = tk.Tk
    HAS_DND = False


VERSION = "1.0.3"
HELP_TEXT = f"""PDF Lite {VERSION}

CÓMO SE USA
1. Añade PDFs con «Añadir PDFs…» o arrástralos a la ventana (también carpetas).
2. Elige el nivel de compresión.
3. Opcional: elige una carpeta de salida. Si no, el resultado se guarda junto al original como nombre_ligero.pdf.
4. Pulsa «Aligerar». El original nunca se modifica.

NIVELES
• Baja: imágenes a 150 ppp, calidad 85. Casi sin pérdida visible.
• Media (recomendada): 110 ppp, calidad 70. Buen equilibrio.
• Alta: 72 ppp, calidad 50. Archivo mucho menor, imágenes con menos detalle.
• Extrema (escala de grises): 60 ppp, calidad 35 y sin color en las imágenes. Solo si lo único importante es el tamaño.

NOTAS
• Solo se reducen las imágenes y se limpia la estructura del PDF; el texto y los gráficos vectoriales no se alteran.
• Si un PDF ya está optimizado o es casi solo texto, el ahorro será pequeño. Si no se consigue reducir, se conserva el original.
• Los PDFs protegidos con contraseña no se pueden procesar.
• Teclas: F1 abre esta ayuda.

ACTUALIZACIONES
Al arrancar se comprueba en GitHub si hay una versión nueva y se te ofrece instalarla. También puedes pulsar «Buscar actualizaciones». No se envían datos personales.

Autor, licencias y componentes de terceros: botón «Acerca de».
"""

REPO_URL = "https://github.com/mgoreiro/pdflite"


def _ver(module: str, attr: str = "__version__") -> str:
    try:
        return str(getattr(__import__(module), attr))
    except Exception:  # noqa: BLE001
        return "?"


def about_text() -> str:
    return f"""PDF Lite {VERSION}
Aligera PDFs reduciendo el tamaño de sus imágenes.

AUTOR
Miguel González Oreiro <mgoreiro@gmail.com>
© 2026

LICENCIA
PDF Lite es software libre, distribuido bajo la licencia GNU Affero General Public License versión 3 o posterior (AGPL-3.0-or-later). Puedes usarlo, estudiarlo, modificarlo y redistribuirlo según los términos de esa licencia. El programa se ofrece SIN NINGUNA GARANTÍA.

Texto completo de la licencia: https://www.gnu.org/licenses/agpl-3.0.html
Código fuente: {REPO_URL}

COMPONENTES DE TERCEROS
• PyMuPDF {_ver("pymupdf")} (incluye MuPDF) — GNU AGPL-3.0. Realiza la lectura y compresión de los PDFs. Es el motivo por el que PDF Lite se publica bajo AGPL-3.0. https://github.com/pymupdf/PyMuPDF
• tkinterdnd2 {_ver("tkinterdnd2")} (incluye TkDND) — Licencia MIT. Permite arrastrar y soltar archivos. https://github.com/Eliav2/tkinterdnd2
• Python y Tcl/Tk — Licencia PSF y licencia tipo BSD de Tcl/Tk. Intérprete e interfaz gráfica.
• PyInstaller — GPL-2.0 con excepción que permite distribuir programas empaquetados bajo otra licencia. Solo se usó para generar los ejecutables. https://pyinstaller.org

Los avisos completos de estas licencias figuran en el archivo THIRD_PARTY_LICENSES.md del repositorio y del instalador.
"""


def resource(*parts: str) -> str:
    """Ruta a un recurso, tanto desde el código como dentro del ejecutable."""
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, *parts)


def fmt(n: int) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.1f} {unit}" if unit != "B" else f"{n} B"
        n /= 1024


class App(_Base):
    def __init__(self):
        super().__init__()
        self.title("PDF Lite – aligerar PDFs")
        self.geometry("720x480")
        self.minsize(660, 400)
        try:
            self._icon = tk.PhotoImage(file=resource("assets", "icon.png"))
            self.iconphoto(True, self._icon)
        except Exception:  # noqa: BLE001
            pass
        self.files: list[str] = []
        self.q: queue.Queue = queue.Queue()
        self.outdir = tk.StringVar(value="")
        self.preset = tk.StringVar(value="Media (recomendada)")
        self._build()
        self.after(100, self._poll)
        self.after(1500, lambda: self.check_updates(silent=True))
        if HAS_DND:
            for w in (self, self.tree):
                w.drop_target_register(DND_FILES)
                w.dnd_bind("<<Drop>>", self.on_drop)

    def on_drop(self, event):
        self.add_paths(self.tk.splitlist(event.data))
        return event.action

    def _build(self):
        pad = {"padx": 10, "pady": 5}
        top = ttk.Frame(self)
        top.pack(fill="x", **pad)
        ttk.Button(top, text="Añadir PDFs…", command=self.add).pack(side="left")
        ttk.Button(top, text="Quitar selección", command=self.remove).pack(side="left", padx=6)
        ttk.Button(top, text="Vaciar", command=self.clear).pack(side="left")
        ttk.Button(top, text="Acerca de", command=self.about).pack(side="right", padx=(6, 0))
        ttk.Button(top, text="Buscar actualizaciones",
                   command=lambda: self.check_updates(silent=False)).pack(side="right", padx=(6, 0))
        ttk.Button(top, text="Ayuda (F1)", command=self.help).pack(side="right")
        self.bind("<F1>", lambda e: self.help())

        cols = ("archivo", "antes", "despues", "ahorro")
        self.tree = ttk.Treeview(self, columns=cols, show="headings", selectmode="extended")
        for c, t, w in (("archivo", "Archivo", 350), ("antes", "Antes", 90),
                        ("despues", "Después", 90), ("ahorro", "Ahorro", 80)):
            self.tree.heading(c, text=t)
            self.tree.column(c, width=w, anchor="w" if c == "archivo" else "e")
        self.tree.pack(fill="both", expand=True, **pad)

        opt = ttk.Frame(self)
        opt.pack(fill="x", **pad)
        ttk.Label(opt, text="Compresión:").pack(side="left")
        ttk.Combobox(opt, textvariable=self.preset, values=list(PRESETS),
                     state="readonly", width=24).pack(side="left", padx=6)
        ttk.Label(opt, text="Guardar en:").pack(side="left", padx=(16, 0))
        ttk.Entry(opt, textvariable=self.outdir, width=26).pack(side="left", padx=6)
        ttk.Button(opt, text="…", width=3, command=self.pick_dir).pack(side="left")

        bot = ttk.Frame(self)
        bot.pack(fill="x", **pad)
        self.bar = ttk.Progressbar(bot, mode="determinate")
        self.bar.pack(side="left", fill="x", expand=True)
        self.btn = ttk.Button(bot, text="Aligerar", command=self.run)
        self.btn.pack(side="left", padx=(10, 0))
        self.status = ttk.Label(self, text="Añade o arrastra PDFs aquí. Si no eliges carpeta, "
                                "se guardan junto al original con sufijo _ligero.")
        self.status.pack(fill="x", padx=10, pady=(0, 8))

    def help(self):
        win = tk.Toplevel(self)
        win.title("Ayuda – PDF Lite")
        win.geometry("560x460")
        win.transient(self)
        txt = tk.Text(win, wrap="word", padx=12, pady=10, relief="flat")
        txt.pack(fill="both", expand=True)
        txt.insert("1.0", HELP_TEXT)
        txt.configure(state="disabled")
        ttk.Button(win, text="Cerrar", command=win.destroy).pack(pady=8)

    def about(self):
        win = tk.Toplevel(self)
        win.title("Acerca de PDF Lite")
        win.geometry("640x560")
        win.transient(self)
        txt = tk.Text(win, wrap="word", padx=12, pady=10, relief="flat")
        txt.pack(fill="both", expand=True)
        txt.insert("1.0", about_text())
        # Las URL se abren en el navegador al hacer clic.
        txt.tag_configure("link", foreground="#0b57d0", underline=True)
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
        ttk.Button(win, text="Cerrar", command=win.destroy).pack(pady=8)

    def add(self):
        self.add_paths(filedialog.askopenfilenames(filetypes=[("PDF", "*.pdf")]))

    def add_paths(self, paths):
        for p in list(paths):
            if os.path.isdir(p):
                paths = list(paths) + [os.path.join(p, f) for f in sorted(os.listdir(p))]
                continue
            if p.lower().endswith('.pdf') and os.path.isfile(p) and p not in self.files:
                self.files.append(p)
                self.tree.insert("", "end", iid=p,
                                 values=(os.path.basename(p), fmt(os.path.getsize(p)), "", ""))

    def remove(self):
        for iid in self.tree.selection():
            self.files.remove(iid)
            self.tree.delete(iid)

    def clear(self):
        self.files.clear()
        self.tree.delete(*self.tree.get_children())

    def pick_dir(self):
        d = filedialog.askdirectory()
        if d:
            self.outdir.set(d)

    def run(self):
        if not self.files:
            messagebox.showinfo("PDF Lite", "Añade al menos un PDF.")
            return
        self.btn.state(["disabled"])
        self.bar.configure(maximum=len(self.files), value=0)
        threading.Thread(target=self._work, args=(list(self.files), self.preset.get(),
                                                  self.outdir.get()), daemon=True).start()

    def _work(self, files, preset, outdir):
        for p in files:
            dst = default_output(p)
            if outdir:
                dst = os.path.join(outdir, os.path.basename(dst))
            if os.path.abspath(dst) == os.path.abspath(p):
                self.q.put(("err", p, "Salida igual al original"))
                continue
            try:
                self.q.put(("ok", p, compress(p, dst, preset)))
            except Exception as e:  # noqa: BLE001
                self.q.put(("err", p, str(e)))
        self.q.put(("done", None, None))

    # --- Actualizaciones -------------------------------------------------
    def check_updates(self, silent: bool):
        def work():
            self.q.put(("upd", silent, updater.check_latest(VERSION)))
        threading.Thread(target=work, daemon=True).start()

    def _offer_update(self, silent: bool, info):
        if info is None:
            if not silent:
                messagebox.showinfo("Actualizaciones",
                                    f"Ya tienes la última versión ({VERSION}), o no se pudo "
                                    "consultar GitHub (¿sin conexión?).", parent=self)
            return
        notes = info.notes.strip()
        if len(notes) > 600:
            notes = notes[:600] + "…"
        if updater.can_self_update() and info.installer_url:
            q = (f"Hay una versión nueva de PDF Lite: {info.version} (tienes la {VERSION}).\n\n"
                 f"{notes}\n\n¿Descargar e instalar ahora? La aplicación se cerrará para "
                 "ejecutar el instalador.")
            if messagebox.askyesno("Actualización disponible", q, parent=self):
                self.status.configure(text="Descargando actualización…")
                threading.Thread(target=self._download, args=(info.installer_url,), daemon=True).start()
        else:
            q = (f"Hay una versión nueva de PDF Lite: {info.version} (tienes la {VERSION}).\n\n"
                 f"{notes}\n\n¿Abrir la página de descarga?")
            if messagebox.askyesno("Actualización disponible", q, parent=self):
                webbrowser.open(info.page_url)

    def _download(self, url: str):
        try:
            self.q.put(("dl", updater.download_installer(url), None))
        except Exception as e:  # noqa: BLE001
            self.q.put(("dlerr", str(e), None))

    def _poll(self):
        try:
            while True:
                kind, p, data = self.q.get_nowait()
                if kind == "upd":
                    self._offer_update(p, data)
                elif kind == "dl":
                    updater.launch_installer(p)
                    self.destroy()
                    return
                elif kind == "dlerr":
                    self.status.configure(text="Listo.")
                    messagebox.showerror("Actualizaciones",
                                         f"No se pudo descargar la actualización:\n{p}", parent=self)
                elif kind == "ok":
                    self.tree.item(p, values=(os.path.basename(p), fmt(data.size_before),
                                              fmt(data.size_after), f"{data.saved_pct:.0f}%"))
                    self.bar.step(1)
                elif kind == "err":
                    self.tree.item(p, values=(os.path.basename(p), "", "Error", data[:20]))
                    self.bar.step(1)
                else:
                    self.btn.state(["!disabled"])
                    self.status.configure(text="Listo.")
        except queue.Empty:
            pass
        self.after(100, self._poll)


if __name__ == "__main__":
    App().mainloop()
