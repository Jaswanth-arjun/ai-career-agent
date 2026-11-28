"""Start the API from the repository root.

`uvicorn app.main:app` only works inside `backend/`, because that is what puts
the `app` package on `sys.path`. Running it from the repo root fails with
`ModuleNotFoundError: No module named 'app'`. This launcher fixes the path and
then starts the same ASGI app, so either command works:

    cd backend && uvicorn app.main:app --reload --port 8000
    python serve.py                      # from the repo root, same app
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BACKEND = ROOT / "backend"
for path in (str(BACKEND), str(ROOT)):
    if path not in sys.path:
        sys.path.insert(0, path)

if __name__ == "__main__":
    import uvicorn

    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8000
    uvicorn.run("app.main:app", host="127.0.0.1", port=port, reload=False)
