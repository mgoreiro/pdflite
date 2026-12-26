#!/usr/bin/env bash
# Genera las notas de una release: cambios desde la etiqueta anterior + descargas.
# Uso: tools/release_notes.sh vX.Y.Z
set -euo pipefail
tag="$1"
prev=$(git describe --tags --abbrev=0 --match 'v*' "${tag}^" 2>/dev/null || true)
if [ -n "$prev" ]; then range="${prev}..${tag}"; else range="${tag}"; fi
echo "## Novedades"
git log "$range" --no-merges --pretty='- %s' | grep -v -E '^- (Version |CI:)' || true
cat <<'EOF'

## Descargas
Licencia AGPL-3.0 o posterior. Ejecutables sin firmar. Las sumas SHA-256 de todos los archivos están en `SHA256SUMS` (el actualizador de Windows las comprueba antes de instalar).
- **Windows:** `PDFLite-setup-x64.exe` (instalador) o `PDFLite-windows-x64.exe` (portable, sin instalar). Si SmartScreen avisa: Más información, Ejecutar de todos modos. Con Scoop: `scoop install https://github.com/mgoreiro/pdflite/releases/latest/download/pdflite.json`.
- **Linux:** `PDFLite-linux-amd64.deb` (`sudo apt install ./PDFLite-linux-amd64.deb`) o `PDFLite-linux-x64.tar.gz` (descomprime con `tar xzf` y ejecuta `./PDFLite/PDFLite`).
- **macOS:** `PDFLite-macos-intel.dmg` / `.zip` (Intel) o `PDFLite-macos-arm64.dmg` / `.zip` (Apple Silicon, M1 o posterior). Abre el dmg y arrastra la app a Aplicaciones, o descomprime el zip. La primera vez: clic derecho en PDFLite.app, Abrir.
- **winget:** `PDFLite-winget-manifest.zip` contiene los manifiestos para enviarlos a winget-pkgs (sin validar).
EOF