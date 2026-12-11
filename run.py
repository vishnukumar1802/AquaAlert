"""
Start AquaAlert and open it in the browser. Works on Windows, macOS and Linux.

    python run.py            (http://127.0.0.1:8000)
    python run.py 8080       (use another port)

Press Ctrl+C to stop the server.
"""
import subprocess
import sys
import threading
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PY = ROOT / "venv" / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")


def main():
    if not PY.exists():
        sys.exit("The project is not set up yet. Run this first:\n\n    python install.py\n")
    port = sys.argv[1] if len(sys.argv) > 1 else "8000"
    url = f"http://127.0.0.1:{port}/"
    print(f"Starting AquaAlert at {url}  (press Ctrl+C to stop)")
    threading.Timer(2.5, lambda: webbrowser.open(url)).start()
    try:
        subprocess.run([str(PY), "manage.py", "runserver", f"127.0.0.1:{port}"], cwd=ROOT)
    except KeyboardInterrupt:
        print("\nAquaAlert stopped.")


if __name__ == "__main__":
    main()
