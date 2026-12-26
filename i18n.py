# PDF Lite - aligera PDFs.
# Copyright (C) 2026 Miguel González Oreiro
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Textos de la interfaz en español e inglés."""
from __future__ import annotations

import os
import subprocess
import sys

LANGS = {"es": "Español", "en": "English"}
_lang = "es"

REPO_URL = "https://github.com/mgoreiro/pdflite"


def detect_lang() -> str:
    """Idioma del sistema (es/en). Por defecto, inglés."""
    try:
        if sys.platform == "win32":
            import ctypes
            lid = ctypes.windll.kernel32.GetUserDefaultUILanguage()
            return "es" if (lid & 0x3FF) == 0x0A else "en"
        if sys.platform == "darwin":
            out = subprocess.run(["defaults", "read", "-g", "AppleLocale"], capture_output=True,
                                 text=True, timeout=3).stdout.strip().lower()
            if out:
                return "es" if out.startswith("es") else "en"
    except Exception:  # noqa: BLE001
        pass
    for var in ("LC_ALL", "LC_MESSAGES", "LANGUAGE", "LANG"):
        val = os.environ.get(var, "")
        if val:
            return "es" if val.lower().startswith("es") else "en"
    return "en"


def set_lang(code: str) -> None:
    global _lang
    _lang = code if code in TEXT else "en"


def lang() -> str:
    return _lang


def t(key: str, **kw) -> str:
    s = TEXT[_lang].get(key) or TEXT["es"][key]
    return s.format(**kw) if kw else s


TEXT = {
    "es": {
        "app_title": "PDF Lite – aligerar PDFs",
        "tagline": "Reduce el peso de tus PDFs sin tocar el original",
        "add": "Añadir PDFs…",
        "remove": "Quitar",
        "clear": "Vaciar",
        "menu": "Ajustes",
        "menu_language": "Idioma",
        "menu_theme": "Tema",
        "theme_auto": "Automático",
        "theme_light": "Claro",
        "theme_dark": "Oscuro",
        "menu_updates": "Buscar actualizaciones",
        "menu_help": "Ayuda (F1)",
        "menu_about": "Acerca de",
        "drop_hint": "Arrastra aquí tus PDFs o carpetas",
        "drop_sub": "o haz clic para elegirlos",
        "col_file": "Archivo",
        "col_before": "Antes",
        "col_after": "Después",
        "col_saving": "Ahorro",
        "level_title": "Compresión",
        "level_low": "Baja · mejor calidad",
        "level_medium": "Media · recomendada",
        "level_high": "Alta · archivo mínimo",
        "level_extreme": "Extrema · escala de grises",
        "level_target": "Tamaño máximo",
        "target_unit": "MB por archivo",
        "opt_strip": "Quitar metadatos (autor, título…)",
        "opt_replace": "Reemplazar el original (guarda una copia _original)",
        "save_in": "Guardar en",
        "save_in_hint": "vacío = junto al original",
        "btn_run": "Aligerar",
        "btn_cancel": "Cancelar",
        "btn_estimate": "Estimar tamaños",
        "status_ready": "Añade PDFs para empezar.",
        "status_count": "{n} archivo(s) en la lista.",
        "status_working": "Procesando… {done} de {n} listos",
        "status_cancelling": "Cancelando al terminar el archivo actual…",
        "status_cancelled": "Cancelado. {n} archivo(s) procesados: {before} → {after} ({pct:.0f} %).",
        "status_done": "Listo. {n} archivo(s): {before} → {after} (−{pct:.0f} %).",
        "status_estimating": "Estimando tamaños con cada nivel…",
        "err_same": "La salida coincide con el original",
        "err_password": "Contraseña incorrecta o falta",
        "err_generic": "Error",
        "target_missed": "No llega al objetivo",
        "pw_title": "PDF protegido",
        "pw_prompt": "«{name}» está protegido con contraseña.\nIntroduce la contraseña para poder aligerarlo:",
        "pw_wrong": "Contraseña incorrecta.",
        "msg_add_one": "Añade al menos un PDF.",
        "msg_target_invalid": "Indica un tamaño máximo válido en MB (por ejemplo 10).",
        "msg_replace_confirm": "Se sustituirán los PDFs originales por los aligerados.\nDe cada uno se guardará una copia llamada nombre_original.pdf.\n\n¿Continuar?",
        "msg_estimate_select": "Selecciona un PDF de la lista (o se usará el primero).",
        "est_title": "Tamaños estimados",
        "est_head": "«{name}» — original: {size}",
        "est_row": "{level}: {size}  (−{pct:.0f} %)",
        "est_none": "No se pudo estimar: {err}",
        "upd_title": "Actualizaciones",
        "upd_none": "Ya tienes la última versión ({version}), o no se pudo consultar GitHub (¿sin conexión?).",
        "upd_self": "Hay una versión nueva de PDF Lite: {new} (tienes la {version}).\n\n{notes}\n\n¿Descargar e instalar ahora? La aplicación se cerrará para ejecutar el instalador.",
        "upd_page": "Hay una versión nueva de PDF Lite: {new} (tienes la {version}).\n\n{notes}\n\n¿Abrir la página de descarga?",
        "upd_available": "Actualización disponible",
        "upd_downloading": "Descargando actualización…",
        "upd_dlerr": "No se pudo descargar la actualización:\n{err}",
        "upd_open_page": "¿Abrir la página de descarga para instalarla manualmente?",
        "col_kind": "Tipo",
        "col_level": "Nivel",
        "kind_scan": "Escaneado",
        "kind_text": "Texto",
        "kind_mixed": "Mixto",
        "level_default": "Predeterminado",
        "ctx_open": "Abrir PDF",
        "ctx_show": "Mostrar en la carpeta",
        "ctx_level": "Nivel de este archivo",
        "ctx_remove": "Quitar de la lista",
        "btn_preview": "Vista previa",
        "btn_open_folder": "Abrir carpeta",
        "menu_profiles": "Perfiles",
        "profile_save": "Guardar los ajustes actuales como perfil…",
        "profile_delete": "Borrar perfil",
        "profile_none": "(sin perfiles guardados)",
        "profile_name_title": "Nuevo perfil",
        "profile_name_prompt": "Nombre del perfil (se guarda el nivel, el tamaño máximo, las opciones y la carpeta):",
        "prev_title": "Vista previa – {name}",
        "prev_page": "Página",
        "prev_level": "Nivel",
        "prev_orig": "Original",
        "prev_new": "Aligerado",
        "prev_loading": "Generando vista previa…",
        "prev_sizes": "Esta página sola: {a} → {b}",
        "prev_error": "No se pudo generar la vista previa: {err}",
        "warn_scan": "Hay documentos escaneados en la lista y el nivel «{level}» puede dejar el texto poco legible.\n\n¿Continuar de todos modos?",
        "diag_copy": "Copiar diagnóstico",
        "diag_copied": "Diagnóstico copiado al portapapeles. Pégalo al reportar un problema.",
        "diag_log": "Abrir carpeta del registro",
        "unexpected": "Error inesperado. Detalles en el registro (Acerca de → Copiar diagnóstico).",
        "close": "Cerrar",
        "help_title": "Ayuda – PDF Lite",
        "about_title": "Acerca de PDF Lite",
        "help_text": """PDF Lite {version}

CÓMO SE USA
1. Añade PDFs con «Añadir PDFs…» o arrástralos a la ventana (también carpetas, con todo lo que contengan). La columna «Tipo» indica si un PDF parece un escaneado, texto o mixto.
2. Elige el nivel de compresión.
3. Opcional: elige una carpeta de salida. Si no, el resultado se guarda junto al original como nombre_ligero.pdf.
4. Pulsa «Aligerar». Se procesan varios PDFs a la vez. Puedes cancelar en cualquier momento: se detiene al instante y no queda ningún archivo a medias.

NIVELES
• Baja: imágenes a 150 ppp, calidad 85. Casi sin pérdida visible.
• Media (recomendada): 110 ppp, calidad 70. Buen equilibrio.
• Alta: 72 ppp, calidad 50. Archivo mucho menor, imágenes con menos detalle.
• Extrema (escala de grises): 60 ppp, calidad 35 y sin color en las imágenes. Solo si lo único importante es el tamaño.
• Tamaño máximo: indicas un peso en MB y PDF Lite prueba los niveles, del más suave al más agresivo, hasta no superarlo. Si ni el más agresivo llega, guarda el más pequeño y te avisa.

OPCIONES
• Vista previa: muestra una página antes y después de aligerarla, con el nivel y la página que elijas.
• Estimar tamaños: calcula cuánto pesaría el PDF seleccionado con cada nivel, sin guardar nada.
• Clic derecho sobre un archivo: abrirlo, mostrarlo en su carpeta, quitarlo o darle un nivel distinto al general.
• Perfiles (menú Ajustes): guarda y recupera combinaciones de nivel, opciones y carpeta, por ejemplo «Escaneos» o «Fotos».
• Los escaneados pierden legibilidad antes que otros PDFs: con Alta o Extrema se te avisará.
• Quitar metadatos: elimina autor, título, programa creador, etc.
• Reemplazar el original: el PDF aligerado ocupa el lugar del original, que se guarda como nombre_original.pdf. Si no se consigue reducir, no se toca nada.
• PDFs con contraseña: se te pedirá al añadirlos. El resultado conserva la protección.

NOTAS
• Solo se reducen las imágenes y se limpia la estructura del PDF; el texto y los gráficos vectoriales no se alteran.
• Si un PDF ya está optimizado o es casi solo texto, el ahorro será pequeño. Si no se consigue reducir, se conserva el original.
• Tus ajustes (nivel, carpeta, idioma, tema…) se recuerdan entre sesiones.
• Solo hay una ventana: si abres otro PDF con «Abrir con», el menú contextual o la línea de comandos, se añade a la ventana ya abierta. El instalador de Windows añade «Aligerar con PDF Lite» al menú contextual de los PDFs.
• Si algo falla: Acerca de → Copiar diagnóstico, y pega el texto al reportar el problema (se oculta tu carpeta personal).
• Teclas: F1 abre esta ayuda.

ACTUALIZACIONES
Al arrancar se comprueba en GitHub si hay una versión nueva y se te ofrece instalarla. También en el menú «Ajustes». No se envían datos personales.

Autor, licencias y componentes de terceros: «Acerca de».
""",
        "about_text": """PDF Lite {version}
Aligera PDFs reduciendo el tamaño de sus imágenes.

AUTOR
Miguel González Oreiro
© 2026

LICENCIA
PDF Lite es software libre, distribuido bajo la licencia GNU Affero General Public License versión 3 o posterior (AGPL-3.0-or-later). Puedes usarlo, estudiarlo, modificarlo y redistribuirlo según los términos de esa licencia. El programa se ofrece SIN NINGUNA GARANTÍA.

Texto completo de la licencia: https://www.gnu.org/licenses/agpl-3.0.html
Código fuente: {repo}

COMPONENTES DE TERCEROS
• PyMuPDF {pymupdf} (incluye MuPDF) — GNU AGPL-3.0. Realiza la lectura y compresión de los PDFs. Es el motivo por el que PDF Lite se publica bajo AGPL-3.0. https://github.com/pymupdf/PyMuPDF
• tkinterdnd2 {dnd} (incluye TkDND) — Licencia MIT. Permite arrastrar y soltar archivos. https://github.com/Eliav2/tkinterdnd2
• sv-ttk {svttk} — Licencia MIT. Tema visual (Sun Valley). https://github.com/rdbende/Sun-Valley-ttk-theme
• darkdetect {dd} — Licencia BSD de 3 cláusulas. Detecta el tema claro/oscuro del sistema. https://github.com/albertosottile/darkdetect
• Python y Tcl/Tk — Licencia PSF y licencia tipo BSD de Tcl/Tk. Intérprete e interfaz gráfica.
• PyInstaller — GPL-2.0 con excepción que permite distribuir programas empaquetados bajo otra licencia. Solo se usó para generar los ejecutables. https://pyinstaller.org

Los avisos completos de estas licencias figuran en el archivo THIRD_PARTY_LICENSES.md del repositorio y del instalador.
""",
    },
    "en": {
        "app_title": "PDF Lite – shrink PDFs",
        "tagline": "Make your PDFs smaller without touching the original",
        "add": "Add PDFs…",
        "remove": "Remove",
        "clear": "Clear",
        "menu": "Settings",
        "menu_language": "Language",
        "menu_theme": "Theme",
        "theme_auto": "Automatic",
        "theme_light": "Light",
        "theme_dark": "Dark",
        "menu_updates": "Check for updates",
        "menu_help": "Help (F1)",
        "menu_about": "About",
        "drop_hint": "Drop your PDFs or folders here",
        "drop_sub": "or click to choose them",
        "col_file": "File",
        "col_before": "Before",
        "col_after": "After",
        "col_saving": "Saved",
        "level_title": "Compression",
        "level_low": "Low · best quality",
        "level_medium": "Medium · recommended",
        "level_high": "High · smallest file",
        "level_extreme": "Extreme · grayscale",
        "level_target": "Maximum size",
        "target_unit": "MB per file",
        "opt_strip": "Remove metadata (author, title…)",
        "opt_replace": "Replace the original (keeps an _original copy)",
        "save_in": "Save to",
        "save_in_hint": "empty = next to the original",
        "btn_run": "Shrink",
        "btn_cancel": "Cancel",
        "btn_estimate": "Estimate sizes",
        "status_ready": "Add PDFs to get started.",
        "status_count": "{n} file(s) in the list.",
        "status_working": "Processing… {done} of {n} done",
        "status_cancelling": "Cancelling after the current file…",
        "status_cancelled": "Cancelled. {n} file(s) processed: {before} → {after} ({pct:.0f}%).",
        "status_done": "Done. {n} file(s): {before} → {after} (−{pct:.0f}%).",
        "status_estimating": "Estimating sizes for each level…",
        "err_same": "Output is the same as the original",
        "err_password": "Wrong or missing password",
        "err_generic": "Error",
        "target_missed": "Target not reached",
        "pw_title": "Protected PDF",
        "pw_prompt": "“{name}” is password protected.\nEnter the password to be able to shrink it:",
        "pw_wrong": "Wrong password.",
        "msg_add_one": "Add at least one PDF.",
        "msg_target_invalid": "Enter a valid maximum size in MB (for example 10).",
        "msg_replace_confirm": "The original PDFs will be replaced by the shrunk ones.\nA copy named name_original.pdf is kept for each.\n\nContinue?",
        "msg_estimate_select": "Select a PDF in the list (the first one is used otherwise).",
        "est_title": "Estimated sizes",
        "est_head": "“{name}” — original: {size}",
        "est_row": "{level}: {size}  (−{pct:.0f}%)",
        "est_none": "Could not estimate: {err}",
        "upd_title": "Updates",
        "upd_none": "You already have the latest version ({version}), or GitHub could not be reached (offline?).",
        "upd_self": "A new version of PDF Lite is available: {new} (you have {version}).\n\n{notes}\n\nDownload and install now? The app will close to run the installer.",
        "upd_page": "A new version of PDF Lite is available: {new} (you have {version}).\n\n{notes}\n\nOpen the download page?",
        "upd_available": "Update available",
        "upd_downloading": "Downloading update…",
        "upd_dlerr": "The update could not be downloaded:\n{err}",
        "upd_open_page": "Open the download page to install it manually?",
        "col_kind": "Type",
        "col_level": "Level",
        "kind_scan": "Scan",
        "kind_text": "Text",
        "kind_mixed": "Mixed",
        "level_default": "Default",
        "ctx_open": "Open PDF",
        "ctx_show": "Show in folder",
        "ctx_level": "Level for this file",
        "ctx_remove": "Remove from list",
        "btn_preview": "Preview",
        "btn_open_folder": "Open folder",
        "menu_profiles": "Profiles",
        "profile_save": "Save current settings as a profile…",
        "profile_delete": "Delete profile",
        "profile_none": "(no saved profiles)",
        "profile_name_title": "New profile",
        "profile_name_prompt": "Profile name (saves the level, maximum size, options and folder):",
        "prev_title": "Preview – {name}",
        "prev_page": "Page",
        "prev_level": "Level",
        "prev_orig": "Original",
        "prev_new": "Shrunk",
        "prev_loading": "Generating preview…",
        "prev_sizes": "This page alone: {a} → {b}",
        "prev_error": "The preview could not be generated: {err}",
        "warn_scan": "The list contains scanned documents and the “{level}” level may make the text hard to read.\n\nContinue anyway?",
        "diag_copy": "Copy diagnostics",
        "diag_copied": "Diagnostics copied to the clipboard. Paste them when reporting a problem.",
        "diag_log": "Open log folder",
        "unexpected": "Unexpected error. Details are in the log (About → Copy diagnostics).",
        "close": "Close",
        "help_title": "Help – PDF Lite",
        "about_title": "About PDF Lite",
        "help_text": """PDF Lite {version}

HOW TO USE
1. Add PDFs with “Add PDFs…” or drag them onto the window (folders too, with everything inside). The “Type” column tells whether a PDF looks like a scan, text or mixed.
2. Choose the compression level.
3. Optional: choose an output folder. Otherwise the result is saved next to the original as name_ligero.pdf.
4. Click “Shrink”. Several PDFs are processed at once. You can cancel at any time: it stops instantly and leaves no half-written files.

LEVELS
• Low: images at 150 dpi, quality 85. Almost no visible loss.
• Medium (recommended): 110 dpi, quality 70. Good balance.
• High: 72 dpi, quality 50. Much smaller file, less detailed images.
• Extreme (grayscale): 60 dpi, quality 35 and no colour in images. Only when size is all that matters.
• Maximum size: enter a size in MB and PDF Lite tries the levels, from gentlest to most aggressive, until the file fits. If even the most aggressive does not reach it, it keeps the smallest result and tells you.

OPTIONS
• Preview: shows a page before and after shrinking, with the level and page you choose.
• Estimate sizes: calculates how big the selected PDF would be with each level, saving nothing.
• Right-click a file: open it, show it in its folder, remove it, or give it a different level from the general one.
• Profiles (Settings menu): save and recall combinations of level, options and folder, for example “Scans” or “Photos”.
• Scans lose legibility sooner than other PDFs: you are warned when using High or Extreme.
• Remove metadata: deletes author, title, creating program, etc.
• Replace the original: the shrunk PDF takes the original's place, which is kept as name_original.pdf. If it cannot be made smaller, nothing is touched.
• Password-protected PDFs: you are asked for the password when adding them. The result stays protected.

NOTES
• Only images are reduced and the PDF structure is cleaned up; text and vector graphics are not altered.
• If a PDF is already optimised or is almost only text, savings will be small. If it cannot be reduced, the original is kept.
• Your settings (level, folder, language, theme…) are remembered between sessions.
• There is only one window: if you open another PDF with “Open with”, the context menu or the command line, it is added to the window already open. The Windows installer adds “Shrink with PDF Lite” to the PDF context menu.
• If something fails: About → Copy diagnostics, and paste the text when reporting the problem (your home folder is hidden).
• Keys: F1 opens this help.

UPDATES
On start-up the app checks GitHub for a new version and offers to install it. Also in the “Settings” menu. No personal data is sent.

Author, licences and third-party components: “About”.
""",
        "about_text": """PDF Lite {version}
Shrinks PDFs by reducing the size of their images.

AUTHOR
Miguel González Oreiro
© 2026

LICENSE
PDF Lite is free software, distributed under the GNU Affero General Public License version 3 or later (AGPL-3.0-or-later). You may use, study, modify and redistribute it under the terms of that license. The program comes with NO WARRANTY.

Full license text: https://www.gnu.org/licenses/agpl-3.0.html
Source code: {repo}

THIRD-PARTY COMPONENTS
• PyMuPDF {pymupdf} (includes MuPDF) — GNU AGPL-3.0. Reads and compresses the PDFs. It is the reason PDF Lite is released under AGPL-3.0. https://github.com/pymupdf/PyMuPDF
• tkinterdnd2 {dnd} (includes TkDND) — MIT License. Enables drag and drop. https://github.com/Eliav2/tkinterdnd2
• sv-ttk {svttk} — MIT License. Visual theme (Sun Valley). https://github.com/rdbende/Sun-Valley-ttk-theme
• darkdetect {dd} — BSD 3-Clause License. Detects the system light/dark theme. https://github.com/albertosottile/darkdetect
• Python and Tcl/Tk — PSF license and Tcl/Tk BSD-style license. Interpreter and GUI toolkit.
• PyInstaller — GPL-2.0 with an exception allowing programs it packages to be distributed under another license. Only used to build the executables. https://pyinstaller.org

The full notices of these licenses are in THIRD_PARTY_LICENSES.md in the repository and the installer.
""",
    },
}
