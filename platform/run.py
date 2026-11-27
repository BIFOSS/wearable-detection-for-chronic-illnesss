"""Start the NammaNaadi server with the settings in platform/.env.

  python run.py

Host, port and auto-reload come from NN_HOST, NN_PORT and NN_RELOAD.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import app  # noqa: E402,F401  (loads .env)
import uvicorn  # noqa: E402

if __name__ == "__main__":
    uvicorn.run("app.main:app",
                host=os.environ.get("NN_HOST", "127.0.0.1"),
                port=int(os.environ.get("NN_PORT", "8000")),
                reload=os.environ.get("NN_RELOAD", "0") == "1",
                app_dir=os.path.dirname(os.path.abspath(__file__)))
