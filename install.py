"""
One-time setup for AquaAlert. Works on Windows, macOS and Linux.

    python install.py

It does the setup steps for you:
  1. create a virtual environment (venv)
  2. install the packages in requirements.txt
  3. create the .env settings file from .env.example (with a new secret key)
  4. create the database (migrate)
  5. load the demo data (seed_demo)
"""
import secrets
import shutil
import subprocess
import sys
import venv
from pathlib import Path

ROOT = Path(__file__).resolve().parent
VENV = ROOT / "venv"
PY = VENV / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")


def step(n, text):
    print(f"\n[{n}/5] {text}", flush=True)


def run(*args):
    subprocess.run([str(PY), *args], cwd=ROOT, check=True)


def main():
    if sys.version_info < (3, 10):
        sys.exit("Python 3.10 or newer is needed. Download it from https://www.python.org/downloads/")

    step(1, "Creating virtual environment")
    if PY.exists():
        print("  venv already exists - skipping")
    else:
        venv.create(VENV, with_pip=True)

    step(2, "Installing packages (this can take a minute)")
    run("-m", "pip", "install", "--disable-pip-version-check", "-q", "-r", "requirements.txt")

    step(3, "Creating the .env settings file")
    env = ROOT / ".env"
    if env.exists():
        print("  .env already exists - keeping it")
    else:
        shutil.copy(ROOT / ".env.example", env)
        text = env.read_text(encoding="utf-8").replace("change-me-to-a-long-random-string", secrets.token_urlsafe(50))
        env.write_text(text, encoding="utf-8")

    step(4, "Creating the database")
    run("manage.py", "migrate", "--noinput")

    step(5, "Loading demo data")
    run("manage.py", "seed_demo")

    print("\nSetup complete. Start AquaAlert with:\n\n    python run.py\n")


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as exc:
        sys.exit(f"\nA step failed (exit code {exc.returncode}). Read the message above, fix it, and run install.py again.")
