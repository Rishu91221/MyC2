"""
run_dev.py — one-shot dev bootstrap + server.

Usage:
    python run_dev.py

This version detects an already-populated venv and skips the pip install
step in that case. It also tolerates individual packages that fail to
install on new Python versions (e.g. gevent, psycopg2-binary, zstandard
on Python 3.15 without MSVC), rather than aborting the whole run.
"""

import os
import sys
import subprocess
import secrets
import base64
from pathlib import Path

ROOT = Path(__file__).parent.resolve()
VENV = ROOT / ".venv"
ENV_FILE = ROOT / ".env.dev"

IS_WIN = os.name == "nt"
BIN = "Scripts" if IS_WIN else "bin"
EXE = ".exe" if IS_WIN else ""


def run(cmd, **kw):
    printable = " ".join(str(c) for c in cmd) if isinstance(cmd, list) else cmd
    print(f"$ {printable}")
    return subprocess.run(cmd, shell=isinstance(cmd, str),
                          check=True, **kw)


def ensure_venv():
    pip = VENV / BIN / f"pip{EXE}"
    py = VENV / BIN / f"python{EXE}"
    if not VENV.exists():
        print("==> Creating virtualenv")
        run([sys.executable, "-m", "venv", str(VENV)])
    return pip, py


def _have_package(py, module_name: str) -> bool:
    """Return True if `import module_name` succeeds under the venv python."""
    try:
        result = subprocess.run(
            [str(py), "-c", f"import {module_name}"],
            capture_output=True, text=True, timeout=30,
        )
        return result.returncode == 0
    except Exception:
        return False


def install_deps(pip, py):
    # If the three load-bearing packages are already importable, the venv
    # is populated. Do not touch it.
    if _have_package(py, "flask") and \
       _have_package(py, "sqlalchemy") and \
       _have_package(py, "cryptography"):
        print("==> venv already populated, skipping pip install")
        return

    print("==> Installing dependencies (first run ~2-4 min)")
    run([str(pip), "install", "--upgrade", "pip", "-q"])

    # Install from requirements.txt if present, otherwise use the
    # built-in list. Either way, do not abort the whole run if a single
    # package fails to build; collect failures and continue.
    req = ROOT / "requirements.txt"
    if req.exists():
        target = ["-r", str(req)]
    else:
        target = [
            "Flask==3.0.3", "Flask-SQLAlchemy==3.1.1",
            "Flask-Migrate==4.0.7", "Flask-Limiter==3.7.0",
            "Flask-SocketIO==5.3.6", "SQLAlchemy==2.0.31",
            "cryptography==42.0.8", "celery==5.4.0",
            "redis==5.0.7", "requests==2.32.3",
            "qrcode[pil]==7.4.2", "python-socketio==5.11.2",
            "cbor2==5.6.4",
        ]

    try:
        run([str(pip), "install"] + target)
    except subprocess.CalledProcessError:
        print()
        print("!! One or more packages failed to install.")
        print("!! Check the output above. If it is a compiler error on")
        print("!! gevent, psycopg2-binary, zstandard, or cffi, remove the")
        print("!! offending line from requirements.txt and rerun this script.")
        print("!! The server may still start if the failure was not for a")
        print("!! package the server actually imports.")


def write_env():
    if ENV_FILE.exists():
        print(f"==> Keeping existing {ENV_FILE.name}")
        return
    print(f"==> Writing {ENV_FILE.name}")
    k = lambda: base64.b64encode(secrets.token_bytes(32)).decode()
    content = f"""C2_ENV=development
C2_REGION=dev
C2_PUBLIC_URL=http://127.0.0.1:5000

C2_MASTER_KEY={k()}
C2_ROUTE_SEED={k()}
C2_RATCHET_SEED={k()}
C2_AUDIT_SIGN_KEY={k()}

C2_DB_URI=sqlite:///{(ROOT / 'c2_dev.db').as_posix()}
C2_RATELIMIT_STORAGE=memory://
C2_REQUIRE_TLS=0
C2_ATTESTATION_REQUIRED=0

C2_BEACON_MIN=20
C2_BEACON_MAX=1200
C2_BEACON_JITTER=0.40
C2_PAD_ALIGNMENT=1024

C2_DEADMAN_THRESHOLD=3
C2_DEADMAN_TOTAL_SHARES=5
C2_DEADMAN_TIMEOUT=43200
C2_DEADMAN_COMMITMENT=AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=

C2_CHUNK_ROOT={(ROOT / 'chunks').as_posix()}
C2_CHUNK_MAX_TOTAL=536870912

C2_CELERY_BROKER=memory://
C2_CELERY_RESULT=cache+memory://

C2_WEBAUTHN_ORIGIN=http://127.0.0.1:5000
C2_WEBAUTHN_RP_ID=127.0.0.1
"""
    ENV_FILE.write_text(content, encoding="utf-8")
    print(f"    Secrets saved to {ENV_FILE}")


def load_env():
    if not ENV_FILE.exists():
        return
    for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ[k.strip()] = v.strip()


def migrate(py):
    print("==> Running migrations")
    env = os.environ.copy()
    env["FLASK_APP"] = "app"
    run([str(py), "-m", "flask", "db", "upgrade"], env=env)


def create_admin(py):
    print("==> Creating admin operator")
    result = subprocess.run(
        [str(py), "manage.py", "create-operator", "admin", "admin"],
        capture_output=True, text=True)
    print(result.stdout)
    if result.stderr.strip():
        print(result.stderr, file=sys.stderr)
    (ROOT / "admin_key.txt").write_text(result.stdout, encoding="utf-8")
    print("    Saved to admin_key.txt")


def init_deadman(py):
    print("==> Initializing dead-man switch")
    result = subprocess.run(
        [str(py), "manage.py", "deadman-init"],
        capture_output=True, text=True)
    print(result.stdout)
    (ROOT / "deadman_shares.txt").write_text(result.stdout, encoding="utf-8")


def start_server(py):
    print()
    print("=" * 64)
    print("  Server starting at http://127.0.0.1:5000")
    print("  Dashboard:   http://127.0.0.1:5000/ui/login")
    print("  Health:      http://127.0.0.1:5000/healthz")
    print("  Admin key:   ./admin_key.txt")
    print("  Dead-man:    ./deadman_shares.txt")
    print("=" * 64)
    print()
    env = os.environ.copy()
    env["FLASK_APP"] = "app"
    env["FLASK_ENV"] = "development"
    env["FLASK_RUN_PORT"] = "5000"
    os.chdir(ROOT)
    subprocess.run([str(py), "app.py"], env=env)


def main():
    print("=" * 64)
    print("  C2 Dev Bootstrap")
    print("=" * 64)
    pip, py = ensure_venv()
    install_deps(pip, py)
    write_env()
    load_env()
    migrate(py)
    create_admin(py)
    init_deadman(py)
    start_server(py)


if __name__ == "__main__":
    main()
