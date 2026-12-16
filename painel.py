"""Telas do painel: custos, canais, produção e estoque.

Este arquivo é o roteiro que o Streamlit executa. O ponto de entrada
publicado fica em app.py.
"""

from __future__ import annotations

import inspect
import traceback
from io import BytesIO

import pandas as pd
import streamlit as st

import acesso
import banco
import calculos
import formato

st.set_page_config(
    page_title="Caneleiras — produção e preços",
    page_icon=":material/straighten:",
    layout="wide",
    initial_sidebar_state="expanded",
)

PAGINAS = [
    "Custos fixos",
    "Mercado Livre",
    "Shopee",
    "Painel",
    "Estoque",
]

CSS = """
<style>
    .stApp { background-color: #F2F2F2; color: #404040; }
    h1, h2, h3, h4, p, label, li { color: #404040; }
    h1 { font-size: 1.7rem !important; font-weight: 700 !important; margin-bottom: 0.2rem !important; }
    h2 { font-size: 1.15rem !important; font-weight: 700 !important; color: #404040 !important; }
    [data-testid="stHeader"] { background-color: #F2F2F2; }
    [data-testid="stSidebar"] { background-color: #D9D9D9; }
    [data-testid="stSidebar"] * { color: #404040 !important; }
    .block-container { padding-top: 1.1rem; max-width: 1280px; }
    .nota, .aviso {
        background: #FFFFFF;
        border: 1px solid #D9D9D9;
        border-left: 4px solid #595959;
        color: #404040;
        padding: 12px 14px;
        margin: 0 0 14px 0;
        line-height: 1.45;
    }
    .faixa-topo {
        display: flex;
        justify-content: space-between;
        gap: 16px;
        align-items: flex-end;
        margin: 0 0 12px 0;
        padding-bottom: 10px;
        border-bottom: 1px solid #D9D9D9;
    }
    .marca {
        color: #595959;
        font-size: 0.78rem;
        font-weight: 700;
        letter-spacing: 0.08em;
        text-transform: uppercase;
    }
    .sub { color: #595959; font-size: 0.95rem; }
    .kpi {
        background: #FFFFFF;
        border: 1px solid #D9D9D9;
        border-top: 3px solid #595959;
        border-radius: 6px;
        padding: 14px 16px;
        min-height: 118px;
        box-sizing: border-box;
        margin-bottom: 12px;
    }
    .kpi .rotulo { color: #595959; font-size: 0.92rem; font-weight: 700; }
    .kpi .valor {
        color: #404040;
        font-weight: 700;
        font-size: 1.55rem;
        line-height: 1.25;
        margin: 6px 0;
        word-wrap: break-word;
    }
    .kpi .valor.texto { font-size: 1rem; font-weight: 600; }
    .kpi .detalhe { color: #595959; font-size: 0.88rem; line-height: 1.35; }
    .kpi .linha {
        display: flex;
        justify-content: space-between;
        gap: 12px;
        color: #404040;
        font-size: 0.95rem;
        margin-top: 4px;
    }
    .kpi .linha strong { font-weight: 700; }
    .rolagem { overflow-x: auto; margin: 4px 0 12px 0; }
    table.painel {
        width: 100%;
        border-collapse: collapse;
        background: #FFFFFF;
        color: #404040;
        font-size: 0.95rem;
    }
    table.painel th {
        background: #D9D9D9;
        color: #404040;
        font-weight: 700;
        text-align: left;
        padding: 8px 10px;
        white-space: nowrap;
    }
    table.painel td {
        background: #FFFFFF;
        color: #404040;
        border-bottom: 1px solid #D9D9D9;
        padding: 8px 10px;
        vertical-align: top;
    }
    table.painel tr.total td {
        font-weight: 700;
        background: #F2F2F2;
    }
    table.painel tr.gargalo td {
        background: #D9D9D9;
        font-weight: 700;
    }
    .lateral {
        display: flex;
        justify-content: space-between;
        gap: 10px;
        background: #FFFFFF;
        border: 1px solid #D9D9D9;
        border-radius: 6px;
        padding: 8px 10px;
        margin: 0 0 8px 0;
        font-size: 0.88rem;
    }
    .lateral strong { font-weight: 700; text-align: right; }
    [data-testid="stDataFrame"] { background: #FFFFFF; border-radius: 6px; }
    div.stButton > button, div.stDownloadButton > button {
        background-color: #595959;
        color: #FFFFFF;
        border: 1px solid #595959;
    }
    div.stButton > button:hover, div.stDownloadButton > button:hover {
        background-color: #404040;
        color: #FFFFFF;
        border-color: #404040;
    }
    @media (max-width: 800px) {
        .faixa-topo { flex-direction: column; align-items: flex-start; }
        [data-testid="stHorizontalBlock"] { flex-wrap: wrap; }
        [data-testid="stHorizontalBlock"] > div[data-testid="column"] {
            width: 100% !important;
            flex: 1 1 100% !important;
            min-width: 100% !important;
        }
        .kpi .valor { font-size: 1.3rem; }
    }
</style>
"""
st.markdown(CSS, unsafe_allow_html=True)


def kw_largura(funcao) -> dict:
    try:
        params = inspect.signature(funcao).parameters
    except (TypeError, ValueError):
        return {}
    if "width" in params:
        return {"width": "stretch"}
    if "use_container_width" in params:
        return {"use_container_width": True}
    return {}


def esc(texto) -> str:
    return (
        str(texto)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def nota(texto: str) -> None:
    st.markdown(f"<div class='nota'>{esc(texto)}</div>", unsafe_allow_html=True)


def aviso(texto: str) -> None:
    st.markdown(f"<div class='aviso'>{esc(texto)}</div>", unsafe_allow_html=True)


def card(titulo: str, valor: str, detalhe: str = "", longo: bool = False) -> None:
    classe = "valor texto" if longo else "valor"
    detalhe_html = f"<div class='detalhe'>{esc(detalhe)}</div>" if detalhe else ""
    st.markdown(
        (
            "<div class='kpi'>"
            f"<div class='rotulo'>{esc(titulo)}</div>"
            f"<div class='{classe}'>{esc(valor)}</div>"
            f"{detalhe_html}"
            "</div>"
        ),
        unsafe_allow_html=True,
    )


def card_preco(titulo: str, preco, lucro, comissao, mensagem: str, detalhe: str) -> None:
    if mensagem:
        st.markdown(
            (
                "<div class='kpi'>"
                f"<div class='rotulo'>{esc(titulo)}</div>"
                f"<div class='valor texto'>{esc(mensagem)}</div>"
                "</div>"
            ),
            unsafe_allow_html=True,
        )
        return
    st.markdown(
        (
            "<div class='kpi'>"
            f"<div class='rotulo'>{esc(titulo)}</div>"
            "<div class='detalhe'>Preço sugerido</div>"
            f"<div class='valor'>{esc(formato.moeda(preco))}</div>"
            "<div class='linha'><span>Lucro por caneleira</span>"
            f"<strong>{esc(formato.moeda(lucro))}</strong></div>"
            "<div class='linha'><span>Comissão por venda</span>"
            f"<strong>{esc(formato.moeda(comissao))}</strong></div>"
            f"<div class='detalhe' style='margin-top:8px'>{esc(detalhe)}</div>"
            "</div>"
        ),
        unsafe_allow_html=True,
    )


def grade(itens, colunas: int = 4) -> None:
    for inicio in range(0, len(itens), colunas):
        bloco = itens[inicio : inicio + colunas]
        cols = st.columns(colunas)
        for coluna, item in zip(cols, bloco):
            with coluna:
                card(*item)


def tabela_html(colunas, linhas, alinhamentos=None, rodape=None, classes=None) -> None:
    alinhamentos = alinhamentos or ["left"] * len(colunas)
    cabecalho = "".join(
        f"<th style='text-align:{alinhamentos[i]}'>{esc(nome)}</th>"
        for i, nome in enumerate(colunas)
    )
    corpo = []
    if not linhas:
        corpo.append(
            f"<tr><td colspan='{len(colunas)}'>Nenhuma linha ainda. Use Adicionar linha.</td></tr>"
        )
    for indice, linha in enumerate(linhas):
        celulas = []
        for i, valor in enumerate(linha):
            celulas.append(f"<td style='text-align:{alinhamentos[i]}'>{esc(valor)}</td>")
        classe = ""
        if classes and indice < len(classes) and classes[indice]:
            classe = f" class='{classes[indice]}'"
        corpo.append(f"<tr{classe}>" + "".join(celulas) + "</tr>")
    if rodape is not None:
        celulas = []
        for i, valor in enumerate(rodape):
            celulas.append(f"<td style='text-align:{alinhamentos[i]}'>{esc(valor)}</td>")
        corpo.append("<tr class='total'>" + "".join(celulas) + "</tr>")
    html = (
        "<div class='rolagem'><table class='painel'><thead><tr>"
        + cabecalho
        + "</tr></thead><tbody>"
        + "".join(corpo)
        + "</tbody></table></div>"
    )
    st.markdown(html, unsafe_allow_html=True)


def csv_bytes(df: pd.DataFrame) -> bytes:
    texto = df.to_csv(index=False, sep=";", decimal=",")
    if not texto.startswith("\ufeff"):
        texto = "\ufeff" + texto
    return texto.encode("utf-8")


def xlsx_bytes(df: pd.DataFrame, planilha: str) -> bytes:
    buffer = BytesIO()
    nome = planilha[:31]
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name=nome)
    return buffer.getvalue()


def botoes_exportar(df: pd.DataFrame, nome_arquivo: str, planilha: str) -> None:
    esquerda, direita = st.columns(2)
    with esquerda:
        st.download_button(
            "Exportar CSV",
            data=csv_bytes(df),
            file_name=f"{nome_arquivo}.csv",
            mime="text/csv",
            key=f"csv_{nome_arquivo}",
            **kw_largura(st.download_button),
        )
    with direita:
        st.download_button(
            "Exportar Excel",
            data=xlsx_bytes(df, planilha),
            file_name=f"{nome_arquivo}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            key=f"xlsx_{nome_arquivo}",
            **kw_largura(st.download_button),
        )
    st.caption("O CSV usa separador ; e UTF-8 com BOM, para abrir no Excel em português.")


def mostrar_avisos() -> None:
    for mensagem in st.session_state.get("avisos", []):
        aviso(mensagem)
    st.session_state.avisos = []


def registrar_avisos(mensagens, rerun: bool = False) -> None:
    unicos = list(dict.fromkeys(m for m in mensagens if m))
    if not unicos:
        return
    if rerun:
        st.session_state.avisos = unicos
        st.rerun()
    for mensagem in unicos:
        aviso(mensagem)


def iniciar_sessao() -> None:
    avisos = []

    dias = banco.get_int("dias_mes", 30)
    if dias < 1 or dias > 31:
        dias = 30
        banco.set_param("dias_mes", "30")
        avisos.append("Os dias do mês precisam ficar entre 1 e 31. O valor voltou para 30.")
    if "dias_mes" not in st.session_state:
        st.session_state.dias_mes = int(dias)

    producao = banco.get_int("producao_dia", 0)
    if producao < 0:
        producao = 0
        banco.set_param("producao_dia", "0")
        avisos.append("A produção do dia não pode ser negativa. O valor voltou para zero.")
    if "producao_dia" not in st.session_state:
        st.session_state.producao_dia = int(producao)

    def percentual(chave, padrao, nome):
        valor = banco.get_float(chave, padrao)
        if valor < 0 or valor > 100:
            valor = padrao
            banco.set_param(chave, f"{padrao:.2f}")
            avisos.append(
                f"{nome} precisa ficar entre 0% e 100%. O valor voltou para {formato.percentual(padrao)}."
            )
        if chave not in st.session_state:
            st.session_state[chave] = float(valor)

    percentual("margem", 30.0, "A margem de lucro")
    percentual("comissao_ml", 10.5, "A comissão do Mercado Livre")
    percentual("comissao_shopee", 14.0, "A comissão da Shopee")

    taxa = banco.get_float("taxa_fixa_shopee", 20.0)
    if taxa < 0:
        taxa = 20.0
        banco.set_param("taxa_fixa_shopee", "20.00")
        avisos.append("A taxa fixa da Shopee não pode ser negativa. O valor voltou para R$ 20,00.")
    if "taxa_fixa_shopee" not in st.session_state:
        st.session_state.taxa_fixa_shopee = float(taxa)

    faixa = banco.get_param("faixa_shopee", calculos.FAIXA_SHOPEE_PADRAO)
    opcoes = {item[0] for item in calculos.FAIXAS_SHOPEE}
    if faixa not in opcoes:
        faixa = calculos.FAIXA_SHOPEE_PADRAO
        banco.set_param("faixa_shopee", faixa)
    if "faixa_shopee" not in st.session_state:
        st.session_state.faixa_shopee = faixa

    if avisos and not st.session_state.get("avisos_iniciais_mostrados"):
        st.session_state.avisos = avisos
        st.session_state.avisos_iniciais_mostrados = True


def persistir_sessao() -> None:
    pares = {
        "dias_mes": str(int(st.session_state.dias_mes)),
        "producao_dia": str(int(st.session_state.producao_dia)),
        "margem": f"{float(st.session_state.margem):.2f}",
        "comissao_ml": f"{float(st.session_state.comissao_ml):.2f}",
        "comissao_shopee": f"{float(st.session_state.comissao_shopee):.2f}",
        "taxa_fixa_shopee": f"{float(st.session_state.taxa_fixa_shopee):.2f}",
        "faixa_shopee": str(st.session_state.faixa_shopee),
    }
    for chave, valor in pares.items():
        if str(banco.get_param(chave, "")) != valor:
            banco.set_param(chave, valor)


def aplicar_faixa_shopee() -> None:
    faixa = st.session_state.get("campo_faixa_shopee", st.session_state.get("faixa_shopee", calculos.FAIXA_SHOPEE_PADRAO))
    for rotulo, percentual, taxa in calculos.FAIXAS_SHOPEE:
        if rotulo == faixa:
            st.session_state.faixa_shopee = faixa
            st.session_state.comissao_shopee = float(percentual)
            st.session_state.taxa_fixa_shopee = float(taxa)
            st.session_state.campo_comissao_shopee = float(percentual)
            st.session_state.campo_taxa_fixa_shopee = float(taxa)
            banco.set_param("faixa_shopee", faixa)
            banco.set_param("comissao_shopee", f"{percentual:.2f}")
            banco.set_param("taxa_fixa_shopee", f"{taxa:.2f}")
            return


def linhas_tabela(df: pd.DataFrame, colunas_texto, colunas_num):
    linhas = []
    for _, row in df.reset_index(drop=True).iterrows():
        item = []
        for coluna in colunas_texto:
            item.append(formato.para_texto(row[coluna]) if coluna in df.columns else "")
        for coluna in colunas_num:
            numero, _ = formato.para_nao_negativo(row[coluna] if coluna in df.columns else None)
            item.append(numero)
        linhas.append(tuple(item))
    return tuple(linhas)


def limpar_tabela(df: pd.DataFrame, colunas_texto, colunas_num, max_linhas: int, colunas_int=None):
    avisos = []
    corrigiu = False
    inteiras = set(colunas_int or [])
    trabalho = df.copy().reset_index(drop=True)
    for coluna in colunas_texto + colunas_num:
        if coluna not in trabalho.columns:
            trabalho[coluna] = "" if coluna in colunas_texto else None
    if len(trabalho) > max_linhas:
        trabalho = trabalho.iloc[:max_linhas].reset_index(drop=True)
        corrigiu = True
        avisos.append(f"Esta tabela aceita no máximo {max_linhas} linhas. As linhas extras não foram salvas.")

    saida_texto = {coluna: [] for coluna in colunas_texto}
    saida_num = {coluna: [] for coluna in colunas_num}
    for _, row in trabalho.iterrows():
        for coluna in colunas_texto:
            bruto = row[coluna]
            texto = formato.para_texto(bruto)
            if not formato.vazio(bruto) and len(" ".join(str(bruto).split())) > 300:
                avisos.append("Um texto longo foi reduzido para 300 caracteres.")
                corrigiu = True
            saida_texto[coluna].append(texto)
        for coluna in colunas_num:
            numero, mensagem = formato.para_nao_negativo(row[coluna])
            if mensagem:
                avisos.append(mensagem)
                corrigiu = True
            if numero is not None and coluna in inteiras:
                inteiro = float(int(numero + 0.5))
                if abs(inteiro - numero) > 1e-9:
                    corrigiu = True
                    avisos.append("A quantidade foi arredondada para um número inteiro.")
                numero = inteiro
            saida_num[coluna].append(numero)

    dados = {}
    dados.update(saida_texto)
    dados.update(saida_num)
    if len(trabalho) == 0:
        limpo = pd.DataFrame({c: [] for c in colunas_texto + colunas_num})
    else:
        limpo = pd.DataFrame(dados)[colunas_texto + colunas_num]
    return limpo, avisos, corrigiu


def editor_tabela(
    df: pd.DataFrame,
    colunas_texto,
    colunas_num,
    config,
    max_linhas: int,
    chave: str,
    salvar,
    colunas_int=None,
) -> pd.DataFrame:
    base = df.copy()
    for coluna in colunas_texto:
        if coluna not in base.columns:
            base[coluna] = ""
        textos = [
            "" if formato.vazio(valor) else formato.para_texto(valor)
            for valor in base[coluna].tolist()
        ]
        base[coluna] = pd.Series(textos, index=base.index, dtype="object")
    for coluna in colunas_num:
        if coluna not in base.columns:
            base[coluna] = None
        base[coluna] = pd.to_numeric(base[coluna], errors="coerce")
    base = base[colunas_texto + colunas_num].reset_index(drop=True)
    if base.empty:
        for coluna in colunas_texto:
            base[coluna] = pd.Series(dtype="object")
        for coluna in colunas_num:
            base[coluna] = pd.Series(dtype="float64")

    nonce = int(st.session_state.get(f"nonce_{chave}", 0))
    editado = st.data_editor(
        base,
        num_rows="dynamic",
        hide_index=True,
        column_config=config,
        key=f"editor_{chave}_{nonce}",
        **kw_largura(st.data_editor),
    )
    limpo, avisos, corrigiu = limpar_tabela(
        editado, colunas_texto, colunas_num, max_linhas, colunas_int
    )
    if linhas_tabela(limpo, colunas_texto, colunas_num) != linhas_tabela(base, colunas_texto, colunas_num):
        salvar(limpo)

    st.caption("Para apagar uma linha, selecione a linha e pressione Delete. O que você digita é gravado neste computador.")
    botoes = st.columns(2)
    with botoes[0]:
        adicionar = st.button("Adicionar linha", key=f"add_{chave}", **kw_largura(st.button))
    with botoes[1]:
        apagar_vazias = st.button("Apagar linhas em branco", key=f"blank_{chave}", **kw_largura(st.button))

    if adicionar:
        if len(limpo) >= max_linhas:
            registrar_avisos(
                [f"Esta tabela aceita no máximo {max_linhas} linhas."],
                rerun=False,
            )
        else:
            extra = {coluna: [""] for coluna in colunas_texto}
            extra.update({coluna: [None] for coluna in colunas_num})
            novo = pd.concat([limpo, pd.DataFrame(extra)], ignore_index=True)
            salvar(novo)
            st.session_state[f"nonce_{chave}"] = nonce + 1
            st.rerun()
    if apagar_vazias:
        mascara = []
        for _, row in limpo.iterrows():
            vazia = all(formato.vazio(row[c]) for c in colunas_texto + colunas_num)
            mascara.append(not vazia)
        salvar(limpo.loc[mascara].reset_index(drop=True))
        st.session_state[f"nonce_{chave}"] = nonce + 1
        st.rerun()
    if corrigiu:
        salvar(limpo)
        st.session_state[f"nonce_{chave}"] = nonce + 1
        registrar_avisos(avisos, rerun=True)
    return limpo


def coluna_texto(nome: str, ajuda: str = "") -> dict:
    return {
        nome: st.column_config.TextColumn(nome, help=ajuda or None, max_chars=300),
    }


def coluna_numero(nome: str, ajuda: str = "", inteiro: bool = False) -> dict:
    return {
        nome: st.column_config.NumberColumn(
            nome,
            help=ajuda or None,
            min_value=0,
            step=1 if inteiro else 0.01,
            format="%d" if inteiro else "%.2f",
        ),
    }


def coluna_medida(nome: str, ajuda: str = "") -> dict:
    return {
        nome: st.column_config.NumberColumn(
            nome,
            help=ajuda or None,
            min_value=0,
            step=0.001,
            format="%.3f",
        ),
    }


def campo_numero(rotulo, chave, minimo, maximo, passo, ajuda="", formato=None, inteiro=False):
    """O valor fica numa chave separada do widget.

    No Streamlit, a chave do campo some quando a tela muda. A chave estável
    continua disponível nas outras telas e é a que vai para o banco.
    """
    widget = f"campo_{chave}"
    if widget not in st.session_state:
        atual = st.session_state[chave]
        st.session_state[widget] = int(atual) if inteiro else float(atual)
    argumentos = {
        "min_value": minimo,
        "max_value": maximo,
        "step": passo,
        "key": widget,
        "help": ajuda or None,
    }
    if formato:
        argumentos["format"] = formato
    st.number_input(rotulo, **argumentos)
    valor = st.session_state[widget]
    valor = int(valor) if inteiro else float(valor)
    st.session_state[chave] = valor
    return valor


def campo_dias() -> int:
    return campo_numero(
        "Dias no mês para o rateio",
        "dias_mes",
        minimo=1,
        maximo=31,
        passo=1,
        ajuda="Padrão: 30. O mesmo número vale nas telas Custos fixos e Painel.",
        inteiro=True,
    )


def topo() -> None:
    st.markdown(
        (
            "<div class='faixa-topo'>"
            "<div><div class='marca'>Fábrica de caneleiras</div>"
            "<div class='sub'>Estoque, custos fixos e preço de cada canal</div></div>"
            "<div class='sub'>Cada caneleira é uma perna: 50 cm × 45 cm</div>"
            "</div>"
        ),
        unsafe_allow_html=True,
    )


def linha_lateral(rotulo: str, valor: str) -> None:
    st.sidebar.markdown(
        f"<div class='lateral'><span>{esc(rotulo)}</span><strong>{esc(valor)}</strong></div>",
        unsafe_allow_html=True,
    )


def somar_coluna(df: pd.DataFrame, coluna: str) -> float:
    if df.empty or coluna not in df.columns:
        return 0.0
    return calculos.somar(formato.para_numero(v) for v in df[coluna].tolist())


def custo_materiais_de(df: pd.DataFrame) -> float:
    total = 0.0
    if df.empty:
        return total
    for _, row in df.iterrows():
        consumo, _ = formato.para_nao_negativo(row["Consumo no dia"])
        unitario, _ = formato.para_nao_negativo(row["Custo unitário (R$)"])
        if consumo is not None and unitario is not None:
            total += consumo * unitario
    return total


def capacidades_de(tecidos: pd.DataFrame, outros: pd.DataFrame):
    itens = []
    if not tecidos.empty:
        for _, row in tecidos.iterrows():
            largura, _ = formato.para_nao_negativo(row["Largura por peça (m)"])
            comprimento, _ = formato.para_nao_negativo(row["Comprimento por peça (m)"])
            estoque, _ = formato.para_nao_negativo(row["Estoque disponível (m²)"])
            pecas = calculos.pecas_possiveis(estoque, calculos.area_peca(largura, comprimento))
            itens.append((formato.para_texto(row["Material"]), pecas))
    if not outros.empty:
        for _, row in outros.iterrows():
            consumo, _ = formato.para_nao_negativo(row["Consumo por peça"])
            estoque, _ = formato.para_nao_negativo(row["Estoque disponível"])
            pecas = calculos.pecas_possiveis(estoque, consumo)
            itens.append((formato.para_texto(row["Material"]), pecas))
    return itens


def preencher_consumo(df: pd.DataFrame, producao: int):
    if producao <= 0:
        return df, ["Informe pelo menos 1 caneleira produzida por dia antes de calcular o consumo."], False
    novo = df.copy()
    achou = 0
    for i, row in novo.iterrows():
        quantidade, unidade = calculos.consumo_referencia(row["Material"])
        if quantidade is None:
            continue
        novo.at[i, "Consumo no dia"] = round(quantidade * producao, 6)
        if not formato.para_texto(row["Unidade"]):
            novo.at[i, "Unidade"] = unidade
        achou += 1
    if achou == 0:
        return (
            df,
            [
                "Nenhum material desta tabela tem consumo de referência. "
                "Os nomes conhecidos são Courvin, Espuma D33 (20 mm), EVA 5 mm, Tecido acoplado, "
                "Viés, Velcro macho, Velcro fêmea e Cola de contato."
            ],
            False,
        )
    return (
        novo,
        [
            f"Atualizei o consumo de {achou} material(is): referência de uma perna × {formato.inteiro(producao)} caneleiras. "
            "Os preços unitários continuam os mesmos. O estoque não foi alterado."
        ],
        True,
    )


def _token_num(valor) -> str:
    numero, _ = formato.para_nao_negativo(valor)
    if numero is None:
        return ""
    return f"{numero:.6f}"


def _token_saldo(producao: int, tecidos: pd.DataFrame, outros: pd.DataFrame) -> str:
    partes = [str(int(producao))]
    for _, row in tecidos.reset_index(drop=True).iterrows():
        partes.append(
            "T{0}|{1}|{2}|{3}".format(
                formato.para_texto(row["Material"]),
                _token_num(row["Largura por peça (m)"]),
                _token_num(row["Comprimento por peça (m)"]),
                _token_num(row["Estoque disponível (m²)"]),
            )
        )
    for _, row in outros.reset_index(drop=True).iterrows():
        partes.append(
            "O{0}|{1}|{2}".format(
                formato.para_texto(row["Material"]),
                _token_num(row["Consumo por peça"]),
                _token_num(row["Estoque disponível"]),
            )
        )
    return "§".join(partes)


def dar_baixa(producao: int):
    if producao <= 0:
        return ["Informe pelo menos 1 caneleira produzida por dia, no Painel, para descontar do estoque."]
    tecidos = banco.carregar_tecidos()
    outros = banco.carregar_outros()
    if banco.get_param("ultima_baixa", "") == _token_saldo(producao, tecidos, outros):
        return [
            "Esta produção já foi descontada deste saldo. "
            "Mude a quantidade produzida ou o estoque se quiser lançar outra baixa."
        ]

    novos_tecidos = tecidos.copy()
    novos_outros = outros.copy()
    alterou = False
    pulou = []
    faltou = []

    for i, row in tecidos.iterrows():
        nome = formato.para_texto(row["Material"]) or "Tecido sem nome"
        largura, _ = formato.para_nao_negativo(row["Largura por peça (m)"])
        comprimento, _ = formato.para_nao_negativo(row["Comprimento por peça (m)"])
        estoque, _ = formato.para_nao_negativo(row["Estoque disponível (m²)"])
        saldo, falta = calculos.novo_saldo(estoque, calculos.area_peca(largura, comprimento), producao)
        if saldo is None:
            if nome and (largura is None or comprimento is None or estoque is None):
                pulou.append(nome)
            continue
        novos_tecidos.at[i, "Estoque disponível (m²)"] = saldo
        alterou = True
        if falta:
            faltou.append(f"{nome} acabou e ainda faltariam {formato.medida(falta)} m²")

    for i, row in outros.iterrows():
        nome = formato.para_texto(row["Material"]) or "Material sem nome"
        consumo, _ = formato.para_nao_negativo(row["Consumo por peça"])
        estoque, _ = formato.para_nao_negativo(row["Estoque disponível"])
        saldo, falta = calculos.novo_saldo(estoque, consumo, producao)
        if saldo is None:
            if consumo is None or estoque is None:
                pulou.append(nome)
            continue
        novos_outros.at[i, "Estoque disponível"] = saldo
        alterou = True
        if falta:
            faltou.append(f"{nome} acabou e ainda faltariam {formato.medida(falta)}")

    if not alterou:
        return [
            "Nenhuma linha tinha estoque e consumo (ou área) ao mesmo tempo, então nada foi descontado. "
            "Preencha esses campos e tente de novo."
        ]

    banco.salvar_tecidos(novos_tecidos)
    banco.salvar_outros(novos_outros)
    banco.set_param("ultima_baixa", _token_saldo(producao, novos_tecidos, novos_outros))
    mensagens = [f"Baixa registrada: {formato.inteiro(producao)} caneleiras saíram do estoque."]
    if pulou:
        mensagens.append("Estas linhas ficaram como estavam, porque faltava dado: " + ", ".join(pulou) + ".")
    if faltou:
        mensagens.append("Estoque insuficiente. O saldo foi para zero em: " + "; ".join(faltou) + ".")
    mensagens.append("Se a baixa estiver errada, corrija o número direto na tabela de estoque.")
    return mensagens


def resumo_lateral() -> None:
    dias = int(st.session_state.dias_mes)
    producao = int(st.session_state.producao_dia)
    custos = calculos.custo_producao(
        somar_coluna(banco.carregar_custos_fixos(), "Valor mensal (R$)"),
        dias,
        custo_materiais_de(banco.carregar_materiais_dia()),
        producao,
    )
    preco_direto = calculos.preco_venda(
        custos["total_peca"], float(st.session_state.margem), 0.0, 0.0, "venda direta"
    )
    menor, nomes = calculos.gargalo(
        capacidades_de(banco.carregar_tecidos(), banco.carregar_outros())
    )
    st.sidebar.markdown("#### Situação agora")
    linha_lateral("Custo por caneleira", formato.moeda(custos["total_peca"]))
    linha_lateral("Preço na venda direta", formato.moeda(preco_direto[0]))
    linha_lateral("Caneleiras no estoque", formato.inteiro(menor) if menor is not None else "—")
    if menor is not None and nomes:
        st.sidebar.caption(f"Gargalo: {calculos.juntar_nomes(nomes)}.")
    else:
        st.sidebar.caption("O gargalo aparece quando houver estoque e consumo lançados.")


def pagina_custos() -> None:
    st.title("Custos fixos")
    mostrar_avisos()
    nota(
        "Lance aqui o que a fábrica paga por mês, em reais. "
        "O total deste mês entra no Painel e é dividido pelos dias do rateio. "
        "Tecido, espuma, viés, velcro e cola do dia não entram nesta lista: eles vão no Painel, no consumo do dia."
    )
    dias = campo_dias()
    st.caption("Nos campos numéricos, digite o decimal com ponto. Exemplo: 1500.50 aparece depois como R$ 1.500,50.")

    config = {}
    config.update(coluna_texto("Descrição", "Nome do gasto mensal."))
    config.update(coluna_numero("Valor mensal (R$)", "Valor do mês, em reais. Deixe em branco se não houver."))
    df = editor_tabela(
        banco.carregar_custos_fixos(),
        ["Descrição"],
        ["Valor mensal (R$)"],
        config,
        max_linhas=40,
        chave="custos",
        salvar=banco.salvar_custos_fixos,
    )
    pares = []
    for _, row in df.iterrows():
        numero, _ = formato.para_nao_negativo(row["Valor mensal (R$)"])
        pares.append((formato.para_texto(row["Descrição"]), numero))
    total = calculos.somar(numero for _, numero in pares)
    por_dia = None if dias <= 0 else total / dias
    linhas = []
    export_linhas = []
    for nome, numero in pares:
        parte = calculos.participacao(numero, total) if numero is not None else None
        linhas.append(
            [
                nome or "—",
                formato.moeda(numero) if numero is not None else "—",
                formato.percentual(parte) if parte is not None else "—",
            ]
        )
        export_linhas.append(
            {
                "Descrição": nome,
                "Valor mensal (R$)": numero,
                "Participação (%)": parte,
            }
        )
    tabela_html(
        ["Descrição", "Valor mensal (R$)", "Participação"],
        linhas,
        ["left", "right", "right"],
        ["Total do mês", formato.moeda(total), "100,00%" if total > 0 else "—"],
    )
    exportacao = pd.DataFrame(export_linhas)
    if exportacao.empty:
        exportacao = pd.DataFrame(columns=["Descrição", "Valor mensal (R$)", "Participação (%)"])
    total_linha = pd.DataFrame(
        [{"Descrição": "Total do mês", "Valor mensal (R$)": total, "Participação (%)": 100.0 if total > 0 else None}]
    )
    botoes_exportar(pd.concat([exportacao, total_linha], ignore_index=True), "custos_fixos", "Custos fixos")
    grade(
        [
            ("Total de gastos fixos por mês", formato.moeda(total), "Soma dos valores preenchidos. Em branco entra como zero."),
            ("Gasto fixo por dia", formato.moeda(por_dia), f"Total do mês dividido por {formato.inteiro(dias)} dias."),
            (
                "Quanto cada caneleira carrega de fixo",
                formato.moeda(calculos.custo_producao(total, dias, 0, int(st.session_state.producao_dia))["fixo_peca"]),
                "Só entra quando a produção do dia, no Painel, for pelo menos 1.",
            ),
        ],
        3,
    )


def _montar_vendas(df: pd.DataFrame, comissao_pct: float, taxa_fixa: float):
    detalhes = []
    for _, row in df.iterrows():
        qtd, _ = formato.para_nao_negativo(row["Quantidade vendida"])
        preco, _ = formato.para_nao_negativo(row["Preço de venda (R$)"])
        nome = formato.para_texto(row["Nome do produto"])
        item = calculos.calcular_venda(qtd, preco, comissao_pct, taxa_fixa)
        item["nome"] = nome
        detalhes.append(item)
    return detalhes, calculos.totais_vendas(detalhes)


def pagina_mercado_livre() -> None:
    st.title("Mercado Livre")
    mostrar_avisos()
    nota(
        "A comissão padrão da tarifa Clássica é 10,50%. "
        "Na faixa de R$ 150 a R$ 700, a Clássica pode cair para 9,50%: nesse caso, troque o percentual abaixo. "
        "A comissão de cada linha é o faturamento vezes esse percentual. O Painel usa o mesmo percentual para sugerir o preço."
    )
    campo_numero(
        "Comissão do Mercado Livre (%)",
        "comissao_ml",
        minimo=0.0,
        maximo=100.0,
        passo=0.01,
        formato="%.2f",
        ajuda="Digite com ponto. Exemplo: 10.50 significa 10,50%.",
    )
    st.caption(f"Comissão usada nos cálculos: {formato.percentual(st.session_state.comissao_ml)}.")
    comissao = float(st.session_state.comissao_ml)

    config = {}
    config.update(coluna_texto("Nome do produto"))
    config.update(coluna_numero("Quantidade vendida", "Quantidade inteira.", inteiro=True))
    config.update(coluna_numero("Preço de venda (R$)", "Preço unitário praticado na venda."))
    df = editor_tabela(
        banco.carregar_produtos_ml(),
        ["Nome do produto"],
        ["Quantidade vendida", "Preço de venda (R$)"],
        config,
        max_linhas=20,
        chave="ml",
        salvar=banco.salvar_produtos_ml,
        colunas_int=["Quantidade vendida"],
    )
    detalhes, totais = _montar_vendas(df, comissao, 0.0)
    linhas = []
    for item in detalhes:
        linhas.append(
            [
                item["nome"] or "—",
                formato.inteiro(item["quantidade"]) if item["quantidade"] is not None else "—",
                formato.moeda(item["preco"]) if item["preco"] is not None else "—",
                formato.moeda(item["faturamento"]) if item["faturamento"] is not None else "—",
                formato.moeda(item["comissao_total"]) if item["comissao_total"] is not None else "—",
                formato.moeda(item["faturamento"] - item["comissao_total"]) if item["faturamento"] is not None else "—",
            ]
        )
    colunas = [
        "Nome do produto",
        "Quantidade vendida",
        "Preço de venda (R$)",
        "Faturamento (R$)",
        "Comissão (R$)",
        "Líquido depois da comissão (R$)",
    ]
    tabela_html(
        colunas,
        linhas,
        ["left", "right", "right", "right", "right", "right"],
        [
            "Total",
            formato.inteiro(totais["itens"]),
            "—",
            formato.moeda(totais["faturamento"]),
            formato.moeda(totais["comissao"]),
            formato.moeda(totais["liquido"]),
        ],
    )
    exportacao = pd.DataFrame(
        [
            {
                "Nome do produto": item["nome"],
                "Quantidade vendida": item["quantidade"],
                "Preço de venda (R$)": item["preco"],
                "Faturamento (R$)": item["faturamento"],
                "Comissão (R$)": item["comissao_total"],
                "Líquido depois da comissão (R$)": None
                if item["faturamento"] is None
                else item["faturamento"] - item["comissao_total"],
            }
            for item in detalhes
        ]
    )
    if exportacao.empty:
        exportacao = pd.DataFrame(columns=colunas)
    rodape = pd.DataFrame(
        [
            {
                "Nome do produto": "Total",
                "Quantidade vendida": totais["itens"],
                "Preço de venda (R$)": None,
                "Faturamento (R$)": totais["faturamento"],
                "Comissão (R$)": totais["comissao"],
                "Líquido depois da comissão (R$)": totais["liquido"],
            }
        ]
    )
    botoes_exportar(pd.concat([exportacao, rodape], ignore_index=True), "mercado_livre", "Mercado Livre")
    grade(
        [
            ("Total de itens vendidos", formato.inteiro(totais["itens"]), "Soma das quantidades com preço preenchido."),
            ("Total faturado", formato.moeda(totais["faturamento"]), "Quantidade × preço de cada linha."),
            ("Total em comissões", formato.moeda(totais["comissao"]), f"Faturamento × {formato.percentual(comissao)}."),
            (
                "Líquido depois da comissão",
                formato.moeda(totais["liquido"]),
                "O que sobra do faturamento depois da comissão do Mercado Livre. Ainda não desconta o custo de produção.",
            ),
            (
                "Ticket médio",
                formato.moeda(totais["ticket"]),
                "Faturamento total dividido pelos itens. Fica em branco se não houver itens.",
            ),
        ],
        3,
    )


def pagina_shopee() -> None:
    st.title("Shopee")
    mostrar_avisos()
    nota(
        "A comissão padrão é 14%, mais uma taxa fixa por item, conforme a faixa de preço. "
        "Ao trocar a faixa, a comissão e a taxa fixa são preenchidas sozinhas. "
        "Você ainda pode editar os dois números: o cálculo usa o que estiver escrito nos campos, em todas as linhas. "
        "Se vender em faixas diferentes, ajuste a faixa ou lance um grupo de cada vez."
    )
    opcoes_faixa = [item[0] for item in calculos.FAIXAS_SHOPEE]
    if "campo_faixa_shopee" not in st.session_state:
        st.session_state.campo_faixa_shopee = st.session_state.faixa_shopee
    st.selectbox(
        "Faixa de preço da taxa fixa",
        opcoes_faixa,
        key="campo_faixa_shopee",
        on_change=aplicar_faixa_shopee,
    )
    st.session_state.faixa_shopee = st.session_state.campo_faixa_shopee
    st.button(
        "Recolocar comissão e taxa fixa desta faixa",
        on_click=aplicar_faixa_shopee,
        key="repor_faixa",
    )
    esquerda, direita = st.columns(2)
    with esquerda:
        campo_numero(
            "Comissão da Shopee (%)",
            "comissao_shopee",
            minimo=0.0,
            maximo=100.0,
            passo=0.01,
            formato="%.2f",
            ajuda="Digite com ponto. Exemplo: 14.00 significa 14,00%. Até R$ 79,99 a faixa oficial é 20%.",
        )
    with direita:
        campo_numero(
            "Taxa fixa por item (R$)",
            "taxa_fixa_shopee",
            minimo=0.0,
            maximo=100000.0,
            passo=0.01,
            formato="%.2f",
            ajuda="Valor em reais cobrado em cada unidade vendida. Digite com ponto.",
        )
    comissao = float(st.session_state.comissao_shopee)
    taxa = float(st.session_state.taxa_fixa_shopee)
    st.caption(
        f"Usado nos cálculos: comissão {formato.percentual(comissao)} e taxa fixa {formato.moeda(taxa)} por item. "
        "A faixa inicial é de R$ 100,00 a R$ 199,99."
    )

    config = {}
    config.update(coluna_texto("Nome do produto"))
    config.update(coluna_numero("Quantidade vendida", "Quantidade inteira.", inteiro=True))
    config.update(coluna_numero("Preço de venda (R$)", "Preço unitário praticado na venda."))
    df = editor_tabela(
        banco.carregar_produtos_shopee(),
        ["Nome do produto"],
        ["Quantidade vendida", "Preço de venda (R$)"],
        config,
        max_linhas=20,
        chave="shopee",
        salvar=banco.salvar_produtos_shopee,
        colunas_int=["Quantidade vendida"],
    )
    detalhes, totais = _montar_vendas(df, comissao, taxa)
    fora_da_faixa = []
    linhas = []
    for item in detalhes:
        oficial = calculos.faixa_oficial(item["preco"])
        if oficial is not None and (
            abs(oficial[1] - comissao) > 0.001 or abs(oficial[2] - taxa) > 0.001
        ):
            fora_da_faixa.append(
                f"{item['nome'] or 'Produto sem nome'} está em «{oficial[0]}»"
            )
        linhas.append(
            [
                item["nome"] or "—",
                formato.inteiro(item["quantidade"]) if item["quantidade"] is not None else "—",
                formato.moeda(item["preco"]) if item["preco"] is not None else "—",
                formato.moeda(item["faturamento"]) if item["faturamento"] is not None else "—",
                formato.moeda(item["comissao_variavel"]) if item["comissao_variavel"] is not None else "—",
                formato.moeda(item["comissao_fixa"]) if item["comissao_fixa"] is not None else "—",
                formato.moeda(item["comissao_total"]) if item["comissao_total"] is not None else "—",
            ]
        )
    colunas = [
        "Nome do produto",
        "Quantidade vendida",
        "Preço de venda (R$)",
        "Faturamento (R$)",
        "Comissão variável (R$)",
        "Comissão fixa (R$)",
        "Comissão total (R$)",
    ]
    tabela_html(
        colunas,
        linhas,
        ["left", "right", "right", "right", "right", "right", "right"],
        [
            "Total",
            formato.inteiro(totais["itens"]),
            "—",
            formato.moeda(totais["faturamento"]),
            formato.moeda(totais["comissao_variavel"]),
            formato.moeda(totais["comissao_fixa"]),
            formato.moeda(totais["comissao"]),
        ],
    )
    if fora_da_faixa:
        nota(
            "A conta desta tela usa a comissão e a taxa fixa dos campos acima, em todas as linhas. "
            "Pelo preço de venda, estas linhas cairiam em outra faixa oficial: "
            + "; ".join(fora_da_faixa)
            + ". Se for o caso, troque a faixa ou separe as vendas."
        )
    exportacao = pd.DataFrame(
        [
            {
                "Nome do produto": item["nome"],
                "Quantidade vendida": item["quantidade"],
                "Preço de venda (R$)": item["preco"],
                "Faturamento (R$)": item["faturamento"],
                "Comissão variável (R$)": item["comissao_variavel"],
                "Comissão fixa (R$)": item["comissao_fixa"],
                "Comissão total (R$)": item["comissao_total"],
            }
            for item in detalhes
        ]
    )
    if exportacao.empty:
        exportacao = pd.DataFrame(columns=colunas)
    rodape = pd.DataFrame(
        [
            {
                "Nome do produto": "Total",
                "Quantidade vendida": totais["itens"],
                "Preço de venda (R$)": None,
                "Faturamento (R$)": totais["faturamento"],
                "Comissão variável (R$)": totais["comissao_variavel"],
                "Comissão fixa (R$)": totais["comissao_fixa"],
                "Comissão total (R$)": totais["comissao"],
            }
        ]
    )
    botoes_exportar(pd.concat([exportacao, rodape], ignore_index=True), "shopee", "Shopee")
    grade(
        [
            ("Total de itens vendidos", formato.inteiro(totais["itens"]), "Soma das quantidades com preço preenchido."),
            ("Total faturado", formato.moeda(totais["faturamento"]), "Quantidade × preço de cada linha."),
            (
                "Total em comissões",
                formato.moeda(totais["comissao"]),
                "Comissão variável (faturamento × %) mais a taxa fixa × quantidade.",
            ),
            (
                "Líquido depois da comissão",
                formato.moeda(totais["liquido"]),
                "Faturamento menos a comissão total. Ainda não desconta o custo de produção.",
            ),
            (
                "Ticket médio",
                formato.moeda(totais["ticket"]),
                "Faturamento total dividido pelos itens. Fica em branco se não houver itens.",
            ),
        ],
        3,
    )


def pagina_painel() -> None:
    st.title("Painel")
    mostrar_avisos()
    nota(
        "Esta é a tela principal. A produção do dia e os materiais consumidos hoje formam o custo de uma caneleira. "
        "Os gastos fixos vêm da tela Custos fixos. As comissões vêm de Mercado Livre e Shopee. "
        "O preço sugerido já deixa a margem em cima do preço de venda e, nos canais, reserva a comissão."
    )
    esquerda, direita = st.columns(2)
    with esquerda:
        campo_numero(
            "Caneleiras produzidas por dia",
            "producao_dia",
            minimo=0,
            maximo=100000,
            passo=1,
            ajuda="Número inteiro de pernas prontas no dia. Use 0 somente se ainda não houver produção.",
            inteiro=True,
        )
    with direita:
        campo_dias()
    producao = int(st.session_state.producao_dia)
    dias = int(st.session_state.dias_mes)
    st.caption("No consumo do dia, digite o total usado hoje, não o consumo de uma perna. A referência por perna está na tela Estoque.")

    config = {}
    config.update(coluna_texto("Material"))
    config.update(coluna_medida("Consumo no dia", "Quanto deste material foi usado no dia inteiro."))
    config.update(coluna_texto("Unidade", "Exemplos: m, g, un."))
    config.update(coluna_numero("Custo unitário (R$)", "Preço de 1 unidade deste material."))
    df = editor_tabela(
        banco.carregar_materiais_dia(),
        ["Material", "Unidade"],
        ["Consumo no dia", "Custo unitário (R$)"],
        config,
        max_linhas=10,
        chave="materiais",
        salvar=banco.salvar_materiais_dia,
    )
    if st.button(
        "Calcular consumo do dia pela referência de uma perna",
        key="ref_consumo",
    ):
        novo, msgs, mudou = preencher_consumo(df, producao)
        if mudou:
            banco.salvar_materiais_dia(novo)
            st.session_state["nonce_materiais"] = int(st.session_state.get("nonce_materiais", 0)) + 1
            registrar_avisos(msgs, rerun=True)
        else:
            registrar_avisos(msgs, rerun=False)

    linhas = []
    custos_linha = []
    export_linhas = []
    for _, row in df.iterrows():
        consumo, _ = formato.para_nao_negativo(row["Consumo no dia"])
        unitario, _ = formato.para_nao_negativo(row["Custo unitário (R$)"])
        if consumo is None or unitario is None:
            custo = None
        else:
            custo = consumo * unitario
        custos_linha.append(custo)
        nome = formato.para_texto(row["Material"])
        unidade = formato.para_texto(row["Unidade"])
        linhas.append(
            [
                nome or "—",
                formato.medida(consumo) if consumo is not None else "—",
                unidade or "—",
                formato.moeda(unitario) if unitario is not None else "—",
                formato.moeda(custo) if custo is not None else "—",
            ]
        )
        export_linhas.append(
            {
                "Material": nome,
                "Consumo no dia": consumo,
                "Unidade": unidade,
                "Custo unitário (R$)": unitario,
                "Custo no dia (R$)": custo,
            }
        )
    materiais_dia = calculos.somar(custos_linha)
    fixo_mes = calculos.somar(
        formato.para_numero(v) for v in banco.carregar_custos_fixos()["Valor mensal (R$)"].tolist()
    ) if not banco.carregar_custos_fixos().empty else 0.0
    custos = calculos.custo_producao(fixo_mes, dias, materiais_dia, producao)
    colunas = ["Material", "Consumo no dia", "Unidade", "Custo unitário (R$)", "Custo no dia (R$)"]
    tabela_html(
        colunas,
        linhas,
        ["left", "right", "left", "right", "right"],
        ["Total de materiais", "—", "—", "—", formato.moeda(materiais_dia)],
    )
    exportacao = pd.DataFrame(export_linhas)
    if exportacao.empty:
        exportacao = pd.DataFrame(columns=colunas)
    rodape = pd.DataFrame(
        [
            {
                "Material": "Total de materiais",
                "Consumo no dia": None,
                "Unidade": "",
                "Custo unitário (R$)": None,
                "Custo no dia (R$)": materiais_dia,
            }
        ]
    )
    botoes_exportar(pd.concat([exportacao, rodape], ignore_index=True), "materiais_do_dia", "Materiais do dia")

    def valor_peca(numero):
        if numero is None:
            return "—"
        return formato.moeda(numero)

    grade(
        [
            ("Gastos fixos por mês", formato.moeda(custos["fixo_mes"]), "Soma da tela Custos fixos."),
            ("Gasto fixo por dia", formato.moeda(custos["fixo_dia"]), f"Fixo do mês dividido por {formato.inteiro(dias)} dias."),
            ("Custo de materiais por dia", formato.moeda(custos["materiais_dia"]), "Soma de consumo × custo unitário. Linha incompleta não entra."),
            ("Custo total por dia", formato.moeda(custos["total_dia"]), "Gasto fixo do dia + materiais do dia."),
            ("Custo total por mês", formato.moeda(custos["total_mes"]), "Custo total do dia × dias do rateio."),
            ("Custo de materiais por caneleira", valor_peca(custos["material_peca"]), "Materiais do dia divididos pela produção do dia."),
            ("Custo fixo rateado por caneleira", valor_peca(custos["fixo_peca"]), "Gasto fixo do dia dividido pela produção do dia."),
            ("Custo total de produção por caneleira", valor_peca(custos["total_peca"]), "Custo fixo da peça + material da peça."),
        ],
        4,
    )
    if producao <= 0:
        nota("Para ver o custo por caneleira e o preço sugerido, informe a produção do dia com pelo menos 1.")
    elif custos["total_peca"] == 0:
        nota(
            "O custo por caneleira está zerado, então o preço sugerido fica R$ 0,00. "
            "Lance os gastos fixos ou o custo dos materiais do dia."
        )

    st.subheader("Preço de venda sugerido")
    campo_numero(
        "Margem de lucro desejada sobre o preço de venda (%)",
        "margem",
        minimo=0.0,
        maximo=100.0,
        passo=0.01,
        formato="%.2f",
        ajuda="30 significa que 30% do preço de venda é lucro. Digite com ponto: 30.00.",
    )
    margem = float(st.session_state.margem)
    com_ml = float(st.session_state.comissao_ml)
    com_sp = float(st.session_state.comissao_shopee)
    taxa_sp = float(st.session_state.taxa_fixa_shopee)
    st.caption(
        f"Margem usada: {formato.percentual(margem)}. "
        f"Mercado Livre: {formato.percentual(com_ml)}. "
        f"Shopee: {formato.percentual(com_sp)} + {formato.moeda(taxa_sp)} por item. "
        "Para mudar comissão ou taxa, use as telas Mercado Livre e Shopee."
    )
    custo = custos["total_peca"]
    ml = calculos.preco_venda(custo, margem, com_ml, 0.0, "Mercado Livre")
    shopee = calculos.preco_venda(custo, margem, com_sp, taxa_sp, "Shopee")
    direta = calculos.preco_venda(custo, margem, 0.0, 0.0, "venda direta")
    cols = st.columns(3)
    with cols[0]:
        card_preco(
            "Mercado Livre",
            ml[0],
            ml[1],
            ml[2],
            ml[3],
            f"Preço = custo da caneleira ÷ (1 − margem − comissão). Comissão aproximada = preço × {formato.percentual(com_ml)}.",
        )
    with cols[1]:
        card_preco(
            "Shopee",
            shopee[0],
            shopee[1],
            shopee[2],
            shopee[3],
            f"Preço = (custo + taxa fixa) ÷ (1 − margem − comissão). Comissão aproximada = preço × {formato.percentual(com_sp)} + {formato.moeda(taxa_sp)}.",
        )
    with cols[2]:
        card_preco(
            "Venda direta",
            direta[0],
            direta[1],
            direta[2],
            direta[3],
            "Sem comissão. Preço = custo da caneleira ÷ (1 − margem). A comissão por venda fica R$ 0,00.",
        )

    st.subheader("Previsão do mês, se vender tudo o que produzir")
    pecas_mes = producao * dias
    nota(
        f"Ritmo de {formato.inteiro(producao)} caneleiras por dia, em {formato.inteiro(dias)} dias: "
        f"{formato.inteiro(pecas_mes)} caneleiras no mês. "
        "O lucro é a margem sobre o preço sugerido. A comissão é a de cada canal. "
        "Isto é uma previsão, não um lançamento do que já foi vendido."
    )
    previsoes = [
        ("Mercado Livre", ml[0], com_ml, 0.0),
        ("Shopee", shopee[0], com_sp, taxa_sp),
        ("Venda direta", direta[0], 0.0, 0.0),
    ]
    linhas_prev = []
    export_prev = []
    for nome_canal, preco_canal, comissao_canal, taxa_canal in previsoes:
        prev = calculos.previsao_mes(pecas_mes, preco_canal, margem, comissao_canal, taxa_canal, custo)
        linhas_prev.append(
            [
                nome_canal,
                formato.moeda(preco_canal),
                formato.moeda(prev["faturamento"]),
                formato.moeda(prev["comissao"]),
                formato.moeda(prev["lucro"]),
                formato.moeda(prev["custo"]),
                formato.moeda(prev["liquido"]),
            ]
        )
        export_prev.append(
            {
                "Canal": nome_canal,
                "Caneleiras no mês": pecas_mes,
                "Preço sugerido (R$)": preco_canal,
                "Faturamento (R$)": prev["faturamento"],
                "Comissão (R$)": prev["comissao"],
                "Lucro (R$)": prev["lucro"],
                "Custo (R$)": prev["custo"],
                "Líquido depois da comissão (R$)": prev["liquido"],
            }
        )
    colunas_prev = [
        "Canal",
        "Preço sugerido",
        "Faturamento",
        "Comissão",
        "Lucro",
        "Custo de produção",
        "Líquido depois da comissão",
    ]
    tabela_html(
        colunas_prev,
        linhas_prev,
        ["left", "right", "right", "right", "right", "right", "right"],
    )
    botoes_exportar(pd.DataFrame(export_prev), "previsao_do_mes", "Previsão do mês")


def _resumo_estoque(itens):
    menor, nomes = calculos.gargalo(itens)
    if menor is None:
        return "—", "—", "Preencha o estoque e o consumo, ou a área, de pelo menos um material para achar o gargalo."
    return (
        formato.inteiro(menor),
        calculos.juntar_nomes(nomes),
        "Este é o menor número inteiro de caneleiras entre os materiais com estoque e consumo informados.",
    )


def pagina_estoque() -> None:
    st.title("Estoque")
    mostrar_avisos()
    nota(
        "O estoque de tecido, espuma, EVA e courvin entra em metros quadrados. "
        "Se você tiver metro linear, multiplique pela largura do rolo: é a largura × o comprimento desta tabela. "
        "As caneleiras possíveis são um número inteiro, porque pedaço de peça não conta. "
        "Linha sem área, sem consumo ou sem estoque fica de fora do gargalo e aparece como —."
    )
    st.caption(
        "Referência por perna, já colocada na tabela e editável: courvin 0,189 m; espuma D33 (20 mm) 0,132 m; "
        "EVA 5 mm 0,183 m; tecido acoplado 0,189 m; viés 2,052 m; velcro macho 0,36 m; velcro fêmea 0,36 m; "
        "cola de contato 112,5 g. A perna mede 50 cm × 45 cm, o que dá 0,225 m². "
        "Nos tecidos, o comprimento veio em metro linear. Informe a largura do rolo em metros. "
        "Se quiser a área da peça, use 0,50 m (50 cm) na largura e 0,45 m (45 cm) no comprimento."
    )

    coluna_tecido, coluna_outros = st.columns(2)
    with coluna_tecido:
        st.subheader("Tecidos e lâminas (m²)")
        config = {}
        config.update(coluna_texto("Material"))
        config.update(
            coluna_medida(
                "Largura por peça (m)",
                "Largura do rolo em metros. A perna tem 50 cm, então a área da peça usa 0,50 m.",
            )
        )
        config.update(
            coluna_medida(
                "Comprimento por peça (m)",
                "Consumo linear em metros. A perna tem 45 cm, então a área da peça usa 0,45 m.",
            )
        )
        config.update(coluna_medida("Estoque disponível (m²)", "Estoque atual em metros quadrados."))
        df = editor_tabela(
            banco.carregar_tecidos(),
            ["Material"],
            ["Largura por peça (m)", "Comprimento por peça (m)", "Estoque disponível (m²)"],
            config,
            max_linhas=30,
            chave="tecidos",
            salvar=banco.salvar_tecidos,
        )
        linhas = []
        export_linhas = []
        capacidades = []
        for _, row in df.iterrows():
            largura, _ = formato.para_nao_negativo(row["Largura por peça (m)"])
            comprimento, _ = formato.para_nao_negativo(row["Comprimento por peça (m)"])
            estoque, _ = formato.para_nao_negativo(row["Estoque disponível (m²)"])
            area = calculos.area_peca(largura, comprimento)
            pecas = calculos.pecas_possiveis(estoque, area)
            nome = formato.para_texto(row["Material"])
            capacidades.append((nome, pecas))
            linhas.append(
                [
                    nome or "—",
                    formato.medida(largura) if largura is not None else "—",
                    formato.medida(comprimento) if comprimento is not None else "—",
                    formato.medida(area) if area is not None else "—",
                    formato.medida(estoque) if estoque is not None else "—",
                    formato.inteiro(pecas) if pecas is not None else "—",
                ]
            )
            export_linhas.append(
                {
                    "Material": nome,
                    "Largura por peça (m)": largura,
                    "Comprimento por peça (m)": comprimento,
                    "Área por peça (m²)": area,
                    "Estoque disponível (m²)": estoque,
                    "Caneleiras possíveis": pecas,
                }
            )
        colunas = [
            "Material",
            "Largura por peça (m)",
            "Comprimento por peça (m)",
            "Área por peça (m²)",
            "Estoque disponível (m²)",
            "Caneleiras possíveis",
        ]
        exportacao = pd.DataFrame(export_linhas)
        if exportacao.empty:
            exportacao = pd.DataFrame(columns=colunas)

    with coluna_outros:
        st.subheader("Outros materiais")
        config = {}
        config.update(coluna_texto("Material", "A unidade está no nome: m, g ou unidade."))
        config.update(coluna_medida("Consumo por peça", "Quanto uma caneleira usa."))
        config.update(coluna_medida("Estoque disponível", "Na mesma unidade do consumo."))
        df_outros = editor_tabela(
            banco.carregar_outros(),
            ["Material"],
            ["Consumo por peça", "Estoque disponível"],
            config,
            max_linhas=30,
            chave="outros",
            salvar=banco.salvar_outros,
        )
        linhas_o = []
        export_o = []
        for _, row in df_outros.iterrows():
            consumo, _ = formato.para_nao_negativo(row["Consumo por peça"])
            estoque, _ = formato.para_nao_negativo(row["Estoque disponível"])
            pecas = calculos.pecas_possiveis(estoque, consumo)
            nome = formato.para_texto(row["Material"])
            capacidades.append((nome, pecas))
            linhas_o.append(
                [
                    nome or "—",
                    formato.medida(consumo) if consumo is not None else "—",
                    formato.medida(estoque) if estoque is not None else "—",
                    formato.inteiro(pecas) if pecas is not None else "—",
                ]
            )
            export_o.append(
                {
                    "Material": nome,
                    "Consumo por peça": consumo,
                    "Estoque disponível": estoque,
                    "Caneleiras possíveis": pecas,
                }
            )
        colunas_o = ["Material", "Consumo por peça", "Estoque disponível", "Caneleiras possíveis"]
        exportacao_o = pd.DataFrame(export_o)
        if exportacao_o.empty:
            exportacao_o = pd.DataFrame(columns=colunas_o)

    menor, nomes_gargalo = calculos.gargalo(capacidades)
    conjunto = set(nomes_gargalo)

    def marcar(celulas_lista, pares):
        saida = []
        classes = []
        for celulas, (nome, pecas) in zip(celulas_lista, pares):
            rotulo = nome or "Sem nome"
            if pecas is None:
                saida.append(celulas + ["Falta dado"])
                classes.append("")
            elif menor is not None and pecas == menor and rotulo in conjunto:
                saida.append(celulas + ["Gargalo"])
                classes.append("gargalo")
            else:
                saida.append(celulas + ["Folga"])
                classes.append("")
        return saida, classes

    cap_tecidos = capacidades[: len(linhas)]
    cap_outros = capacidades[len(linhas) :]
    linhas_m, classes_t = marcar(linhas, cap_tecidos)
    linhas_om, classes_o = marcar(linhas_o, cap_outros)
    st.subheader("Resultado do estoque")
    st.markdown("**Tecidos e lâminas.** A linha em cinza é o gargalo, quando ele estiver neste grupo.")
    tabela_html(
        colunas + ["Situação"],
        linhas_m,
        ["left", "right", "right", "right", "right", "right", "left"],
        classes=classes_t,
    )
    if not exportacao.empty:
        exportacao = exportacao.copy()
        exportacao["Situação"] = [linha[-1] for linha in linhas_m]
    botoes_exportar(exportacao, "estoque_tecidos", "Tecidos")
    st.markdown("**Outros materiais.** A linha em cinza é o gargalo, quando ele estiver neste grupo.")
    tabela_html(
        colunas_o + ["Situação"],
        linhas_om,
        ["left", "right", "right", "right", "left"],
        classes=classes_o,
    )
    if not exportacao_o.empty:
        exportacao_o = exportacao_o.copy()
        exportacao_o["Situação"] = [linha[-1] for linha in linhas_om]
    botoes_exportar(exportacao_o, "estoque_outros", "Outros materiais")

    total, nomes, detalhe = _resumo_estoque(capacidades)
    producao = int(st.session_state.producao_dia)
    dias_cob, sobra = calculos.cobertura(menor, producao)
    if dias_cob is None:
        texto_dias = "—"
        detalhe_dias = "Informe a produção do dia, no Painel, para saber quantos dias este estoque ainda cobre."
    else:
        texto_dias = f"{formato.inteiro(dias_cob)} dias"
        detalhe_dias = (
            f"No ritmo de {formato.inteiro(producao)} caneleiras por dia. "
            f"Sobram {formato.inteiro(sobra)} caneleiras, que não fecham outro dia inteiro."
        )
    grade(
        [
            ("Caneleiras ainda produzíveis", total, detalhe),
            ("Material gargalo", nomes, "Material com o menor número de peças possíveis. A linha fica em cinza na tabela."),
            ("Dias de produção com este estoque", texto_dias, detalhe_dias),
        ],
        3,
    )

    st.subheader("Converter metro linear em metro quadrado")
    nota(
        "O tecido entra nesta tela em metros quadrados. "
        "Se o rolo está em metro linear, multiplique pela largura do rolo e lance o resultado na coluna de estoque."
    )
    conv_a, conv_b, conv_c = st.columns(3)
    with conv_a:
        metros_lineares = st.number_input(
            "Metros lineares do rolo",
            min_value=0.0,
            step=0.01,
            format="%.3f",
            key="conv_metros",
            help="Quanto tecido ainda há no rolo, em metro linear.",
        )
    with conv_b:
        largura_rolo = st.number_input(
            "Largura do rolo (m)",
            min_value=0.0,
            step=0.001,
            format="%.3f",
            key="conv_largura",
            help="Largura do rolo em metros. Exemplo: 1.40",
        )
    with conv_c:
        area_rolo = None
        if metros_lineares > 0 and largura_rolo > 0:
            area_rolo = metros_lineares * largura_rolo
        card(
            "Estoque em m²",
            formato.medida(area_rolo) if area_rolo is not None else "—",
            "Copie este número para a coluna Estoque disponível (m²).",
        )

    st.subheader("Dar baixa da produção")
    nota(
        f"Desconta {formato.inteiro(producao)} caneleiras do saldo, usando a área ou o consumo por peça de cada linha. "
        "Não clique duas vezes para a mesma produção: a segunda tentativa é recusada até o estoque ou a produção mudar. "
        "Se errar, corrija o saldo direto na tabela."
    )
    if st.button("Descontar esta produção do estoque", key="baixa_estoque"):
        st.session_state["nonce_tecidos"] = int(st.session_state.get("nonce_tecidos", 0)) + 1
        st.session_state["nonce_outros"] = int(st.session_state.get("nonce_outros", 0)) + 1
        registrar_avisos(dar_baixa(producao), rerun=True)


def main() -> None:
    if not banco.liberar_acesso():
        topo()
        st.title("Caneleiras")
        nota(
            "Os números da fábrica ficam só com quem está conectado na própria conta. "
            "Nesta visita a conta não foi confirmada, então nada foi aberto e nada foi gravado."
        )
        return
    banco.inicializar()
    iniciar_sessao()
    st.sidebar.markdown("### Caneleiras")
    st.sidebar.caption("Estoque, custos e preço de venda")
    pagina = st.sidebar.radio("Telas", PAGINAS, label_visibility="collapsed")

    try:
        topo()
        if pagina == "Custos fixos":
            pagina_custos()
        elif pagina == "Mercado Livre":
            pagina_mercado_livre()
        elif pagina == "Shopee":
            pagina_shopee()
        elif pagina == "Painel":
            pagina_painel()
        else:
            pagina_estoque()
        persistir_sessao()
        st.sidebar.markdown("---")
        resumo_lateral()
        if banco.usar_arquivo_local():
            st.sidebar.caption("Tudo fica neste computador, no arquivo dados.sqlite, na mesma pasta do aplicativo.")
        elif acesso.publicado():
            st.sidebar.caption("Estes números são desta conta. Outra pessoa não vê e não altera este painel.")
        else:
            st.sidebar.caption("Nesta visita os números ficam só com você. Outra pessoa não vê este painel.")
    except Exception:
        traceback.print_exc()
        aviso(
            "Não consegui concluir esta tela. Confira os números e tente de novo. "
            "O aplicativo continua aberto e os lançamentos já gravados foram mantidos."
        )


main()
