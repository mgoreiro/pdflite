# Licencias de terceros

PDF Lite es software libre bajo la **GNU Affero General Public License v3.0 o posterior** (ver [LICENSE](LICENSE)). Esta página resume los componentes de terceros que usa y bajo qué licencia se distribuyen. La misma información está en el botón **Acerca de** de la aplicación.

## Componentes que se distribuyen con la aplicación

| Componente | Para qué se usa | Licencia | Compatible con AGPL-3.0 |
|---|---|---|---|
| [PyMuPDF](https://github.com/pymupdf/PyMuPDF) (incluye [MuPDF](https://mupdf.com)) | Leer, recomprimir y guardar los PDFs | GNU AGPL-3.0 (también existe licencia comercial de Artifex) | Sí. Es la razón de que PDF Lite sea AGPL-3.0 |
| [tkinterdnd2](https://github.com/Eliav2/tkinterdnd2) (incluye [TkDND](https://github.com/petasis/tkdnd)) | Arrastrar y soltar archivos | MIT (TkDND: licencia tipo BSD) | Sí |
| [sv-ttk](https://github.com/rdbende/Sun-Valley-ttk-theme) (tema Sun Valley) | Aspecto moderno de la interfaz | MIT | Sí |
| [darkdetect](https://github.com/albertosottile/darkdetect) | Detectar el tema claro u oscuro del sistema | BSD de 3 cláusulas | Sí |
| [Python](https://www.python.org) y Tkinter | Intérprete y ventana | PSF License | Sí |
| [Tcl/Tk](https://www.tcl.tk) | Motor gráfico de Tkinter | Licencia tipo BSD de Tcl/Tk | Sí |
| [PyInstaller](https://pyinstaller.org) (cargador incluido en los ejecutables) | Empaquetar los ejecutables | GPL-2.0 o posterior con excepción para programas empaquetados | Sí. La excepción permite distribuir bajo otra licencia |

## Herramientas de desarrollo (no se distribuyen)

| Herramienta | Uso | Licencia |
|---|---|---|
| [Inno Setup](https://jrsoftware.org/isinfo.php) | Generar el instalador de Windows | Licencia propia de Inno Setup (gratuita, incluso para uso comercial) |
| [Pillow](https://python-pillow.org) | Generar los iconos con `tools/make_icons.py` | MIT-CMU (HPND) |
| [pytest](https://pytest.org) | Pruebas automáticas | MIT |

## Aviso sobre redistribución

Si quieres redistribuir PDF Lite bajo una licencia no libre, necesitarías una licencia comercial de PyMuPDF a Artifex, porque AGPL-3.0 exige que cualquier programa que incluya PyMuPDF se publique bajo AGPL-3.0, incluido el acceso al código fuente para quien lo use a través de una red.

El código fuente de PDF Lite está en https://github.com/mgoreiro/pdflite.

Comprobado con los metadatos de los paquetes el 26-12-2026.
