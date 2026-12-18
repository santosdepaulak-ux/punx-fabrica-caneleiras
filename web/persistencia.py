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
import perfis as papeis

RAIZ = Path(__file__).resolve().parent
ITERACOES = 100_000
SESSAO_HORAS = 24 * 14
_DATA: Path | None = None
_PG = None
PERFIS_OK = set(papeis.PERFIS)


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
                perfil TEXT NOT NULL,
                ativo INTEGER NOT NULL DEFAULT 1,
                email TEXT NOT NULL DEFAULT '',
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
            CREATE TABLE IF NOT EXISTS producao_diaria (
                dia TEXT PRIMARY KEY,
                quantidade INTEGER NOT NULL,
                observacao TEXT NOT NULL DEFAULT '',
                login TEXT NOT NULL,
                atualizado_em DOUBLE PRECISION NOT NULL
            );
            CREATE TABLE IF NOT EXISTS preferencias (
                login TEXT PRIMARY KEY,
                sons INTEGER NOT NULL DEFAULT 1,
                onboarding_ok INTEGER NOT NULL DEFAULT 0,
                atualizado_em DOUBLE PRECISION NOT NULL
            );
            CREATE TABLE IF NOT EXISTS alertas_estoque (
                chave TEXT PRIMARY KEY,
                material TEXT NOT NULL,
                enviado_em DOUBLE PRECISION NOT NULL,
                detalhe TEXT NOT NULL DEFAULT ''
            );
            CREATE TABLE IF NOT EXISTS reset_senha (
                token TEXT PRIMARY KEY,
                login TEXT NOT NULL,
                expira DOUBLE PRECISION NOT NULL
            );
            CREATE TABLE IF NOT EXISTS perfil_paginas (
                perfil TEXT NOT NULL,
                pagina TEXT NOT NULL,
                visivel INTEGER NOT NULL DEFAULT 1,
                PRIMARY KEY (perfil, pagina)
            );
            CREATE TABLE IF NOT EXISTS sistema (
                chave TEXT PRIMARY KEY,
                valor TEXT NOT NULL,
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
        _migrar_colunas(con)
        row = con.execute("SELECT id FROM painel WHERE id = 1").fetchone()
        if row is None:
            est = modelo.estado_inicial()
            con.execute(
                "INSERT INTO painel (id, estado_json, atualizado_em) VALUES (1, ?, ?)",
                (json.dumps(est, ensure_ascii=False), time.time()),
            )
        con.commit()


def _colunas(con, tabela: str) -> set[str]:
    if usa_postgres():
        rows = con.execute(
            "SELECT column_name AS c FROM information_schema.columns WHERE table_name = ?",
            (tabela,),
        ).fetchall()
        return {(r["c"] if isinstance(r, dict) else r[0]) for r in rows}
    rows = con.execute(f"PRAGMA table_info({tabela})").fetchall()
    return {(r["name"] if isinstance(r, dict) else r[1]) for r in rows}


def _migrar_colunas(con) -> None:
    cols = _colunas(con, "usuarios")
    if "email" not in cols:
        try:
            con.execute("ALTER TABLE usuarios ADD COLUMN email TEXT NOT NULL DEFAULT ''")
        except Exception:
            pass
        cols = _colunas(con, "usuarios")
    if "telefone" not in cols:
        try:
            con.execute("ALTER TABLE usuarios ADD COLUMN telefone TEXT NOT NULL DEFAULT ''")
        except Exception:
            pass
    # SQLite antigo com CHECK (admin, operador): recria tabela sem CHECK.
    if not usa_postgres():
        row = con.execute(
            "SELECT sql FROM sqlite_master WHERE type = 'table' AND name = 'usuarios'"
        ).fetchone()
        ddl = (row["sql"] if isinstance(row, dict) else (row[0] if row else "")) or ""
        if "CHECK" in ddl.upper() and "operador" in ddl:
            _recriar_usuarios_sqlite(con)


def _recriar_usuarios_sqlite(con) -> None:
    con.execute(
        """
        CREATE TABLE IF NOT EXISTS usuarios_novo (
            login TEXT PRIMARY KEY,
            nome TEXT NOT NULL,
            senha_hash TEXT NOT NULL,
            salt TEXT NOT NULL,
            perfil TEXT NOT NULL,
            ativo INTEGER NOT NULL DEFAULT 1,
            email TEXT NOT NULL DEFAULT '',
            criado_em DOUBLE PRECISION NOT NULL
        )
        """
    )
    cols = _colunas(con, "usuarios")
    tem_email = "email" in cols
    if tem_email:
        con.execute(
            """
            INSERT OR IGNORE INTO usuarios_novo (login, nome, senha_hash, salt, perfil, ativo, email, criado_em)
            SELECT login, nome, senha_hash, salt, perfil, ativo, COALESCE(email, ''), criado_em FROM usuarios
            """
        )
    else:
        con.execute(
            """
            INSERT OR IGNORE INTO usuarios_novo (login, nome, senha_hash, salt, perfil, ativo, email, criado_em)
            SELECT login, nome, senha_hash, salt, perfil, ativo, '', criado_em FROM usuarios
            """
        )
    con.execute("DROP TABLE usuarios")
    con.execute("ALTER TABLE usuarios_novo RENAME TO usuarios")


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


def _email_limpo(email: str | None) -> str:
    return (email or "").strip()[:120]


def _telefone_limpo(telefone: str | None) -> str:
    bruto = (telefone or "").strip()
    digitos = "".join(ch for ch in bruto if ch.isdigit() or ch == "+")
    return digitos[:20]


def criar_admin(login: str, nome: str, senha: str, email: str = "") -> str | None:
    login = (login or "").strip().casefold()[:40]
    nome = (nome or "").strip()[:80]
    email = _email_limpo(email)
    if len(login) < 3 or not nome:
        return "Informe nome e login com pelo menos 3 caracteres."
    if len(senha or "") < 3:
        return "A senha precisa ter pelo menos 3 caracteres."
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
                "INSERT INTO usuarios (login, nome, senha_hash, salt, perfil, ativo, email, criado_em) VALUES (?, ?, ?, ?, 'admin', 1, ?, ?)",
                (login, nome, digest, salt, email, time.time()),
            )
            con.commit()
        except Exception:
            con.rollback()
            return "Já existe administrador. Entre com seu usuário."
    return None


def criar_operador(login: str, nome: str, senha: str, email: str = "") -> str | None:
    return criar_usuario(login, nome, senha, "operador", email)


def criar_usuario(
    login: str,
    nome: str,
    senha: str,
    perfil: str = "operador",
    email: str = "",
    telefone: str = "",
) -> str | None:
    login = (login or "").strip().casefold()[:40]
    nome = (nome or "").strip()[:80]
    email = _email_limpo(email)
    telefone = _telefone_limpo(telefone)
    perfil = (perfil or "operador").strip().casefold()
    if perfil not in PERFIS_OK:
        return "Perfil inválido."
    if len(login) < 3 or not nome:
        return "Informe nome e login com pelo menos 3 caracteres."
    if len(senha or "") < 3:
        return "A senha precisa ter pelo menos 3 caracteres."
    salt, digest = hash_senha(senha)
    try:
        with conectar() as con:
            con.execute(
                "INSERT INTO usuarios (login, nome, senha_hash, salt, perfil, ativo, email, telefone, criado_em) VALUES (?, ?, ?, ?, ?, 1, ?, ?, ?)",
                (login, nome, digest, salt, perfil, email, telefone, time.time()),
            )
            con.commit()
    except Exception:
        return "Já existe um usuário com este login."
    return None


def _row_usuario(row) -> dict:
    email = ""
    telefone = ""
    try:
        email = row["email"] or ""
    except Exception:
        email = ""
    try:
        telefone = row["telefone"] or ""
    except Exception:
        telefone = ""
    return {
        "login": row["login"],
        "nome": row["nome"],
        "perfil": row["perfil"],
        "ativo": int(row["ativo"]),
        "email": email,
        "telefone": telefone,
        "criado_em": float(row["criado_em"]),
    }


def listar_usuarios() -> list[dict]:
    with conectar() as con:
        try:
            rows = con.execute(
                "SELECT login, nome, perfil, ativo, email, telefone, criado_em FROM usuarios ORDER BY criado_em ASC, login ASC"
            ).fetchall()
        except Exception:
            rows = con.execute(
                "SELECT login, nome, perfil, ativo, email, criado_em FROM usuarios ORDER BY criado_em ASC, login ASC"
            ).fetchall()
    return [_row_usuario(row) for row in rows]


def emails_alerta() -> list[str]:
    with conectar() as con:
        rows = con.execute(
            "SELECT email FROM usuarios WHERE ativo = 1 AND email IS NOT NULL AND email <> ''"
        ).fetchall()
    saida = []
    for row in rows:
        mail = (row["email"] if isinstance(row, dict) else row[0]) or ""
        if "@" in mail:
            saida.append(mail.strip())
    return saida


def emails_admin() -> list[str]:
    with conectar() as con:
        rows = con.execute(
            "SELECT email FROM usuarios WHERE ativo = 1 AND perfil = 'admin' AND email IS NOT NULL AND email <> ''"
        ).fetchall()
    saida = []
    for row in rows:
        mail = (row["email"] if isinstance(row, dict) else row[0]) or ""
        if "@" in mail:
            saida.append(mail.strip())
    return saida


def telefones_whatsapp_alerta() -> list[str]:
    """Só admin e estoque com telefone recebem WhatsApp de estoque/meta."""
    with conectar() as con:
        try:
            rows = con.execute(
                """
                SELECT telefone FROM usuarios
                WHERE ativo = 1
                  AND perfil IN ('admin', 'estoque')
                  AND telefone IS NOT NULL AND telefone <> ''
                """
            ).fetchall()
        except Exception:
            return []
    saida = []
    for row in rows:
        tel = (row["telefone"] if isinstance(row, dict) else row[0]) or ""
        if tel.strip():
            saida.append(tel.strip())
    return saida


def contar_admins_ativos(exceto: str | None = None) -> int:
    with conectar() as con:
        if exceto:
            row = con.execute(
                "SELECT COUNT(*) AS n FROM usuarios WHERE perfil = 'admin' AND ativo = 1 AND login <> ?",
                (exceto,),
            ).fetchone()
        else:
            row = con.execute(
                "SELECT COUNT(*) AS n FROM usuarios WHERE perfil = 'admin' AND ativo = 1"
            ).fetchone()
    return int(row["n"] if isinstance(row, dict) else row[0])


def atualizar_usuario(
    login: str,
    *,
    perfil: str | None = None,
    ativo: int | None = None,
    nome: str | None = None,
    email: str | None = None,
    telefone: str | None = None,
    quem: str | None = None,
) -> str | None:
    login = (login or "").strip().casefold()[:40]
    if not login:
        return "Informe o login."
    with conectar() as con:
        row = con.execute("SELECT * FROM usuarios WHERE login = ?", (login,)).fetchone()
        if row is None:
            return "Usuário não encontrado."
        novo_perfil = row["perfil"] if perfil is None else str(perfil).strip().casefold()
        if novo_perfil not in PERFIS_OK:
            return "Perfil inválido."
        novo_ativo = int(row["ativo"] if ativo is None else (1 if int(ativo) else 0))
        novo_nome = row["nome"] if nome is None else (nome or "").strip()[:80]
        try:
            email_atual = row["email"] or ""
        except Exception:
            email_atual = ""
        try:
            tel_atual = row["telefone"] or ""
        except Exception:
            tel_atual = ""
        novo_email = email_atual if email is None else _email_limpo(email)
        novo_tel = tel_atual if telefone is None else _telefone_limpo(telefone)
        if not novo_nome:
            return "Informe o nome."
        era_admin_ativo = row["perfil"] == "admin" and int(row["ativo"]) == 1
        fica_admin_ativo = novo_perfil == "admin" and novo_ativo == 1
        if era_admin_ativo and not fica_admin_ativo:
            outros = con.execute(
                "SELECT COUNT(*) AS n FROM usuarios WHERE perfil = 'admin' AND ativo = 1 AND login <> ?",
                (login,),
            ).fetchone()
            if int(outros["n"] if isinstance(outros, dict) else outros[0]) < 1:
                return "Precisa ficar pelo menos um administrador ativo."
        if quem and quem == login and novo_ativo == 0:
            return "Você não pode desativar a própria conta."
        try:
            con.execute(
                "UPDATE usuarios SET nome = ?, perfil = ?, ativo = ?, email = ?, telefone = ? WHERE login = ?",
                (novo_nome, novo_perfil, novo_ativo, novo_email, novo_tel, login),
            )
        except Exception:
            con.execute(
                "UPDATE usuarios SET nome = ?, perfil = ?, ativo = ?, email = ? WHERE login = ?",
                (novo_nome, novo_perfil, novo_ativo, novo_email, login),
            )
        if novo_ativo == 0:
            con.execute("DELETE FROM sessoes WHERE login = ?", (login,))
        con.commit()
    return None


def trocar_senha(login: str, senha_atual: str, senha_nova: str) -> str | None:
    login = (login or "").strip().casefold()[:40]
    if len(senha_nova or "") < 3:
        return "A nova senha precisa ter pelo menos 3 caracteres."
    with conectar() as con:
        row = con.execute("SELECT * FROM usuarios WHERE login = ?", (login,)).fetchone()
        if row is None:
            return "Usuário não encontrado."
        if not conferir_senha(senha_atual or "", row["salt"], row["senha_hash"]):
            return "Senha atual não confere."
        salt, digest = hash_senha(senha_nova)
        con.execute(
            "UPDATE usuarios SET senha_hash = ?, salt = ? WHERE login = ?",
            (digest, salt, login),
        )
        con.commit()
    return None


def preferencias(login: str) -> dict:
    login = (login or "").strip().casefold()[:40]
    with conectar() as con:
        row = con.execute(
            "SELECT sons, onboarding_ok FROM preferencias WHERE login = ?", (login,)
        ).fetchone()
    if row is None:
        return {"sons": 1, "onboarding_ok": 0}
    return {"sons": int(row["sons"]), "onboarding_ok": int(row["onboarding_ok"])}


def salvar_preferencias(login: str, *, sons: int | None = None, onboarding_ok: int | None = None) -> None:
    login = (login or "").strip().casefold()[:40]
    atual = preferencias(login)
    novo_sons = atual["sons"] if sons is None else (1 if int(sons) else 0)
    novo_onb = atual["onboarding_ok"] if onboarding_ok is None else (1 if int(onboarding_ok) else 0)
    with conectar() as con:
        con.execute(
            """
            INSERT INTO preferencias (login, sons, onboarding_ok, atualizado_em)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(login) DO UPDATE SET
              sons = excluded.sons,
              onboarding_ok = excluded.onboarding_ok,
              atualizado_em = excluded.atualizado_em
            """,
            (login, novo_sons, novo_onb, time.time()),
        )
        con.commit()


def alerta_ja_enviado(chave: str, horas: float = 24) -> bool:
    with conectar() as con:
        row = con.execute(
            "SELECT enviado_em FROM alertas_estoque WHERE chave = ?", (chave,)
        ).fetchone()
    if row is None:
        return False
    return float(row["enviado_em"]) > time.time() - horas * 3600


def registrar_alerta(chave: str, material: str, detalhe: str = "") -> None:
    with conectar() as con:
        con.execute(
            """
            INSERT INTO alertas_estoque (chave, material, enviado_em, detalhe)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(chave) DO UPDATE SET
              material = excluded.material,
              enviado_em = excluded.enviado_em,
              detalhe = excluded.detalhe
            """,
            (chave, material, time.time(), detalhe[:300]),
        )
        con.commit()


def lancar_producao(dia: str, quantidade: int, observacao: str, login: str) -> str | None:
    dia = (dia or "").strip()[:10]
    if len(dia) != 10 or dia[4] != "-" or dia[7] != "-":
        return "Data inválida. Use AAAA-MM-DD."
    try:
        qtd = int(quantidade)
    except (TypeError, ValueError):
        return "Informe a quantidade produzida."
    if qtd < 0 or qtd > 100000:
        return "Quantidade fora do limite (0 a 100000)."
    obs = (observacao or "").strip()[:200]
    login = (login or "").strip().casefold()[:40] or "sistema"
    with conectar() as con:
        con.execute(
            """
            INSERT INTO producao_diaria (dia, quantidade, observacao, login, atualizado_em)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(dia) DO UPDATE SET
              quantidade = excluded.quantidade,
              observacao = excluded.observacao,
              login = excluded.login,
              atualizado_em = excluded.atualizado_em
            """,
            (dia, qtd, obs, login, time.time()),
        )
        con.commit()
    return None


def apagar_producao(dia: str) -> str | None:
    dia = (dia or "").strip()[:10]
    if not dia:
        return "Informe o dia."
    with conectar() as con:
        con.execute("DELETE FROM producao_diaria WHERE dia = ?", (dia,))
        con.commit()
    return None


def listar_producao(limite: int = 62) -> list[dict]:
    limite = max(1, min(int(limite or 62), 366))
    with conectar() as con:
        rows = con.execute(
            """
            SELECT dia, quantidade, observacao, login, atualizado_em
            FROM producao_diaria
            ORDER BY dia DESC
            LIMIT ?
            """,
            (limite,),
        ).fetchall()
    saida = []
    for row in rows:
        saida.append(
            {
                "dia": row["dia"],
                "quantidade": int(row["quantidade"]),
                "observacao": row["observacao"] or "",
                "login": row["login"],
                "atualizado_em": float(row["atualizado_em"]),
            }
        )
    return saida


def producao_do_mes(ano_mes: str) -> list[dict]:
    """ano_mes no formato AAAA-MM."""
    prefixo = (ano_mes or "").strip()[:7]
    if len(prefixo) != 7:
        return []
    with conectar() as con:
        rows = con.execute(
            """
            SELECT dia, quantidade, observacao, login, atualizado_em
            FROM producao_diaria
            WHERE dia LIKE ?
            ORDER BY dia ASC
            """,
            (prefixo + "%",),
        ).fetchall()
    return [
        {
            "dia": row["dia"],
            "quantidade": int(row["quantidade"]),
            "observacao": row["observacao"] or "",
            "login": row["login"],
            "atualizado_em": float(row["atualizado_em"]),
        }
        for row in rows
    ]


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
    email = ""
    telefone = ""
    try:
        email = row["email"] or ""
    except Exception:
        email = ""
    try:
        telefone = row["telefone"] or ""
    except Exception:
        telefone = ""
    return {
        "login": row["login"],
        "nome": row["nome"],
        "perfil": row["perfil"],
        "email": email,
        "telefone": telefone,
    }, None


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
        try:
            row = con.execute(
                """
                SELECT u.login, u.nome, u.perfil, u.ativo, u.email, u.telefone, s.expira
                FROM sessoes s
                JOIN usuarios u ON u.login = s.login
                WHERE s.token = ?
                """,
                (token,),
            ).fetchone()
        except Exception:
            row = con.execute(
                """
                SELECT u.login, u.nome, u.perfil, u.ativo, u.email, s.expira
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
    email = ""
    telefone = ""
    try:
        email = row["email"] or ""
    except Exception:
        email = ""
    try:
        telefone = row["telefone"] or ""
    except Exception:
        telefone = ""
    return {
        "login": row["login"],
        "nome": row["nome"],
        "perfil": row["perfil"],
        "email": email,
        "telefone": telefone,
    }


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


def sistema_get(chave: str) -> str | None:
    with conectar() as con:
        row = con.execute("SELECT valor FROM sistema WHERE chave = ?", (chave,)).fetchone()
    if row is None:
        return None
    return row["valor"] if isinstance(row, dict) else row[0]


def sistema_set(chave: str, valor: str) -> None:
    with conectar() as con:
        con.execute(
            """
            INSERT INTO sistema (chave, valor, atualizado_em)
            VALUES (?, ?, ?)
            ON CONFLICT(chave) DO UPDATE SET
              valor = excluded.valor,
              atualizado_em = excluded.atualizado_em
            """,
            (chave, str(valor), time.time()),
        )
        con.commit()


def buscar_usuario_por_login_ou_email(ident: str) -> dict | None:
    ident = (ident or "").strip()
    if not ident:
        return None
    login = ident.casefold()[:40]
    with conectar() as con:
        row = con.execute("SELECT * FROM usuarios WHERE login = ?", (login,)).fetchone()
        if row is None and "@" in ident:
            row = con.execute(
                "SELECT * FROM usuarios WHERE lower(email) = ? AND ativo = 1",
                (ident.casefold(),),
            ).fetchone()
    if row is None:
        return None
    return _row_usuario(row)


def criar_token_reset(login: str, horas: float = 2.0) -> str:
    token = secrets.token_urlsafe(32)
    with conectar() as con:
        con.execute("DELETE FROM reset_senha WHERE expira < ? OR login = ?", (time.time(), login))
        con.execute(
            "INSERT INTO reset_senha (token, login, expira) VALUES (?, ?, ?)",
            (token, login, time.time() + horas * 3600),
        )
        con.commit()
    return token


def consumir_token_reset(token: str, senha_nova: str) -> str | None:
    token = (token or "").strip()
    if not token:
        return "Link inválido."
    if len(senha_nova or "") < 3:
        return "A nova senha precisa ter pelo menos 3 caracteres."
    with conectar() as con:
        row = con.execute(
            "SELECT login, expira FROM reset_senha WHERE token = ?", (token,)
        ).fetchone()
        if row is None:
            return "Link inválido ou já usado."
        if float(row["expira"]) < time.time():
            con.execute("DELETE FROM reset_senha WHERE token = ?", (token,))
            con.commit()
            return "Este link expirou. Peça outro."
        login = row["login"]
        salt, digest = hash_senha(senha_nova)
        con.execute(
            "UPDATE usuarios SET senha_hash = ?, salt = ? WHERE login = ?",
            (digest, salt, login),
        )
        con.execute("DELETE FROM reset_senha WHERE login = ?", (login,))
        con.execute("DELETE FROM sessoes WHERE login = ?", (login,))
        con.commit()
    return None


def matriz_permissoes() -> dict[str, list[str]]:
    """Retorna {perfil: [paginas visíveis]} com overrides do banco ou padrão."""
    padrao = {p: list(papeis.PAGINAS[p]) for p in papeis.PERFIS}
    with conectar() as con:
        rows = con.execute(
            "SELECT perfil, pagina, visivel FROM perfil_paginas"
        ).fetchall()
    if not rows:
        return padrao
    # Se há overrides, começa vazio e só inclui visível=1
    mapa: dict[str, list[str]] = {p: [] for p in papeis.PERFIS}
    tem = set()
    for row in rows:
        perfil = (row["perfil"] if isinstance(row, dict) else row[0]) or ""
        pagina = (row["pagina"] if isinstance(row, dict) else row[1]) or ""
        visivel = int(row["visivel"] if isinstance(row, dict) else row[2])
        perfil = perfil.casefold()
        if perfil not in mapa:
            continue
        tem.add(perfil)
        if visivel:
            if pagina not in mapa[perfil]:
                mapa[perfil].append(pagina)
    # Perfis sem nenhuma linha no banco ficam no padrão
    for p in papeis.PERFIS:
        if p not in tem:
            mapa[p] = list(padrao[p])
    # Admin sempre vê Usuários
    if "Usuários" not in mapa["admin"]:
        mapa["admin"].append("Usuários")
    return mapa


def salvar_matriz_permissoes(matriz: dict) -> str | None:
    """matriz: {perfil: [paginas]}."""
    if not isinstance(matriz, dict):
        return "Matriz inválida."
    todas = list(modelo.PAGINAS)
    with conectar() as con:
        con.execute("DELETE FROM perfil_paginas")
        for perfil in papeis.PERFIS:
            paginas = matriz.get(perfil) or []
            if not isinstance(paginas, list):
                continue
            escolhidas = [p for p in todas if p in paginas]
            if perfil == "admin" and "Usuários" not in escolhidas:
                escolhidas.append("Usuários")
            if not escolhidas:
                escolhidas = ["Gestão", "Minha conta"] if "Minha conta" in todas else ["Gestão"]
            for pagina in todas:
                con.execute(
                    "INSERT INTO perfil_paginas (perfil, pagina, visivel) VALUES (?, ?, ?)",
                    (perfil, pagina, 1 if pagina in escolhidas else 0),
                )
        con.commit()
    return None


def paginas_do_perfil(perfil: str) -> tuple[str, ...]:
    perfil = (perfil or "").casefold()
    matriz = matriz_permissoes()
    lista = matriz.get(perfil) or matriz.get("visualizacao") or ["Gestão"]
    return tuple(lista)
