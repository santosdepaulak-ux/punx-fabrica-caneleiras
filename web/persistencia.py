"""Persistência compartilhada: Postgres (hospedagem) ou SQLite (Docker/local).

Com DATABASE_URL os logins e números sobrevivem a reinícios.
Sem DATABASE_URL, usa SQLite em pasta gravável (ou /tmp).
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
_PG = None


def _database_url() -> str:
    return (os.environ.get("DATABASE_URL") or "").strip()


def _publicado() -> bool:
    return bool((os.environ.get("CURSOR_APP_ID") or "").strip())


def usa_postgres() -> bool:
    return bool(_database_url())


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
    import tempfile

    _DATA = Path(tempfile.mkdtemp(prefix="punx-fabrica-"))
    return _DATA


def banco_path() -> Path:
    return pasta_dados() / "fabrica.sqlite"


def _pg():
    global _PG
    if _PG is not None:
        return _PG
    url = _database_url()
    if not url:
        return None
    try:
        import psycopg
        from psycopg.rows import dict_row
    except ImportError as exc:
        raise RuntimeError("Instale psycopg para usar DATABASE_URL.") from exc
    _PG = psycopg.Connection.connect(url, row_factory=dict_row, autocommit=False)
    return _PG


def _sql(texto: str) -> str:
    if usa_postgres():
        return texto.replace("?", "%s")
    return texto


class _Cursor:
    def __init__(self, rows, lastrowid=None):
        self._rows = rows
        self.lastrowid = lastrowid

    def fetchone(self):
        return self._rows[0] if self._rows else None

    def fetchall(self):
        return list(self._rows)


class _SqliteConn:
    def __init__(self, con: sqlite3.Connection):
        self._con = con

    def execute(self, sql: str, params=()):
        cur = self._con.execute(sql, params)
        rows = cur.fetchall()
        return _Cursor(rows, cur.lastrowid)

    def executescript(self, script: str):
        self._con.executescript(script)

    def commit(self):
        self._con.commit()

    def rollback(self):
        self._con.rollback()

    def close(self):
        self._con.close()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self._con.close()


class _PgConn:
    def __init__(self, con):
        self._con = con

    def execute(self, sql: str, params=()):
        with self._con.cursor() as cur:
            cur.execute(_sql(sql), params)
            try:
                rows = cur.fetchall()
            except Exception:
                rows = []
            return _Cursor(rows)

    def executescript(self, script: str):
        with self._con.cursor() as cur:
            cur.execute(script)

    def commit(self):
        self._con.commit()

    def rollback(self):
        self._con.rollback()

    def close(self):
        # Pool simples: mantém a conexão de processo.
        pass

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass


def conectar():
    if usa_postgres():
        return _PgConn(_pg())
    pasta_dados()
    con = sqlite3.connect(banco_path(), timeout=30)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA journal_mode=WAL")
    con.execute("PRAGMA busy_timeout=20000")
    return _SqliteConn(con)


def iniciar() -> None:
    if _publicado() and not usa_postgres():
        # No host publicado sem banco, /tmp apaga tudo a cada reinício.
        # Ainda sobe com SQLite em /tmp para não quebrar a página.
        pass
    schema = """
            CREATE TABLE IF NOT EXISTS usuarios (
                login TEXT PRIMARY KEY,
                nome TEXT NOT NULL,
                senha_hash TEXT NOT NULL,
                salt TEXT NOT NULL,
                perfil TEXT NOT NULL CHECK (perfil IN ('admin', 'operador')),
                ativo INTEGER NOT NULL DEFAULT 1,
                criado_em DOUBLE PRECISION NOT NULL
            );
            CREATE TABLE IF NOT EXISTS sessoes (
                token TEXT PRIMARY KEY,
                login TEXT NOT NULL,
                expira DOUBLE PRECISION NOT NULL
            );
            CREATE TABLE IF NOT EXISTS painel (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                estado_json TEXT NOT NULL,
                atualizado_em DOUBLE PRECISION NOT NULL
            );
            """
    with conectar() as con:
        if usa_postgres():
            for stmt in schema.split(";"):
                pedaco = stmt.strip()
                if pedaco:
                    con.execute(pedaco)
        else:
            con.executescript(schema)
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
        row = con.execute("SELECT COUNT(*) AS n FROM usuarios").fetchone()
    return int(row["n"] if isinstance(row, dict) else row[0]) > 0


def criar_admin(login: str, nome: str, senha: str) -> str | None:
    login = (login or "").strip().casefold()[:40]
    nome = (nome or "").strip()[:80]
    if not login or not nome:
        return "Informe o nome e o login."
    if len(senha or "") < 6:
        return "A senha precisa ter pelo menos 6 caracteres."
    salt, digest = hash_senha(senha)
    with conectar() as con:
        if usa_postgres():
            con.execute("SELECT pg_advisory_xact_lock(424242)")
        else:
            con.execute("BEGIN IMMEDIATE")
        row = con.execute("SELECT COUNT(*) AS n FROM usuarios").fetchone()
        n = int(row["n"] if isinstance(row, dict) else row[0])
        if n > 0:
            con.rollback()
            return "Já existe administrador. Entre com seu usuário."
        try:
            con.execute(
                "INSERT INTO usuarios (login, nome, senha_hash, salt, perfil, ativo, criado_em) VALUES (?, ?, ?, ?, 'admin', 1, ?)",
                (login, nome, digest, salt, time.time()),
            )
            con.commit()
        except Exception:
            con.rollback()
            return "Já existe administrador. Entre com seu usuário."
    return None


def criar_operador(login: str, nome: str, senha: str) -> str | None:
    login = (login or "").strip().casefold()[:40]
    nome = (nome or "").strip()[:80]
    if not login or not nome:
        return "Informe o nome e o login."
    if len(senha or "") < 6:
        return "A senha precisa ter pelo menos 6 caracteres."
    salt, digest = hash_senha(senha)
    try:
        with conectar() as con:
            con.execute(
                "INSERT INTO usuarios (login, nome, senha_hash, salt, perfil, ativo, criado_em) VALUES (?, ?, ?, ?, 'operador', 1, ?)",
                (login, nome, digest, salt, time.time()),
            )
            con.commit()
    except Exception:
        return "Já existe um usuário com este login."
    return None


def autenticar(login: str, senha: str) -> tuple[dict | None, str | None]:
    login = (login or "").strip().casefold()[:40]
    with conectar() as con:
        row = con.execute("SELECT * FROM usuarios WHERE login = ?", (login,)).fetchone()
    if row is None:
        return None, "Usuário ou senha não conferem."
    salt = row["salt"]
    digest = row["senha_hash"]
    ativo = row["ativo"]
    if not conferir_senha(senha or "", salt, digest):
        return None, "Usuário ou senha não conferem."
    if not ativo:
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
        if row is None or float(row["expira"]) < agora or not row["ativo"]:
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
    if os.environ.get("FABRICA_HTTPS", "").strip() in {"1", "true", "yes"}:
        return True
    # Host publicado costuma ser HTTPS.
    return _publicado()
