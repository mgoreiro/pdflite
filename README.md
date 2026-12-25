# PDF Lite

Aplicación de escritorio, sencilla y gratuita, para **aligerar PDFs** reduciendo el tamaño de sus imágenes. Funciona en Windows, Linux y macOS.

## Características

- Aligera uno o varios PDFs a la vez.
- Arrastrar y soltar archivos o carpetas.
- Cuatro niveles de compresión:

  | Nivel | Imágenes | Uso |
  |---|---|---|
  | Baja | 150 ppp, calidad 85 | Casi sin pérdida visible |
  | Media (recomendada) | 110 ppp, calidad 70 | Equilibrio |
  | Alta | 72 ppp, calidad 50 | Archivo mucho menor |
  | Extrema (escala de grises) | 60 ppp, calidad 35, sin color | Solo importa el tamaño |

- No modifica nunca el original: guarda `nombre_ligero.pdf` junto a él o en la carpeta que elijas.
- Si no consigue reducir un PDF, conserva el original.
- Botón de ayuda integrado (también con **F1**).
- **Avisa de nuevas versiones**: al arrancar consulta en GitHub si hay una release más reciente y te ofrece actualizar (en Windows descarga y ejecuta el instalador; en Linux y macOS abre la página de descarga). Solo hace una petición de lectura a la API pública de GitHub y no envía datos tuyos. También está el botón **Buscar actualizaciones**.
- Botón **Acerca de** con el autor, la versión, la licencia y las licencias de los componentes de terceros.

> El ahorro depende del PDF: con muchas imágenes grandes puede superar el 90 %; con un PDF ya optimizado o casi solo texto será pequeño.

## Uso

1. Descarga el ejecutable de tu sistema desde *Releases*. Windows: instalador `PDFLite-setup-x64.exe` o portable `PDFLite-windows-x64.exe`. Linux: `PDFLite-linux-x64.tar.gz`. macOS: `PDFLite-macos-intel.zip` (Intel) o `PDFLite-macos-arm64.zip` (Apple Silicon, M1 o posterior).
2. Ábrelo, añade o arrastra tus PDFs, elige el nivel y pulsa **Aligerar**.

Aviso: los ejecutables no están firmados, por lo que Windows (SmartScreen) y macOS (Gatekeeper) pueden mostrar una advertencia la primera vez. En macOS, clic derecho → Abrir.

## Ejecutar desde el código

Requiere Python 3.9 o superior (con Tkinter; en Debian/Ubuntu: `sudo apt install python3-tk`).

```bash
pip install -r requirements.txt
python app.py
```

## Generar los ejecutables

PyInstaller no compila de forma cruzada, así que el flujo [`build.yml`](.github/workflows/build.yml) de GitHub Actions construye en Windows, Linux y macOS. Se lanza a mano (*Run workflow*) o al subir una etiqueta `v*`.

En local, para tu propio sistema:

```bash
pyinstaller --noconfirm --onefile --windowed --collect-all tkinterdnd2 --name PDFLite app.py
```

## Estructura

| Archivo | Contenido |
|---|---|
| `app.py` | Interfaz gráfica (Tkinter), ayuda y «Acerca de» |
| `compressor.py` | Motor de compresión (PyMuPDF) |
| `updater.py` | Comprobación de actualizaciones (API de releases de GitHub) |
| `installer.iss` | Instalador de Windows (Inno Setup) |
| `assets/` | Iconos de la aplicación (`icon.png`, `icon.ico`, `icon.icns`) |
| `tools/make_icons.py` | Genera los iconos (requiere Pillow) |
| `requirements.txt` | Dependencias |
| `.github/workflows/build.yml` | Compilación multiplataforma |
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
| Python y Tcl/Tk | PSF y licencia tipo BSD |
| PyInstaller (cargador en los ejecutables) | GPL-2.0 con excepción para programas empaquetados |

Detalles y herramientas de desarrollo en [THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md). Esta información también está dentro de la aplicación, en el botón **Acerca de**.
