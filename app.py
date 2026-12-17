"""Ponto de entrada local do painel HTTP.

No computador da fábrica (arquivo compartilhado):
    streamlit run painel_local.py --server.address 0.0.0.0 --server.port 8501

Painel no navegador (mesma pasta web/ publicada no site):
    python -m uvicorn app:app --host 127.0.0.1 --port 8501
"""

from __future__ import annotations

import sys
from pathlib import Path

_WEB = Path(__file__).resolve().parent / "web"
if str(_WEB) not in sys.path:
    sys.path.insert(0, str(_WEB))

from sitio import app  # noqa: E402

__all__ = ["app"]
