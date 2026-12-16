"""Quem pode abrir os números da fábrica.

No computador da fábrica (`streamlit run`) há uma pessoa só, e o arquivo
dados.sqlite continua valendo. No painel publicado, cada conta confirmada
tem o próprio arquivo. Sem conta confirmada, nenhum arquivo é aberto.
"""

from __future__ import annotations

import hashlib
import os
import tempfile
from pathlib import Path

PASTA_CONTAS = Path(tempfile.gettempdir()) / "caneleiras-dados"


def publicado() -> bool:
    if os.environ.get("CURSOR_APP_ID") or os.environ.get("VERCEL"):
        return True
    return os.environ.get("NODE_ENV") == "production"


def caminho_da_conta(sub: str, pasta: Path = PASTA_CONTAS) -> Path:
    resumo = hashlib.sha256(sub.encode("utf-8")).hexdigest()
    return pasta / f"{resumo}.sqlite"


def decidir_caminho(em_servidor: bool, sub: str | None, arquivo_local: Path) -> Path | None:
    """None significa: não abrir arquivo nenhum."""
    if not em_servidor:
        return arquivo_local
    if not sub:
        return None
    return caminho_da_conta(sub)


def _token_do_pedido() -> str | None:
    try:
        import streamlit as st

        pares = list(st.context.headers.items())
    except Exception:
        return None
    escolhido = None
    for nome, valor in pares:
        chave = str(nome).lower()
        if chave == "x-cursor-identity-v2":
            escolhido = valor
            break
        if chave == "x-cursor-identity":
            escolhido = valor
    if not escolhido:
        return None
    texto = str(escolhido).strip()
    if texto.lower().startswith("bearer "):
        texto = texto[7:].strip()
    if not texto or texto.count(".") != 2:
        return None
    return texto


def _claims(token: str, verificar_expiracao: bool):
    import jwt
    from jwt import PyJWKClient

    emissor = os.environ.get("CURSOR_APP_IDENTITY_ISSUER", "").strip().rstrip("/")
    audiencia = os.environ.get("CURSOR_APP_ID", "").strip()
    if not emissor or not audiencia:
        return None
    cliente = PyJWKClient(f"{emissor}/keys")
    chave = cliente.get_signing_key_from_jwt(token)
    return jwt.decode(
        token,
        chave.key,
        algorithms=["RS256"],
        audience=audiencia,
        issuer=emissor,
        options={"verify_exp": verificar_expiracao},
    )


def _sub_dos_claims(claims) -> str | None:
    if not isinstance(claims, dict):
        return None
    sub = claims.get("sub")
    if not isinstance(sub, str) or not sub.strip():
        return None
    tipo = claims.get("kind")
    if tipo is not None and tipo not in {"person", "key"}:
        return None
    return sub.strip()


def sub_confirmado() -> str | None:
    """Identificador da conta, ou None. Não devolve o token."""
    import streamlit as st

    token = _token_do_pedido()
    guardado = st.session_state.get("_dono")
    if not token:
        return guardado if isinstance(guardado, str) and guardado else None
    try:
        claims = _claims(token, True)
    except Exception as exc:
        nome = type(exc).__name__
        if nome != "ExpiredSignatureError" or not isinstance(guardado, str) or not guardado:
            return None
        try:
            claims = _claims(token, False)
        except Exception:
            return None
        sub = _sub_dos_claims(claims)
        if sub == guardado:
            return guardado
        return None
    sub = _sub_dos_claims(claims)
    if not sub:
        return None
    st.session_state["_dono"] = sub
    return sub
