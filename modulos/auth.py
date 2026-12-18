"""Contas locais. A senha nunca é gravada em texto puro."""

from __future__ import annotations

import hashlib
import hmac
import secrets

from modulos.banco import agora, apos_gravar, conectar
from modulos.formato import texto

ITERACOES = 100_000


def hash_senha(senha: str, salt_hex: str | None = None) -> tuple[str, str]:
    salt = bytes.fromhex(salt_hex) if salt_hex else secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", senha.encode("utf-8"), salt, ITERACOES)
    return salt.hex(), digest.hex()


def conferir_senha(senha: str, salt_hex: str, digest_hex: str) -> bool:
    _, calculado = hash_senha(senha, salt_hex)
    return hmac.compare_digest(calculado, digest_hex)


def entrar(login: str, senha: str):
    usuario = texto(login, 40).casefold()
    with conectar() as con:
        row = con.execute("SELECT * FROM usuarios WHERE login = ?", (usuario,)).fetchone()
        if row is None or not conferir_senha(senha, row["salt"], row["senha_hash"]):
            return None, "Usuário ou senha não conferem."
        if not row["ativo"]:
            return None, "Este usuário está desativado. Peça a um administrador."
        con.execute("UPDATE usuarios SET ultimo_login = ? WHERE login = ?", (agora(), usuario))
        con.commit()
    return dict(row), None


def listar_usuarios():
    with conectar() as con:
        rows = con.execute(
            "SELECT login, nome, perfil, ativo, criado_em, ultimo_login, senha_inicial FROM usuarios ORDER BY nome"
        ).fetchall()
    return [dict(row) for row in rows]


def criar_usuario(login: str, nome: str, senha: str, perfil: str):
    usuario = texto(login, 40).casefold()
    nome_limpo = texto(nome, 80)
    if len(usuario) < 3 or not nome_limpo:
        return "Informe nome e login com pelo menos 3 caracteres."
    if len(senha) < 3:
        return "A senha precisa ter pelo menos 3 caracteres."
    if perfil not in {"admin", "operador"}:
        return "Escolha o perfil administrador ou operador."
    salt, digest = hash_senha(senha)
    try:
        with conectar() as con:
            con.execute(
                """
                INSERT INTO usuarios (login, nome, senha_hash, salt, perfil, ativo, criado_em, senha_inicial)
                VALUES (?, ?, ?, ?, ?, 1, ?, 0)
                """,
                (usuario, nome_limpo, digest, salt, perfil, agora()),
            )
            con.commit()
    except Exception:
        return "Já existe um usuário com este login."
    apos_gravar()
    return None


def redefinir_senha(login: str, senha: str):
    if len(senha) < 3:
        return "A senha precisa ter pelo menos 3 caracteres."
    salt, digest = hash_senha(senha)
    with conectar() as con:
        cur = con.execute(
            "UPDATE usuarios SET senha_hash = ?, salt = ?, senha_inicial = 0 WHERE login = ?",
            (digest, salt, texto(login, 40).casefold()),
        )
        con.commit()
    if cur.rowcount == 0:
        return "Usuário não encontrado."
    apos_gravar()
    return None


def trocar_propria_senha(login: str, atual: str, nova: str):
    if len(nova) < 4:
        return "A nova senha precisa ter pelo menos 4 caracteres."
    with conectar() as con:
        row = con.execute("SELECT salt, senha_hash FROM usuarios WHERE login = ?", (login,)).fetchone()
        if row is None or not conferir_senha(atual, row["salt"], row["senha_hash"]):
            return "A senha atual não confere."
        salt, digest = hash_senha(nova)
        con.execute(
            "UPDATE usuarios SET senha_hash = ?, salt = ?, senha_inicial = 0 WHERE login = ?",
            (digest, salt, login),
        )
        con.commit()
    apos_gravar()
    return None


def alternar_ativo(login: str, ativo: bool, quem: str):
    usuario = texto(login, 40).casefold()
    if usuario == quem and not ativo:
        return "Você não pode desativar a própria conta enquanto está usando o painel."
    with conectar() as con:
        if not ativo:
            admins = con.execute(
                "SELECT COUNT(*) AS n FROM usuarios WHERE perfil = 'admin' AND ativo = 1 AND login <> ?",
                (usuario,),
            ).fetchone()["n"]
            alvo = con.execute("SELECT perfil, ativo FROM usuarios WHERE login = ?", (usuario,)).fetchone()
            if alvo and alvo["perfil"] == "admin" and alvo["ativo"] and admins == 0:
                return "É preciso manter pelo menos um administrador ativo."
        con.execute("UPDATE usuarios SET ativo = ? WHERE login = ?", (1 if ativo else 0, usuario))
        con.commit()
    apos_gravar()
    return None
