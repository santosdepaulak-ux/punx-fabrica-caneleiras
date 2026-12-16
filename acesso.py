"""Quem pode abrir os números da fábrica.

O arquivo único dados.sqlite só abre no computador da fábrica, quando
FABRICA_LOCAL=1. Em qualquer outro caso cada visita tem o próprio arquivo,
e no painel publicado isso ainda exige a conta confirmada.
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


def arquivo_local_pedido() -> bool:
    return os.environ.get("FABRICA_LOCAL") == "1" and not publicado()


def caminho_da_conta(sub: str, pasta: Path = PASTA_CONTAS) -> Path:
    resumo = hashlib.sha256(sub.encode("utf-8")).hexdigest()
    return pasta / f"{resumo}.sqlite"


def caminho_da_sessao(sessao: str, pasta: Path = PASTA_CONTAS) -> Path:
    resumo = hashlib.sha256(f"sessao:{sessao}".encode("utf-8")).hexdigest()
    return pasta / f"s-{resumo}.sqlite"


def decidir_caminho(
    em_servidor: bool,
    sub: str | None,
    arquivo_local: Path,
    *,
    local_explicito: bool = False,
    sessao: str | None = None,
) -> Path | None:
    """None significa: não abrir arquivo nenhum."""
    if em_servidor:
        if not sub:
            return None
        return caminho_da_conta(sub)
    if local_explicito:
        return arquivo_local
    if not sessao:
        return None
    return caminho_da_sessao(sessao)


def preparar_pasta(pasta: Path = PASTA_CONTAS) -> None:
    pasta.mkdir(parents=True, exist_ok=True)
    try:
        pasta.chmod(0o700)
    except OSError:
        pass


def proteger_arquivo(caminho: Path) -> None:
    if not caminho.exists():
        return
    try:
        caminho.chmod(0o600)
    except OSError:
        pass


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


def _claims(token: str):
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
        options={"verify_exp": True},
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
    """Identificador da conta, ou None. Não devolve o token.

    Um token vencido não abre o arquivo, nem o valor guardado na visita.
    """
    import streamlit as st

    token = _token_do_pedido()
    if not token:
        st.session_state.pop("_dono", None)
        return None
    try:
        claims = _claims(token)
    except Exception:
        st.session_state.pop("_dono", None)
        return None
    sub = _sub_dos_claims(claims)
    if not sub:
        st.session_state.pop("_dono", None)
        return None
    st.session_state["_dono"] = sub
    return sub
