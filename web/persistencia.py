"""Arquivo SQLite compartilhado: usuários, sessão e números do painel.

Todos que abrem o site no mesmo servidor leem e gravam este arquivo.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import secrets
import sqlite3
import time
from pathlib import Path

import estado as modelo

RAIZ = Path(__file__).resolve().parent
ITERACOES = 100_000
SESSAO_HORAS = 24 * 14
_DATA: Path | None = None


def _pasta_gravavel(caminho: Path) -> bool:
    try:
        caminho.mkdir(parents=True, exist_ok=True)
        teste = caminho / ".write_test"
        teste.write_text("ok", encoding="utf-8")
        teste.unlink(missing_ok=True)
        return True
    except OSError:
        return False


def pasta_dados() -> Path:
    """Pasta do SQLite. Se o disco do app for só leitura, usa /tmp."""
    global _DATA
    if _DATA is not None:
        return _DATA
    candidatos = []
    env = os.environ.get("FABRICA_DATA", "").strip()
    if env:
        candidatos.append(Path(env))
    candidatos.append(RAIZ / "data")
    candidatos.append(Path("/tmp/punx-fabrica-data"))
    for caminho in candidatos:
        if _pasta_gravavel(caminho):
            _DATA = caminho.resolve()
            return _DATA
    # Último recurso: diretório temporário do processo.
    import tempfile

    _DATA = Path(tempfile.mkdtemp(prefix="punx-fabrica-"))
    return _DATA


def banco_path() -> Path:
    return pasta_dados() / "fabrica.sqlite"


def _segredo() -> bytes:
    bruto = os.environ.get("FABRICA_SECRET", "").strip()
    if bruto:
        return bruto.encode("utf-8")
    # Sem segredo no ambiente: arquivo local só para desenvolvimento / hospedagem efêmera.
    caminho = pasta_dados() / ".segredo_dev"
    if caminho.is_file():
        return caminho.read_bytes()
    valor = secrets.token_bytes(32)
    caminho.write_bytes(valor)
    return valor


def conectar() -> sqlite3.Connection:
    pasta_dados()
    con = sqlite3.connect(banco_path(), timeout=30)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA journal_mode=WAL")
    con.execute("PRAGMA busy_timeout=20000")
    return con


def iniciar() -> None:
    with conectar() as con:
        con.executescript(
            """
            CREATE TABLE IF NOT EXISTS usuarios (
                login TEXT PRIMARY KEY,
                nome TEXT NOT NULL,
                senha_hash TEXT NOT NULL,
                salt TEXT NOT NULL,
                perfil TEXT NOT NULL CHECK (perfil IN ('admin', 'operador')),
                ativo INTEGER NOT NULL DEFAULT 1,
                criado_em REAL NOT NULL
            );
            CREATE TABLE IF NOT EXISTS sessoes (
                token TEXT PRIMARY KEY,
                login TEXT NOT NULL,
                expira REAL NOT NULL,
                FOREIGN KEY (login) REFERENCES usuarios(login)
            );
            CREATE TABLE IF NOT EXISTS painel (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                estado_json TEXT NOT NULL,
                atualizado_em REAL NOT NULL
            );
            """
        )
        row = con.execute("SELECT id FROM painel WHERE id = 1").fetchone()
        if row is None:
            est = modelo.estado_inicial()
            con.execute(
                "INSERT INTO painel (id, estado_json, atualizado_em) VALUES (1, ?, ?)",
                (json.dumps(est, ensure_ascii=False), time.time()),
            )
        con.commit()


def hash_senha(senha: str, salt_hex: str | None = None) -> tuple[str, str]:
    salt = bytes.fromhex(salt_hex) if salt_hex else secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", senha.encode("utf-8"), salt, ITERACOES)
    return salt.hex(), digest.hex()


def conferir_senha(senha: str, salt_hex: str, digest_hex: str) -> bool:
    _, calculado = hash_senha(senha, salt_hex)
    return hmac.compare_digest(calculado, digest_hex)


def tem_usuarios() -> bool:
    with conectar() as con:
        n = con.execute("SELECT COUNT(*) AS n FROM usuarios").fetchone()["n"]
    return n > 0


def criar_admin(login: str, nome: str, senha: str) -> str | None:
    login = (login or "").strip().casefold()[:40]
    nome = (nome or "").strip()[:80]
    if not login or not nome:
        return "Informe o nome e o login."
    if len(senha or "") < 4:
        return "A senha precisa ter pelo menos 4 caracteres."
    salt, digest = hash_senha(senha)
    with conectar() as con:
        # Trava a criação do primeiro admin para não haver corrida entre dois pedidos.
        con.execute("BEGIN IMMEDIATE")
        n = con.execute("SELECT COUNT(*) AS n FROM usuarios").fetchone()["n"]
        if n > 0:
            con.execute("ROLLBACK")
            return "Já existe administrador. Entre com seu usuário."
        try:
            con.execute(
                "INSERT INTO usuarios (login, nome, senha_hash, salt, perfil, ativo, criado_em) VALUES (?, ?, ?, ?, 'admin', 1, ?)",
                (login, nome, digest, salt, time.time()),
            )
            con.commit()
        except sqlite3.IntegrityError:
            con.execute("ROLLBACK")
            return "Já existe administrador. Entre com seu usuário."
    return None


def criar_operador(login: str, nome: str, senha: str) -> str | None:
    login = (login or "").strip().casefold()[:40]
    nome = (nome or "").strip()[:80]
    if not login or not nome:
        return "Informe o nome e o login."
    if len(senha or "") < 4:
        return "A senha precisa ter pelo menos 4 caracteres."
    salt, digest = hash_senha(senha)
    try:
        with conectar() as con:
            con.execute(
                "INSERT INTO usuarios (login, nome, senha_hash, salt, perfil, ativo, criado_em) VALUES (?, ?, ?, ?, 'operador', 1, ?)",
                (login, nome, digest, salt, time.time()),
            )
            con.commit()
    except sqlite3.IntegrityError:
        return "Já existe um usuário com este login."
    return None


def autenticar(login: str, senha: str) -> tuple[dict | None, str | None]:
    login = (login or "").strip().casefold()[:40]
    with conectar() as con:
        row = con.execute("SELECT * FROM usuarios WHERE login = ?", (login,)).fetchone()
    if row is None or not conferir_senha(senha or "", row["salt"], row["senha_hash"]):
        return None, "Usuário ou senha não conferem."
    if not row["ativo"]:
        return None, "Este usuário está desativado."
    return {"login": row["login"], "nome": row["nome"], "perfil": row["perfil"]}, None


def abrir_sessao(login: str) -> str:
    token = secrets.token_urlsafe(32)
    with conectar() as con:
        con.execute("DELETE FROM sessoes WHERE expira < ?", (time.time(),))
        con.execute(
            "INSERT INTO sessoes (token, login, expira) VALUES (?, ?, ?)",
            (token, login, time.time() + SESSAO_HORAS * 3600),
        )
        con.commit()
    return token


def fechar_sessao(token: str | None) -> None:
    if not token:
        return
    with conectar() as con:
        con.execute("DELETE FROM sessoes WHERE token = ?", (token,))
        con.commit()


def usuario_da_sessao(token: str | None) -> dict | None:
    if not token:
        return None
    agora = time.time()
    with conectar() as con:
        row = con.execute(
            """
            SELECT u.login, u.nome, u.perfil, u.ativo, s.expira
            FROM sessoes s
            JOIN usuarios u ON u.login = s.login
            WHERE s.token = ?
            """,
            (token,),
        ).fetchone()
        if row is None or row["expira"] < agora or not row["ativo"]:
            if row is not None:
                con.execute("DELETE FROM sessoes WHERE token = ?", (token,))
                con.commit()
            return None
    return {"login": row["login"], "nome": row["nome"], "perfil": row["perfil"]}


def ler_estado() -> dict:
    with conectar() as con:
        row = con.execute("SELECT estado_json FROM painel WHERE id = 1").fetchone()
    if row is None:
        est = modelo.estado_inicial()
        salvar_estado(est)
        return est
    try:
        return modelo.normalizar(json.loads(row["estado_json"]))
    except Exception:
        return modelo.estado_inicial()


def salvar_estado(est: dict) -> None:
    limpo = modelo.normalizar(est)
    with conectar() as con:
        con.execute(
            "UPDATE painel SET estado_json = ?, atualizado_em = ? WHERE id = 1",
            (json.dumps(limpo, ensure_ascii=False), time.time()),
        )
        con.commit()


def cookie_seguro() -> bool:
    return os.environ.get("FABRICA_HTTPS", "").strip() in {"1", "true", "yes"}
