"""Ejecuta un binario de PDF Lite con --selftest y comprueba que responde «ok».
Uso: python tools/run_selftest.py <ejecutable> [timeout_s]"""
import os
import subprocess
import sys
import tempfile

exe = sys.argv[1]
timeout = int(sys.argv[2]) if len(sys.argv) > 2 else 180
out = os.path.join(tempfile.mkdtemp(), "selftest.txt")
try:
    proc = subprocess.run([exe, "--selftest", out], timeout=timeout)
except subprocess.TimeoutExpired:
    sys.exit(f"TIMEOUT tras {timeout}s: {exe}")
result = open(out, encoding="utf-8").read() if os.path.exists(out) else "(sin resultado)"
print(f"{exe}: código {proc.returncode}, resultado: {result}")
sys.exit(0 if proc.returncode == 0 and result == "ok" else 1)
