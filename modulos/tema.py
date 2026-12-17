"""Aparência branca, preta e vermelha, com ícones simples em SVG."""

from __future__ import annotations

import html

import streamlit as st

from modulos.caminhos import VERSAO, logo_arquivo
from modulos.banco import config_get

ICONES = {
    "calcular": "M4 5h16M4 12h10M4 19h16M18 10v8M15 14h6",
    "caixa": "M3 7l9-4 9 4-9 4-9-4zM3 7v10l9 4 9-4V7M12 11v10",
    "caminhao": "M3 7h11v8H3zM14 10h4l3 3v2h-7zM7 18a2 2 0 1 0 0-4 2 2 0 0 0 0 4zM17 18a2 2 0 1 0 0-4 2 2 0 0 0 0 4z",
    "etiqueta": "M3 12V4h8l10 10-8 8L3 12zM7 8h.01",
    "usuario": "M12 12a4 4 0 1 0-4-4 4 4 0 0 0 4 4zM4 20a8 8 0 0 1 16 0",
    "sair": "M10 7V5a2 2 0 0 1 2-2h7v18h-7a2 2 0 0 1-2-2v-2M15 12H3M6 9l-3 3 3 3",
    "pdf": "M6 3h8l4 4v14H6zM14 3v5h5M8 13h8M8 17h5",
    "grafico": "M4 19V5M4 19h16M8 16v-5M12 16V8M16 16v-3",
    "alerta": "M12 3l9 16H3zM12 10v4M12 17h.01",
}


def icone(nome: str, tamanho: int = 18) -> str:
    traco = ICONES.get(nome, ICONES["etiqueta"])
    return (
        f"<svg class='ico' width='{tamanho}' height='{tamanho}' viewBox='0 0 24 24' "
        "fill='none' stroke='currentColor' stroke-width='1.8' stroke-linecap='round' stroke-linejoin='round'>"
        f"<path d='{traco}'/></svg>"
    )


def e(valor) -> str:
    return html.escape("" if valor is None else str(valor), quote=True)


def aplicar_css() -> None:
    st.markdown(
        """
        <style>
        :root { color-scheme: light; }
        html, body, [data-testid="stAppViewContainer"] { background:#fff; color:#111; }
        [data-testid="stHeader"], [data-testid="stToolbar"] { background:#fff !important; }
        #MainMenu, footer, [data-testid="stToolbar"], [data-testid="stDecoration"], [data-testid="stAppDeployButton"] { visibility: hidden; height: 0; }
        .block-container { padding-top: 1.2rem; animation: entra .22s ease; }
        @keyframes entra { from { opacity: 0; transform: translateY(6px); } to { opacity: 1; transform: none; } }
        [data-testid="stSidebar"] { background:#111 !important; border-right: 0; }
        [data-testid="stSidebar"] * { color:#fff; }
        [data-testid="stSidebar"] a { color:#fff; }
        [data-testid="stSidebar"] button {
            width: 100%; text-align: left; background:#1a1a1a; color:#fff;
            border: 1px solid #2a2a2a; border-radius: 10px; transition: transform .18s ease, box-shadow .18s ease, background .18s ease;
        }
        [data-testid="stSidebar"] button:hover { transform: translateY(-1px); box-shadow: 0 8px 18px rgba(0,0,0,.28); }
        [data-testid="stSidebar"] button[kind="primary"] {
            background:#C8102E; border-color:#8E0B20; box-shadow: inset 3px 0 0 #fff;
        }
        [data-testid="stTextInput"] input,
        [data-testid="stNumberInput"] input,
        [data-testid="stDateInput"] input,
        [data-testid="stSelectbox"] [data-baseweb="select"] > div,
        [data-testid="stSelectbox"] input {
            background:#fff !important; color:#111 !important; border-color:#E6E6E6 !important;
        }
        .stButton > button, .stDownloadButton > button, .stFormSubmitButton > button {
            border-radius: 10px; border: 1px solid #111; background:#111; color:#fff;
            transition: transform .18s ease, box-shadow .18s ease;
        }
        .stButton > button:hover, .stDownloadButton > button:hover, .stFormSubmitButton > button:hover {
            transform: translateY(-1px); box-shadow: 0 8px 18px rgba(17,17,17,.16); border-color:#C8102E; color:#fff;
        }
        .stFormSubmitButton > button { background:#C8102E; border-color:#8E0B20; }
        h1, h2, h3 { color:#111; letter-spacing: -0.02em; }
        .marca-svg { width: 72px; height: 46px; }
        .aviso-logo { color:#6B6B6B; font-size: .85rem; }
        .nota, .alerta {
            background:#fff; border:1px solid #E6E6E6; border-radius:12px; padding:12px 14px; color:#111;
            box-shadow: 0 8px 24px rgba(17,17,17,.04);
        }
        .alerta { background:#FDECEA; border-color:#C8102E; }
        .grade { display:grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap:12px; margin: 8px 0 16px; }
        .kpi {
            background:#fff; border:1px solid #E6E6E6; border-radius:12px; padding:14px 14px 12px;
            box-shadow: 0 10px 24px rgba(17,17,17,.05); transition: transform .18s ease, box-shadow .18s ease;
            min-height: 118px;
        }
        .kpi:hover { transform: translateY(-2px); box-shadow: 0 14px 28px rgba(17,17,17,.08); }
        .kpi .topo { display:flex; align-items:center; gap:8px; color:#C8102E; font-weight:600; font-size:.92rem; }
        .kpi strong { display:block; margin-top:8px; font-size:1.55rem; line-height:1.15; color:#111; }
        .kpi p { margin:6px 0 0; color:#6B6B6B; font-size:.82rem; }
        .rolagem { overflow:auto; border:1px solid #E6E6E6; border-radius:12px; background:#fff; max-width:100%; }
        table.grade-dados { width:100%; border-collapse:collapse; min-width: 36rem; }
        table.grade-dados th { background:#111; color:#fff; text-align:left; padding:8px; font-weight:600; }
        table.grade-dados td { padding:8px; border-bottom:1px solid #E6E6E6; color:#111; }
        table.grade-dados td.num, table.grade-dados th.num { text-align:right; }
        table.grade-dados tr.baixo { background:#FDECEA; }
        table.grade-dados tfoot td { font-weight:700; background:#fff; }
        .login-card { max-width: 420px; margin: 4vh auto 0; }
        @media (min-width: 801px) {
            [data-testid="stSelectbox"]:has(input[aria-label="Mudar de tela"]) { display: none; }
        }
        @media (max-width: 800px) {
            .block-container { padding-left: .8rem; padding-right: .8rem; }
            .kpi strong { font-size: 1.3rem; }
            /* No celular a barra lateral cobre a tela. A troca fica no seletor "Mudar de tela". */
            section[data-testid="stSidebar"],
            [data-testid="stSidebarCollapsedControl"],
            [data-testid="stHeader"] {
                display: none !important;
            }
            [data-testid="stMainBlockContainer"] { padding-top: .4rem !important; }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def marca_svg() -> str:
    return """
    <svg class="marca-svg" viewBox="0 0 86 48" aria-hidden="true">
      <rect x="1" y="8" width="84" height="32" rx="16" fill="#fff" stroke="#C8102E" stroke-width="3"/>
      <path d="M18 24c6-8 14-8 20 0 6 8 14 8 20 0" fill="none" stroke="#C8102E" stroke-width="3" stroke-linecap="round"/>
    </svg>
    """


def bloco_logo(altura: int = 72) -> str:
    arquivo = logo_arquivo()
    if arquivo is not None:
        return ""
    return marca_svg() + "<p class='aviso-logo'>Adicione sua logo em assets/logo.png</p>"


def mostrar_logo(altura: int = 72) -> None:
    arquivo = logo_arquivo()
    if arquivo is not None:
        st.image(str(arquivo), width=altura)
    else:
        st.markdown(bloco_logo(altura), unsafe_allow_html=True)


def cabecalho(titulo: str, texto_ajuda: str = "") -> None:
    empresa = e(config_get("empresa", "Fábrica de caneleiras"))
    st.markdown(
        f"<p style='margin:0;color:#6B6B6B'>{empresa} · 1 caneleira = 1 perna de 50 cm × 45 cm · 1 par = 2 pernas</p>",
        unsafe_allow_html=True,
    )
    st.title(titulo)
    if texto_ajuda:
        st.markdown(f"<div class='nota'>{e(texto_ajuda)}</div>", unsafe_allow_html=True)


def kpis(itens: list[tuple]) -> None:
    blocos = []
    for titulo, valor, detalhe, nome_icone in itens:
        blocos.append(
            "<article class='kpi'>"
            f"<div class='topo'>{icone(nome_icone)}<span>{e(titulo)}</span></div>"
            f"<strong>{e(valor)}</strong><p>{e(detalhe)}</p></article>"
        )
    st.markdown(f"<div class='grade'>{''.join(blocos)}</div>", unsafe_allow_html=True)


def tabela(colunas, linhas, alinhamentos=None, rodape=None, baixas=None) -> None:
    alinhamentos = alinhamentos or ["left"] * len(colunas)
    cabeca = "".join(
        f"<th class='{'num' if alinhamentos[i] == 'right' else ''}'>{e(col)}</th>" for i, col in enumerate(colunas)
    )
    corpo = []
    for indice, linha in enumerate(linhas):
        classe = " class='baixo'" if baixas and indice in baixas else ""
        celulas = []
        for i, celula in enumerate(linha):
            classe_td = " class='num'" if alinhamentos[i] == "right" else ""
            celulas.append(f"<td{classe_td}>{e(celula)}</td>")
        corpo.append(f"<tr{classe}>{''.join(celulas)}</tr>")
    fim = ""
    if rodape:
        celulas = []
        for i, celula in enumerate(rodape):
            classe_td = " class='num'" if alinhamentos[i] == "right" else ""
            celulas.append(f"<td{classe_td}>{e(celula)}</td>")
        fim = f"<tfoot><tr>{''.join(celulas)}</tr></tfoot>"
    if not linhas:
        corpo.append(f"<tr><td colspan='{len(colunas)}'>Sem dados lançados</td></tr>")
    st.markdown(
        f"<div class='rolagem'><table class='grade-dados'><thead><tr>{cabeca}</tr></thead><tbody>{''.join(corpo)}</tbody>{fim}</table></div>",
        unsafe_allow_html=True,
    )


def nota(mensagem: str) -> None:
    st.markdown(f"<div class='nota'>{e(mensagem)}</div>", unsafe_allow_html=True)


def alerta(mensagem: str) -> None:
    st.markdown(
        f"<div class='alerta'>{icone('alerta')} {e(mensagem)}</div>",
        unsafe_allow_html=True,
    )


def menu(usuario: dict, itens: list[tuple[str, str]]) -> str:
    with st.sidebar:
        mostrar_logo(120)
        st.markdown("### Caneleiras")
        atual = st.session_state.get("pagina", itens[0][0])
        for chave, rotulo in itens:
            if st.button(rotulo, key=f"menu_{chave}", type="primary" if atual == chave else "secondary"):
                st.session_state["pagina"] = chave
                st.session_state["editando"] = False
                st.rerun()
        st.markdown("---")
        if st.button("Sair", key="sair"):
            st.session_state.pop("usuario", None)
            st.session_state["pagina"] = "painel"
            st.rerun()
        st.caption(f"{usuario['nome']} · {usuario['perfil']} · v{VERSAO}")
    return st.session_state.get("pagina", itens[0][0])
