"""Ponto de entrada do painel publicado.

No computador da fábrica (arquivo local compartilhado):
    streamlit run painel_local.py --server.address 0.0.0.0 --server.port 8501

No endereço publicado (dados no navegador deste aparelho):
    python -m uvicorn app:app --host 127.0.0.1 --port 8501
"""

from sitio import app

__all__ = ["app"]
