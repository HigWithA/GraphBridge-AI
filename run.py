"""PyCharm entry point. Prefer the project environment even with a global SDK."""
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
VENV = ROOT / ".venv"
python = VENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
if __name__ == "__main__":
    if python.exists() and Path(sys.prefix) != VENV:
        os.execv(str(python), [str(python), str(Path(__file__).resolve()), *sys.argv[1:]])
    from backend.main import app, health
    import uvicorn

    if "--check" in sys.argv:
        print(health())
    elif not (ROOT / "frontend/dist/main.js").is_file():
        sys.exit("请先执行 npm --prefix frontend run build")
    else:
        uvicorn.run(app, host="127.0.0.1", port=8000)
