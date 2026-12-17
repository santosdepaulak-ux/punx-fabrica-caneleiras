"""Painel local da fábrica de caneleiras.

No computador da fábrica:
    streamlit run app.py --server.address 0.0.0.0 --server.port 8501
"""

from __future__ import annotations

import streamlit as st

from modulos.banco import iniciar
from modulos.auth import entrar
from modulos.caminhos import VERSAO
from modulos.telas import PAGINAS
from modulos.tema import alerta, aplicar_css, menu, mostrar_logo

st.set_page_config(
    page_title="Caneleiras",
    page_icon="◼",
    layout="wide",
    initial_sidebar_state="expanded",
)

iniciar()
aplicar_css()


def tela_login() -> None:
    st.markdown("<div class='login-card'>", unsafe_allow_html=True)
    mostrar_logo(96)
    st.markdown("## Entrar")
    st.caption("Fábrica de caneleiras · estoque, custos e preço")
    with st.form("login"):
        usuario = st.text_input("Usuário", key="login_usuario")
        senha = st.text_input("Senha", type="password", key="login_senha")
        entrar_click = st.form_submit_button("Entrar")
    if entrar_click:
        conta, erro = entrar(usuario, senha)
        if erro:
            alerta(erro)
        else:
            st.session_state["usuario"] = {
                "login": conta["login"],
                "nome": conta["nome"],
                "perfil": conta["perfil"],
                "senha_inicial": conta["senha_inicial"],
            }
            st.session_state["pagina"] = "painel"
            st.rerun()
    empresa = "Fábrica de caneleiras"
    try:
        from modulos.banco import config_get

        empresa = config_get("empresa", empresa)
    except Exception:
        pass
    st.caption(f"{empresa} · versão {VERSAO}")
    st.markdown("</div>", unsafe_allow_html=True)


def itens_menu(perfil: str):
    itens = [
        ("painel", "Painel geral"),
        ("fixos", "Custos fixos"),
        ("ml", "Mercado Livre"),
        ("shopee", "Shopee"),
        ("producao", "Produção e custos do dia"),
        ("estoque", "Estoque"),
        ("vendas", "Vendas"),
        ("relatorios", "Relatórios"),
        ("meus", "Meus dados"),
    ]
    if perfil == "admin":
        itens.extend([("usuarios", "Gerenciar usuários"), ("config", "Configurações")])
    return itens


conta = st.session_state.get("usuario")
if not conta:
    tela_login()
    st.stop()

if not st.session_state.get("editando"):
    from streamlit_autorefresh import st_autorefresh

    st_autorefresh(interval=5000, key="sync_fabrica")

itens = itens_menu(conta["perfil"])
pagina = menu(conta, itens)
rotulos = dict(itens)
chaves = [chave for chave, _rotulo in itens]
if pagina not in chaves:
    pagina = chaves[0]
escolha = st.selectbox(
    "Mudar de tela",
    chaves,
    index=chaves.index(pagina),
    format_func=lambda chave: rotulos[chave],
    placeholder="Escolha a tela",
)
if escolha != pagina:
    st.session_state["pagina"] = escolha
    st.session_state["editando"] = False
    st.rerun()
if conta.get("senha_inicial") and pagina != "meus":
    alerta("A senha inicial ainda é admin. Troque em Meus dados quando puder. Nada fica bloqueado por isso.")
try:
    PAGINAS[pagina](conta)
except Exception:
    alerta("Não consegui concluir esta tela. Confira os números e tente de novo. O que já estava salvo continua no computador.")
