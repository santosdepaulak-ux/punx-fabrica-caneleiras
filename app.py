"""Ponto de entrada do painel.

No computador da fábrica: `python -m uvicorn app:app --host 127.0.0.1 --port 8501`.
No endereço publicado, o servidor carrega a variável `app`.
"""

from sitio import app

__all__ = ["app"]
