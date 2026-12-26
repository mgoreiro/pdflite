# PDF Lite

Aplicación de escritorio, sencilla y gratuita, para **aligerar PDFs** reduciendo el tamaño de sus imágenes. Funciona en Windows, Linux y macOS.

## Características

- Aligera varios PDFs **a la vez** (en procesos independientes, aprovechando varios núcleos).
- Interfaz moderna con **tema claro u oscuro** (automático según el sistema) en **español e inglés**.
- Arrastrar y soltar archivos o carpetas (se buscan PDFs también en las subcarpetas). También acepta PDFs por línea de comandos o con «Abrir con»; si ya hay una ventana abierta, los archivos se añaden a ella (una sola instancia).
- Cuatro niveles de compresión y un modo de **tamaño máximo**:

  | Nivel | Imágenes | Uso |
  |---|---|---|
  | Baja | 150 ppp, calidad 85 | Casi sin pérdida visible |
  | Media (recomendada) | 110 ppp, calidad 70 | Equilibrio |
  | Alta | 72 ppp, calidad 50 | Archivo mucho menor |
  | Extrema (escala de grises) | 60 ppp, calidad 35, sin color | Solo importa el tamaño |
  | Tamaño máximo | Prueba los niveles de menos a más agresivo | «Que pese menos de N MB» |

- **Vista previa**: una página antes y después de aligerarla, con el nivel y la página que elijas.
- **Estimar tamaños**: calcula cuánto pesaría un PDF con cada nivel, sin guardar nada.
- **Nivel por archivo** (clic derecho) y **perfiles** guardables («Escaneos», «Fotos»…).
- Detecta si cada PDF parece un **escaneado**, texto o mixto, y avisa si eliges un nivel que dejaría ilegible un escaneado.
- Clic derecho: abrir el PDF, mostrarlo en su carpeta, quitarlo. Al terminar, botón **Abrir carpeta**.
- **Quitar metadatos** (autor, título, programa creador…).
- **Reemplazar el original** (opcional): el aligerado ocupa su lugar y el original se guarda como `nombre_original.pdf`.
- **PDFs con contraseña**: la pide al añadirlos y el resultado conserva la protección.
- **Cancelar** en cualquier momento: se detiene al instante y no deja archivos a medias.
- **Diagnóstico**: registro de errores y botón «Copiar diagnóstico» en *Acerca de* para reportar problemas (se oculta tu carpeta personal).
- Recuerda tus ajustes entre sesiones.
- El instalador de Windows puede añadir **«Aligerar con PDF Lite»** al menú contextual de los PDF (si seleccionas varios a la vez, Windows abre una ventana por archivo).

- Por defecto no modifica el original: guarda `nombre_ligero.pdf` junto a él o en la carpeta que elijas.
- Si no consigue reducir un PDF, conserva el original.
- Ayuda integrada (menú **Ajustes** o **F1**).
- **Avisa de nuevas versiones**: al arrancar consulta en GitHub si hay una release más reciente y te ofrece actualizar (en Windows descarga el instalador, **verifica su SHA-256** contra el `SHA256SUMS` de la release y lo ejecuta; en Linux y macOS abre la página de descarga). Solo hace una petición de lectura a la API pública de GitHub y no envía datos tuyos. También en el menú **Ajustes → Buscar actualizaciones**.
- **Acerca de** (menú Ajustes) con el autor, la versión, la licencia y las licencias de los componentes de terceros.

> El ahorro depende del PDF: con muchas imágenes grandes puede superar el 90 %; con un PDF ya optimizado o casi solo texto será pequeño.

## Uso

1. Descarga el ejecutable de tu sistema desde *Releases*:
   - **Windows:** instalador `PDFLite-setup-x64.exe` (arranca más rápido) o portable `PDFLite-windows-x64.exe`. Con Scoop: `scoop install https://github.com/mgoreiro/pdflite/releases/latest/download/pdflite.json`.
   - **Linux:** `PDFLite-linux-amd64.deb` (`sudo apt install ./PDFLite-linux-amd64.deb`) o `PDFLite-linux-x64.tar.gz` (`tar xzf …` y `./PDFLite/PDFLite`).
   - **macOS:** `.dmg` (arrastra la app a Aplicaciones) o `.zip`; `intel` para procesadores Intel, `arm64` para Apple Silicon (M1 o posterior).
   - Las sumas SHA-256 están en `SHA256SUMS`.
2. Ábrelo, añade o arrastra tus PDFs, elige el nivel y pulsa **Aligerar**.

Aviso: los ejecutables no están firmados, por lo que Windows (SmartScreen) y macOS (Gatekeeper) pueden mostrar una advertencia la primera vez. En macOS, clic derecho → Abrir.

## Ejecutar desde el código

Requiere Python 3.9 o superior (con Tkinter; en Debian/Ubuntu: `sudo apt install python3-tk`).

```bash
pip install -r requirements.txt
python app.py
```

Pruebas automáticas (motor, procesos, ajustes, textos, versiones, instancia única y la interfaz completa; en Linux se ejecutan bajo Xvfb):

```bash
pip install -r requirements-dev.txt
python -m pytest -q tests
```

## Generar los ejecutables

PyInstaller no compila de forma cruzada, así que el flujo [`build.yml`](.github/workflows/build.yml) de GitHub Actions construye en Windows, Linux y macOS. Se lanza a mano (*Run workflow*) o al subir una etiqueta `v*`.

En local, para tu propio sistema:

```bash
pyinstaller --noconfirm --onedir --windowed --collect-all tkinterdnd2 --collect-all sv_ttk --name PDFLite app.py
```

Cada binario se autocomprueba en CI (`PDFLite --selftest <archivo>` abre la ventana, aplica el tema y comprime con procesos hijo) antes de empaquetarse. La CI también genera el `.deb`, los `.dmg`, `SHA256SUMS` y los manifiestos de Scoop y winget (`tools/make_manifests.py`). El manifiesto de winget (`PDFLite-winget-manifest.zip`) está **sin validar** y requiere enviarlo tú como PR a [winget-pkgs](https://github.com/microsoft/winget-pkgs). Dependabot vigila semanalmente las dependencias y las acciones.

La versión sale de [`_version.py`](_version.py); en CI se sustituye por la de la etiqueta (`vX.Y.Z`), y las notas de la release se generan con [`tools/release_notes.sh`](tools/release_notes.sh) a partir de los commits. Antes de compilar, el flujo ejecuta las pruebas (`tests.yml`).

## Estructura

| Archivo | Contenido |
|---|---|
| `app.py` | Interfaz gráfica (Tkinter con tema Sun Valley), ayuda y «Acerca de» |
| `compressor.py` | Motor de compresión (PyMuPDF): niveles, tamaño máximo, metadatos, contraseñas, análisis y vista previa |
| `jobs.py` | Ejecuta las compresiones en procesos independientes (paralelo y cancelable al instante) |
| `instance.py` | Instancia única (las demás ventanas envían sus PDFs a la primera) |
| `diag.py` | Registro de errores y texto de diagnóstico |
| `settings.py` | Ajustes del usuario (JSON en su carpeta de configuración) |
| `i18n.py` | Textos en español e inglés |
| `_version.py` | Versión de la aplicación |
| `tests/` | Pruebas automáticas (pytest) |
| `updater.py` | Comprobación de actualizaciones (API de releases de GitHub) |
| `installer.iss` | Instalador de Windows (Inno Setup) |
| `assets/` | Iconos de la aplicación (`icon.png`, `icon.ico`, `icon.icns`) |
| `tools/` | `make_icons.py` (iconos, requiere Pillow), `make_deb.sh`, `make_manifests.py`, `release_notes.sh`, `run_selftest.py` |
| `requirements.txt`, `requirements-dev.txt` | Dependencias (y de pruebas) |
| `.github/workflows/` | `build.yml` (compilación y release), `tests.yml` (pruebas en Linux y Windows) y `dependabot.yml` |
| `LICENSE`, `THIRD_PARTY_LICENSES.md` | Licencia del proyecto y de los componentes de terceros |

## Licencia

© 2026 Miguel González Oreiro &lt;mgoreiro@gmail.com&gt;

PDF Lite es software libre bajo la licencia **GNU Affero General Public License v3.0 o posterior** (AGPL-3.0-or-later). Puedes usarlo, estudiarlo, modificarlo y redistribuirlo según sus términos; el texto completo está en [LICENSE](LICENSE). Se ofrece **sin ninguna garantía**.

Se eligió AGPL porque PyMuPDF, que realiza la compresión, es AGPL-3.0: cualquier programa que lo incluya debe publicarse bajo esa licencia.

### Componentes de terceros

| Componente | Licencia |
|---|---|
| PyMuPDF (incluye MuPDF) | GNU AGPL-3.0 |
| tkinterdnd2 (incluye TkDND) | MIT |
| sv-ttk (tema Sun Valley) | MIT |
| darkdetect | BSD de 3 cláusulas |
| Python y Tcl/Tk | PSF y licencia tipo BSD |
| PyInstaller (cargador en los ejecutables) | GPL-2.0 con excepción para programas empaquetados |

Detalles y herramientas de desarrollo en [THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md). Esta información también está dentro de la aplicación, en **Acerca de**.
