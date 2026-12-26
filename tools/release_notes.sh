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
Licencia AGPL-3.0 o posterior. Ejecutables sin firmar.
- **Windows:** `PDFLite-setup-x64.exe` (instalador) o `PDFLite-windows-x64.exe` (portable, sin instalar). Si SmartScreen avisa: Más información, Ejecutar de todos modos.
- **Linux:** descomprime con `tar xzf PDFLite-linux-x64.tar.gz` y ejecuta `./PDFLite`.
- **macOS:** `PDFLite-macos-intel.zip` (Intel) o `PDFLite-macos-arm64.zip` (Apple Silicon, M1 o posterior). Descomprime y clic derecho en PDFLite.app, Abrir.
EOF