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

> El ahorro depende del PDF: con muchas imágenes grandes puede superar el 90 %; con un PDF ya optimizado o casi solo texto será pequeño.

## Uso

1. Descarga el ejecutable de tu sistema desde *Releases*: en Windows, el instalador PDFLite-setup-x64.exe o el portable PDFLite-windows-x64.exe; en Linux, PDFLite-linux-x64.tar.gz. En macOS, por ahora, ejecuta desde el código (ver abajo); el ejecutable de macOS llegará en una próxima versión.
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
| `app.py` | Interfaz gráfica (Tkinter) y ayuda |
| `compressor.py` | Motor de compresión (PyMuPDF) |
| `requirements.txt` | Dependencias |
| `.github/workflows/build.yml` | Compilación multiplataforma |

## Licencia

© 2026 Miguel González Oreiro &lt;mgoreiro@gmail.com&gt;

Software libre bajo la licencia **GNU Affero General Public License v3.0 o posterior** (ver [LICENSE](LICENSE)). Se eligió AGPL porque PyMuPDF, que realiza la compresión, es AGPL-3.0. Las licencias de las dependencias están en [THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md).
