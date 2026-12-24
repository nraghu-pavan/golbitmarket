"""Start the API (and the built web app, if present) on http://127.0.0.1:8000"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

if __name__ == "__main__":
    import uvicorn

    host = os.getenv("HOST", "127.0.0.1")
    port = int(os.getenv("PORT", "8000"))
    reload = "--reload" in sys.argv
    print(f"\n  Trading journal running at http://{host}:{port}   (API docs: http://{host}:{port}/docs)\n")
    uvicorn.run("app.main:app", host=host, port=port, reload=reload)
