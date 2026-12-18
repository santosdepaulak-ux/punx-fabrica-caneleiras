"""Perfis e permissões do painel PUNX."""

from __future__ import annotations

PERFIS = (
    "admin",
    "operador",
    "financeiro",
    "estoque",
    "visualizacao",
)

ROTULOS = {
    "admin": "Admin",
    "operador": "Operador",
    "financeiro": "Financeiro",
    "estoque": "Estoque",
    "visualizacao": "Só visualização",
}

# Páginas que cada perfil vê no menu.
PAGINAS = {
    "admin": (
        "Gestão",
        "Meta diária",
        "Simulador",
        "Custos fixos",
        "Mercado Livre",
        "Shopee",
        "Painel",
        "Estoque",
        "Baixa QR",
        "Minha conta",
        "Usuários",
    ),
    "operador": (
        "Gestão",
        "Meta diária",
        "Simulador",
        "Painel",
        "Estoque",
        "Baixa QR",
        "Minha conta",
    ),
    "financeiro": (
        "Gestão",
        "Meta diária",
        "Simulador",
        "Custos fixos",
        "Mercado Livre",
        "Shopee",
        "Painel",
        "Minha conta",
    ),
    "estoque": (
        "Gestão",
        "Meta diária",
        "Estoque",
        "Baixa QR",
        "Minha conta",
    ),
    "visualizacao": (
        "Gestão",
        "Meta diária",
        "Simulador",
        "Custos fixos",
        "Mercado Livre",
        "Shopee",
        "Painel",
        "Estoque",
        "Minha conta",
    ),
}

# Campos sensíveis que só admin (e às vezes financeiro) altera.
CAMPOS_ADMIN = (
    "comissao_ml",
    "comissao_shopee",
    "taxa_fixa_shopee",
    "faixa_shopee",
    "dias_mes",
    "custos",
    "meta_dia",
)


def valido(perfil: str) -> bool:
    return (perfil or "").strip().casefold() in PERFIS


def rotulo(perfil: str) -> str:
    return ROTULOS.get((perfil or "").casefold(), perfil or "—")


def paginas_de(perfil: str) -> tuple[str, ...]:
    # Overrides salvos pelo admin em Usuários → Permissões Existentes.
    try:
        import persistencia as _persist

        return _persist.paginas_do_perfil(perfil)
    except Exception:
        return PAGINAS.get((perfil or "").casefold(), PAGINAS["visualizacao"])


def pode_escrever(perfil: str) -> bool:
    return (perfil or "").casefold() != "visualizacao"


def pode_usuarios(perfil: str) -> bool:
    return (perfil or "").casefold() == "admin"


def pode_meta(perfil: str) -> bool:
    return (perfil or "").casefold() == "admin"


def pode_custos_taxas(perfil: str) -> bool:
    return (perfil or "").casefold() in {"admin", "financeiro"}


def pode_estoque_escrever(perfil: str) -> bool:
    return (perfil or "").casefold() in {"admin", "operador", "estoque"}


def pode_producao(perfil: str) -> bool:
    return (perfil or "").casefold() in {"admin", "operador", "estoque"}


def aplicar_leitura(est: dict, user: dict, atual: dict) -> dict:
    """Impede que perfis sem permissão gravam campos protegidos."""
    perfil = (user.get("perfil") or "").casefold()
    if perfil == "admin":
        return est
    if not pode_escrever(perfil):
        # Visualização: devolve estado do servidor, só permite mudar página.
        pagina = est.get("pagina")
        atual2 = dict(atual)
        if pagina in paginas_de(perfil):
            atual2["pagina"] = pagina
        return atual2
    protegidos = list(CAMPOS_ADMIN)
    if not pode_custos_taxas(perfil):
        for chave in protegidos:
            est[chave] = atual[chave]
    else:
        # Financeiro pode custos/taxas, mas não meta.
        est["meta_dia"] = atual["meta_dia"]
    if not pode_estoque_escrever(perfil):
        for chave in ("tecidos", "outros", "ultima_baixa", "conv_metros", "conv_largura"):
            est[chave] = atual[chave]
    return est
