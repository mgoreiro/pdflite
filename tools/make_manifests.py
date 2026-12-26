"""Genera, para una release, el manifiesto de Scoop y los de winget a partir de los archivos
publicados. Uso: python tools/make_manifests.py <versión> <carpeta con los archivos>

Salida en esa carpeta: pdflite.json (Scoop) y PDFLite-winget-manifest.zip (winget)."""
import hashlib
import json
import os
import sys
import zipfile

REPO = "mgoreiro/pdflite"
ID = "MiguelGonzalezOreiro.PDFLite"


def sha(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main(version: str, folder: str) -> None:
    base = f"https://github.com/{REPO}/releases/download/v{version}"
    portable = os.path.join(folder, "PDFLite-windows-x64.exe")
    setup = os.path.join(folder, "PDFLite-setup-x64.exe")

    scoop = {
        "version": version,
        "description": "Reduce el peso de los PDFs reduciendo sus imágenes / Shrinks PDF files",
        "homepage": f"https://github.com/{REPO}",
        "license": "AGPL-3.0-or-later",
        "architecture": {"64bit": {"url": f"{base}/PDFLite-windows-x64.exe#/PDFLite.exe",
                                   "hash": sha(portable)}},
        "shortcuts": [["PDFLite.exe", "PDF Lite"]],
        "checkver": "github",
        "autoupdate": {"architecture": {"64bit": {
            "url": f"https://github.com/{REPO}/releases/download/v$version/PDFLite-windows-x64.exe#/PDFLite.exe"}}},
    }
    with open(os.path.join(folder, "pdflite.json"), "w", encoding="utf-8") as f:
        json.dump(scoop, f, indent=2, ensure_ascii=False)

    head = f"PackageIdentifier: {ID}\nPackageVersion: {version}\n"
    files = {
        f"{ID}.yaml": head + "DefaultLocale: es-ES\nManifestType: version\nManifestVersion: 1.6.0\n",
        f"{ID}.installer.yaml": head + (
            "MinimumOSVersion: 10.0.0.0\nInstallerType: inno\n"
            "InstallModes:\n- interactive\n- silent\n- silentWithProgress\n"
            "UpgradeBehavior: install\nInstallers:\n- Architecture: x64\n"
            f"  InstallerUrl: {base}/PDFLite-setup-x64.exe\n"
            f"  InstallerSha256: {sha(setup).upper()}\n"
            "ManifestType: installer\nManifestVersion: 1.6.0\n"),
        f"{ID}.locale.es-ES.yaml": head + (
            "PackageLocale: es-ES\nPublisher: Miguel González Oreiro\n"
            "PublisherUrl: https://github.com/mgoreiro\nPackageName: PDF Lite\n"
            f"PackageUrl: https://github.com/{REPO}\nLicense: AGPL-3.0-or-later\n"
            f"LicenseUrl: https://github.com/{REPO}/blob/main/LICENSE\n"
            "ShortDescription: Reduce el peso de tus PDFs reduciendo sus imágenes\n"
            "Moniker: pdflite\nTags:\n- pdf\n- compresor\n- compress\n"
            "ManifestType: defaultLocale\nManifestVersion: 1.6.0\n"),
    }
    with zipfile.ZipFile(os.path.join(folder, "PDFLite-winget-manifest.zip"), "w", zipfile.ZIP_DEFLATED) as z:
        for name, text in files.items():
            z.writestr(f"{ID}/{version}/{name}", text.encode("utf-8"))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
