#!/usr/bin/env bash
# Crea un paquete .deb a partir de la carpeta de PyInstaller (modo onedir).
# Uso: tools/make_deb.sh <carpeta dist/PDFLite> <salida.deb> <versión>
set -euo pipefail
src="$1"; out="$2"; ver="${3:-0.0.0}"
ver="$(printf '%s' "$ver" | tr '-' '~')"   # 0.0.0-dev -> 0.0.0~dev (válido en Debian)
root="$(mktemp -d)/pdflite"
mkdir -p "$root/DEBIAN" "$root/opt/pdflite" "$root/usr/bin" "$root/usr/share/applications" "$root/usr/share/pixmaps"
cp -a "$src/." "$root/opt/pdflite/"
ln -s ../../opt/pdflite/PDFLite "$root/usr/bin/pdflite"
cp assets/icon.png "$root/usr/share/pixmaps/pdflite.png"
cat > "$root/usr/share/applications/pdflite.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=PDF Lite
GenericName=PDF compressor
Comment=Reduce el peso de tus PDFs / Make your PDFs smaller
Exec=pdflite %F
Icon=pdflite
Terminal=false
Categories=Office;Utility;
MimeType=application/pdf;
EOF
cat > "$root/DEBIAN/control" <<EOF
Package: pdflite
Version: $ver
Section: utils
Priority: optional
Architecture: amd64
Depends: libc6 (>= 2.35)
Recommends: xdg-utils
Maintainer: Miguel González Oreiro <mgoreiro@users.noreply.github.com>
Homepage: https://github.com/mgoreiro/pdflite
Description: Reduce el peso de los PDFs / Shrinks PDF files
 Aplicación de escritorio para aligerar PDFs reduciendo sus imágenes.
 Licencia AGPL-3.0-or-later.
EOF
chmod -R go-w "$root"
chmod 755 "$root" "$root/DEBIAN"
dpkg-deb --build --root-owner-group "$root" "$out"
