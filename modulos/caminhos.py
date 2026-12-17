"""Pastas do projeto. Tudo fica no computador da fábrica."""

from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
BANCO = RAIZ / "dados.sqlite"
RELATORIOS = RAIZ / "relatorios"
ASSETS = RAIZ / "assets"
FONTES = ASSETS / "fontes"
SCHEMA = RAIZ / "sql" / "schema.sql"
VERSAO = "1.0.0"


def logo_arquivo() -> Path | None:
    candidatos = []
    try:
        from modulos.banco import config_get

        bruto = config_get("logo", "").strip()
        if bruto:
            caminho = Path(bruto)
            if not caminho.is_absolute():
                caminho = RAIZ / caminho
            candidatos.append(caminho.resolve())
    except Exception:
        pass
    candidatos.extend(ASSETS / nome for nome in ("logo.png", "logo.jpg", "logo.jpeg"))
    raiz = RAIZ.resolve()
    for caminho in candidatos:
        try:
            resolvido = caminho.resolve()
        except OSError:
            continue
        if raiz not in resolvido.parents and resolvido != raiz:
            continue
        if resolvido.is_file() and resolvido.suffix.lower() in {".png", ".jpg", ".jpeg"}:
            return resolvido
    return None
