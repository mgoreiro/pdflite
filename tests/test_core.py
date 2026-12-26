# PDF Lite - aligera PDFs.
# Copyright (C) 2026 Miguel González Oreiro
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Pruebas del motor, los ajustes, los textos y el comprobador de versiones (sin interfaz)."""
import os
import re
import sys

import pymupdf
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import compressor  # noqa: E402
import i18n  # noqa: E402
import settings  # noqa: E402
import updater  # noqa: E402


def make_pdf(path, pages=2, password=None, meta=None):
    """PDF con una imagen grande por página (degradado: comprimible pero no trivial)."""
    w, h = 1400, 1000
    row = bytes((x * 255 // w + (x * 7) % 31) % 256 for x in range(w) for _ in range(3))
    doc = pymupdf.open()
    for i in range(pages):
        page = doc.new_page()
        pix = pymupdf.Pixmap(pymupdf.csRGB, w, h, row * h, False)
        page.insert_image(page.rect, pixmap=pix)
        page.insert_text((72, 72), f"Pagina {i + 1}")
    if meta:
        doc.set_metadata(meta)
    kw = {}
    if password:
        kw = dict(encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw=password, owner_pw=password)
    doc.save(path, **kw)
    doc.close()
    return str(path)


@pytest.fixture(scope="module")
def sample(tmp_path_factory):
    return make_pdf(tmp_path_factory.mktemp("pdf") / "demo.pdf")


def pages(path, pw=None):
    d = pymupdf.open(path)
    if pw:
        d.authenticate(pw)
    n = d.page_count
    d.close()
    return n


def test_presets_reduce_and_keep_pages(sample, tmp_path):
    before = os.path.getsize(sample)
    sizes = []
    for level in compressor.ORDER:
        dst = tmp_path / f"{level}.pdf"
        r = compressor.compress(sample, str(dst), level)
        assert r.size_before == before
        assert r.size_after == os.path.getsize(dst) <= before
        assert pages(dst) == 2
        sizes.append(r.size_after)
    assert sizes == sorted(sizes, reverse=True), "cada nivel debe pesar igual o menos que el anterior"
    assert sizes[-1] < before * 0.5


def test_original_untouched_and_kept_when_no_gain(tmp_path, monkeypatch):
    src = tmp_path / "a.pdf"
    make_pdf(src, pages=1)
    raw = src.read_bytes()

    def bigger(s, d, preset, password, strip, progress=None):       # simula un PDF que ya no se puede reducir
        with open(d, "wb") as f:
            f.write(raw + b"0" * 100)
        return os.path.getsize(d)

    monkeypatch.setattr(compressor, "_render", bigger)
    dst = tmp_path / "out.pdf"
    r = compressor.compress(str(src), str(dst), "medium")
    assert src.read_bytes() == raw
    assert r.size_after == r.size_before
    assert dst.read_bytes() == raw


def test_original_never_modified(sample, tmp_path):
    raw = open(sample, "rb").read()
    compressor.compress(sample, str(tmp_path / "x.pdf"), "extreme")
    assert open(sample, "rb").read() == raw


def test_target_size_picks_gentlest_level_that_fits(sample, tmp_path):
    sizes = compressor.estimate(sample)
    assert set(sizes) == set(compressor.ORDER)
    goal = (sizes["medium"] + sizes["low"]) // 2 if sizes["low"] > sizes["medium"] else sizes["medium"] + 1
    dst = tmp_path / "t.pdf"
    r = compressor.compress(sample, str(dst), compressor.TARGET, target_bytes=goal)
    assert r.target_met is True and r.size_after <= goal
    assert r.preset_used in compressor.ORDER[1:]  # "low" no cabe en esa meta


def test_target_unreachable_keeps_smallest(sample, tmp_path):
    dst = tmp_path / "t.pdf"
    r = compressor.compress(sample, str(dst), compressor.TARGET, target_bytes=10)
    assert r.target_met is False
    assert r.preset_used == "extreme"
    # El mismo PDF puede diferir unos bytes entre ejecuciones (identificadores internos).
    assert abs(r.size_after - compressor.estimate(sample)["extreme"]) <= 256


def test_target_already_satisfied_copies_original(sample, tmp_path):
    dst = tmp_path / "t.pdf"
    r = compressor.compress(sample, str(dst), compressor.TARGET, target_bytes=os.path.getsize(sample) * 2)
    assert r.target_met is True and r.size_after == r.size_before


def test_cancel_in_target_mode(sample, tmp_path):
    with pytest.raises(compressor.Cancelled):
        compressor.compress(sample, str(tmp_path / "c.pdf"), compressor.TARGET, target_bytes=10,
                            cancel=lambda: True)


def test_password_flow(tmp_path):
    src = make_pdf(tmp_path / "secret.pdf", pages=1, password="s3cret")
    assert compressor.needs_password(src)
    assert not compressor.check_password(src, "mal")
    assert compressor.check_password(src, "s3cret")
    with pytest.raises(compressor.PasswordError):
        compressor.compress(src, str(tmp_path / "o.pdf"), "medium")
    with pytest.raises(compressor.PasswordError):
        compressor.compress(src, str(tmp_path / "o.pdf"), "medium", password="mal")
    r = compressor.compress(src, str(tmp_path / "o.pdf"), "medium", password="s3cret")
    assert r.size_after > 0
    assert pages(tmp_path / "o.pdf", "s3cret") == 1


def test_strip_metadata(tmp_path):
    src = make_pdf(tmp_path / "m.pdf", pages=1, meta={"author": "Fulano", "title": "Secreto"})
    dst = tmp_path / "o.pdf"
    compressor.compress(src, str(dst), "medium", strip_meta=True)
    d = pymupdf.open(str(dst))
    assert not d.metadata.get("author") and not d.metadata.get("title")
    d.close()
    dst2 = tmp_path / "o2.pdf"
    compressor.compress(src, str(dst2), "medium")
    d = pymupdf.open(str(dst2))
    assert d.metadata.get("author") == "Fulano"
    d.close()


def test_replace_original_makes_backup(tmp_path):
    src = tmp_path / "a.pdf"
    src.write_bytes(b"original")
    new = tmp_path / "a_ligero.pdf"
    new.write_bytes(b"ligero")
    backup = compressor.replace_original(str(src), str(new))
    assert os.path.basename(backup) == "a_original.pdf"
    assert src.read_bytes() == b"ligero" and open(backup, "rb").read() == b"original"
    assert not new.exists()
    # segunda vez: no pisa la copia anterior
    new.write_bytes(b"otro")
    backup2 = compressor.replace_original(str(src), str(new))
    assert backup2 != backup and open(backup, "rb").read() == b"original"


def test_default_output():
    assert compressor.default_output(os.path.join("x", "a.pdf")) == os.path.join("x", "a_ligero.pdf")


# --- ajustes -------------------------------------------------------------------------
def test_settings_roundtrip_and_validation(tmp_path):
    p = str(tmp_path / "s.json")
    assert settings.load(p) == settings.DEFAULTS
    data = dict(settings.DEFAULTS, preset="high", outdir="C:/x", replace=True, target_mb=3.5)
    settings.save(data, p)
    assert settings.load(p) == data
    (tmp_path / "s.json").write_text('{"preset": 5, "replace": "si", "otra": 1}', encoding="utf-8")
    assert settings.load(p) == settings.DEFAULTS          # tipos inválidos o claves ajenas se ignoran
    (tmp_path / "s.json").write_text("no es json", encoding="utf-8")
    assert settings.load(p) == settings.DEFAULTS


# --- textos --------------------------------------------------------------------------
def test_languages_have_same_keys():
    assert set(i18n.TEXT["es"]) == set(i18n.TEXT["en"])


def test_every_key_used_in_app_exists():
    src = open(os.path.join(ROOT, "app.py"), encoding="utf-8").read()
    used = set(re.findall(r'\bt\("([a-z_0-9]+)"', src)) - {"level_", "theme_", "kind_"}
    used |= {f"level_{lv}" for lv in compressor.ORDER} | {f"theme_{x}" for x in ("auto", "light", "dark")} \
        | {f"kind_{x}" for x in ("scan", "text", "mixed")} | {"level_target"}
    assert used <= set(i18n.TEXT["es"]), used - set(i18n.TEXT["es"])


@pytest.mark.parametrize("code", ["es", "en"])
def test_formatted_texts_render(code):
    i18n.set_lang(code)
    try:
        assert "1.2.3" in i18n.t("help_text", version="1.2.3")
        assert "9.9" in i18n.t("about_text", version="1.2.3", repo="r", pymupdf="9.9", dnd="1", svttk="2", dd="3")
        i18n.t("status_done", n=1, before="1 MB", after="1 MB", pct=0.0)
        i18n.t("upd_self", new="2", version="1", notes="n")
    finally:
        i18n.set_lang("es")


# --- versiones ------------------------------------------------------------------------
@pytest.mark.parametrize("a,b", [("v1.0.10", "1.0.9"), ("1.1.0", "1.0.99"), ("2.0", "1.9.9"), ("v1.0.3", "1.0.2")])
def test_version_ordering(a, b):
    assert updater.parse_version(a) > updater.parse_version(b)


def test_version_parsing_edge_cases():
    assert updater.parse_version("v1.2.3") == (1, 2, 3)
    assert updater.parse_version("1.2.3-beta") == (1, 2, 3)
    assert updater.parse_version("basura") == ()


def test_version_file_matches_format():
    import _version
    assert re.fullmatch(r"\d+\.\d+\.\d+", _version.__version__)

def test_launch_env_drops_pyinstaller_variables():
    env = updater.clean_env({"PATH": "x", "_PYI_APPLICATION_HOME_DIR": "C:/Temp/_MEI1",
                             "_PYI_ARCHIVE_FILE": "a", "_PYI_PARENT_PROCESS_LEVEL": "0", "_MEIPASS2": "m"})
    assert env["PATH"] == "x"
    assert not [k for k in env if k.startswith("_PYI_") or k == "_MEIPASS2"]
    assert env["PYINSTALLER_RESET_ENVIRONMENT"] == "1"

def test_progress_is_monotonic_and_ends_at_one(sample, tmp_path):
    seen = []
    compressor.compress(sample, str(tmp_path / "p.pdf"), "medium", progress=seen.append)
    assert seen == sorted(seen) and seen[-1] == 1.0 and seen[0] < 0.5
    seen.clear()
    compressor.compress(sample, str(tmp_path / "p2.pdf"), compressor.TARGET, target_bytes=10,
                        progress=seen.append)
    assert seen == sorted(seen) and seen[-1] == 1.0


def make_scan(path):
    """Página que es solo una imagen a toda página, sin texto (como un escáner)."""
    doc = pymupdf.open()
    page = doc.new_page()
    pix = pymupdf.Pixmap(pymupdf.csRGB, 600, 800, bytes([200, 200, 200]) * (600 * 800), False)
    page.insert_image(page.rect, pixmap=pix)
    doc.save(str(path))
    doc.close()
    return str(path)


def test_analyze_kinds(tmp_path, sample):
    assert compressor.analyze(make_scan(tmp_path / "scan.pdf")) == "scan"
    txt = tmp_path / "txt.pdf"
    d = pymupdf.open()
    d.new_page().insert_text((72, 72), "Solo texto " * 10)
    d.save(str(txt))
    d.close()
    assert compressor.analyze(str(txt)) == "text"
    # imagen a toda página + texto encima: no es un escaneado puro
    assert compressor.analyze(sample) == "mixed"


def test_preview_returns_pngs_and_smaller_page(sample):
    r = compressor.preview(sample, "high", page=1, width=300)
    assert r["orig_png"][:4] == b"\x89PNG" and r["new_png"][:4] == b"\x89PNG"
    assert r["pages"] == 2 and r["page"] == 1
    assert r["new_size"] < r["orig_size"]
    assert compressor.preview(sample, "low", page=99)["page"] == 1     # página fuera de rango se acota

# --- verificación de la actualización ---------------------------------------------------
def test_parse_sums_formats():
    h1, h2 = "a" * 64, "B" * 64
    text = f"{h1}  PDFLite-windows-x64.exe\n{h2} *PDFLite-setup-x64.exe\nbasura\n"
    assert updater.parse_sums(text, "PDFLite-setup-x64.exe") == h2.lower()
    assert updater.parse_sums(text, "PDFLite-windows-x64.exe") == h1
    assert updater.parse_sums(text, "otro.exe") is None
    assert updater.parse_sums(f"{h1}  out/PDFLite-setup-x64.exe", "PDFLite-setup-x64.exe") == h1


def test_verify_file(tmp_path):
    p = tmp_path / "x.bin"
    p.write_bytes(b"hola")
    good = updater.sha256_file(str(p))
    updater.verify_file(str(p), good.upper())
    with pytest.raises(updater.ChecksumError):
        updater.verify_file(str(p), "0" * 64)


def test_download_rejects_tampered_installer(monkeypatch, tmp_path):
    import io
    payload = b"instalador falso"
    sums = f"{'1' * 64}  PDFLite-setup-x64.exe\n".encode()

    def fake_urlopen(req, timeout=0, context=None):
        url = req.full_url if hasattr(req, "full_url") else req
        return io.BytesIO(sums if url.endswith("SHA256SUMS") else payload)
    monkeypatch.setattr(updater.urllib.request, "urlopen", fake_urlopen)
    monkeypatch.setattr(updater.tempfile, "mkdtemp", lambda prefix="": str(tmp_path))
    with pytest.raises(updater.ChecksumError):
        updater.download_installer("https://github.com/x/y/PDFLite-setup-x64.exe",
                                   "https://github.com/x/y/SHA256SUMS")
    assert not (tmp_path / "PDFLite-setup-x64.exe").exists()     # se borra lo descargado


def test_download_accepts_matching_installer(monkeypatch, tmp_path):
    import hashlib
    import io
    payload = b"instalador bueno"
    sums = f"{hashlib.sha256(payload).hexdigest()}  PDFLite-setup-x64.exe\n".encode()

    def fake_urlopen(req, timeout=0, context=None):
        return io.BytesIO(sums if req.full_url.endswith("SHA256SUMS") else payload)
    monkeypatch.setattr(updater.urllib.request, "urlopen", fake_urlopen)
    monkeypatch.setattr(updater.tempfile, "mkdtemp", lambda prefix="": str(tmp_path))
    path = updater.download_installer("https://github.com/x/y/PDFLite-setup-x64.exe",
                                      "https://github.com/x/y/SHA256SUMS")
    assert open(path, "rb").read() == payload


def test_download_refuses_foreign_hosts():
    with pytest.raises(ValueError):
        updater.download_installer("https://evil.example/PDFLite-setup-x64.exe",
                                   "https://github.com/x/y/SHA256SUMS")


def test_self_update_needs_sums(monkeypatch):
    monkeypatch.setattr(updater.sys, "platform", "win32")
    monkeypatch.setattr(updater.sys, "frozen", True, raising=False)
    full = updater.UpdateInfo("2", "", "u", "https://github.com/i", "https://github.com/s")
    assert updater.can_self_update(full)
    assert not updater.can_self_update(updater.UpdateInfo("2", "", "u", "https://github.com/i", None))
    assert not updater.can_self_update(updater.UpdateInfo("2", "", "u", None, None))

def test_make_manifests(tmp_path):
    import json
    import subprocess
    import zipfile
    (tmp_path / "PDFLite-windows-x64.exe").write_bytes(b"portable")
    (tmp_path / "PDFLite-setup-x64.exe").write_bytes(b"setup")
    subprocess.run([sys.executable, os.path.join(ROOT, "tools", "make_manifests.py"), "9.8.7", str(tmp_path)],
                   check=True)
    scoop = json.loads((tmp_path / "pdflite.json").read_text(encoding="utf-8"))
    assert scoop["version"] == "9.8.7"
    assert scoop["architecture"]["64bit"]["hash"] == updater.sha256_file(str(tmp_path / "PDFLite-windows-x64.exe"))
    assert "v9.8.7/PDFLite-windows-x64.exe" in scoop["architecture"]["64bit"]["url"]
    with zipfile.ZipFile(tmp_path / "PDFLite-winget-manifest.zip") as z:
        names = z.namelist()
        assert len(names) == 3 and all("/9.8.7/" in n for n in names)
        inst = next(z.read(n).decode("utf-8") for n in names if n.endswith(".installer.yaml"))
        assert updater.sha256_file(str(tmp_path / "PDFLite-setup-x64.exe")).upper() in inst

# --- red: TLS y reintento con curl --------------------------------------------------------
def _cert_error():
    import ssl
    import urllib.error
    return urllib.error.URLError(ssl.SSLCertVerificationError(1, "unable to get issuer certificate"))


def test_ssl_context_keeps_verification_and_partial_chain():
    import ssl
    ctx = updater.ssl_context()
    assert ctx.verify_mode == ssl.CERT_REQUIRED and ctx.check_hostname
    assert ctx.verify_flags & ssl.VERIFY_X509_PARTIAL_CHAIN


def test_fetch_falls_back_to_curl_only_on_certificate_errors(monkeypatch, tmp_path):
    calls = []

    def boom(req, timeout=0, context=None):
        raise _cert_error()

    def fake_curl(url, dst, headers, timeout):
        calls.append(url)
        open(dst, "wb").write(b"desde curl")
    monkeypatch.setattr(updater.urllib.request, "urlopen", boom)
    monkeypatch.setattr(updater, "_curl_get", fake_curl)
    dst = tmp_path / "x"
    updater.fetch("https://github.com/a/b", str(dst))
    assert calls == ["https://github.com/a/b"] and dst.read_bytes() == b"desde curl"


def test_fetch_does_not_hide_other_errors(monkeypatch, tmp_path):
    import urllib.error
    called = []

    def http404(req, timeout=0, context=None):
        raise urllib.error.HTTPError("https://github.com/x", 404, "no", {}, None)
    monkeypatch.setattr(updater.urllib.request, "urlopen", http404)
    monkeypatch.setattr(updater, "_curl_get", lambda *a: called.append(a))
    with pytest.raises(urllib.error.HTTPError):
        updater.fetch("https://github.com/x", str(tmp_path / "y"))
    assert not called                                     # un 404 no es un problema de certificado


def test_fetch_limit(monkeypatch, tmp_path):
    import io
    monkeypatch.setattr(updater.urllib.request, "urlopen",
                        lambda req, timeout=0, context=None: io.BytesIO(b"x" * 5000))
    with pytest.raises(ValueError):
        updater.fetch("https://github.com/x", str(tmp_path / "y"), limit=1000)


def test_check_latest_reports_new_version_even_through_curl_fallback(monkeypatch):
    import json as _json

    def boom(req, timeout=0, context=None):
        raise _cert_error()

    def fake_curl(url, dst, headers, timeout):
        open(dst, "w", encoding="utf-8").write(_json.dumps({
            "tag_name": "v9.9.9", "body": "n", "html_url": "https://github.com/x/releases/tag/v9.9.9",
            "assets": [{"name": "PDFLite-setup-x64.exe", "browser_download_url": "https://github.com/i"},
                       {"name": "SHA256SUMS", "browser_download_url": "https://github.com/s"}]}))
    monkeypatch.setattr(updater.urllib.request, "urlopen", boom)
    monkeypatch.setattr(updater, "_curl_get", fake_curl)
    info = updater.check_latest("1.0.0")
    assert info and info.version == "9.9.9" and info.sums_url == "https://github.com/s"
    assert updater.check_latest("9.9.9") is None