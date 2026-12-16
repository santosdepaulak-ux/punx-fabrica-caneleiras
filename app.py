"""Painel local de produção e preços das caneleiras.

Cinco telas: Custos fixos, Mercado Livre, Shopee, Painel e Estoque.
Os dados ficam em dados.sqlite, na mesma pasta deste arquivo.
"""

from __future__ import annotations

import inspect
import traceback
from io import BytesIO

import pandas as pd
import streamlit as st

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
    .kpi {
        background: #FFFFFF;
        border: 1px solid #D9D9D9;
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


def tabela_html(colunas, linhas, alinhamentos=None, rodape=None) -> None:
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
    for linha in linhas:
        celulas = []
        for i, valor in enumerate(linha):
            celulas.append(f"<td style='text-align:{alinhamentos[i]}'>{esc(valor)}</td>")
        corpo.append("<tr>" + "".join(celulas) + "</tr>")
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
    faixa = st.session_state.get("faixa_shopee", calculos.FAIXA_SHOPEE_PADRAO)
    for rotulo, percentual, taxa in calculos.FAIXAS_SHOPEE:
        if rotulo == faixa:
            st.session_state.comissao_shopee = float(percentual)
            st.session_state.taxa_fixa_shopee = float(taxa)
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


def limpar_tabela(df: pd.DataFrame, colunas_texto, colunas_num, max_linhas: int):
    avisos = []
    corrigiu = False
    trabalho = df.copy().reset_index(drop=True)
    for coluna in colunas_texto + colunas_num:
        if coluna not in trabalho.columns:
            trabalho[coluna] = "" if coluna in colunas_texto else None
    if len(trabalho) > max_linhas:
        trabalho = trabalho.iloc[:max_linhas].reset_index(drop=True)
        corrigiu = True
        avisos.append(f"Esta tabela aceita no máximo {max_linhas} linhas. As linhas extras não foram salvas.")

    textos = []
    for valor in trabalho[colunas_texto].itertuples(index=False, name=None) if colunas_texto else []:
        pass
    saida_texto = {coluna: [] for coluna in colunas_texto}
    saida_num = {coluna: [] for coluna in colunas_num}
    for _, row in trabalho.iterrows():
        for coluna in colunas_texto:
            bruto = row[coluna]
            texto = formato.para_texto(bruto)
            if not formato.vazio(bruto) and texto != " ".join(str(bruto).split())[:300]:
                if len(" ".join(str(bruto).split())) > 300:
                    avisos.append("Um texto longo foi reduzido para 300 caracteres.")
                    corrigiu = True
            saida_texto[coluna].append(texto)
        for coluna in colunas_num:
            numero, mensagem = formato.para_nao_negativo(row[coluna])
            if mensagem:
                avisos.append(mensagem)
                corrigiu = True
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
) -> pd.DataFrame:
    base = df.copy()
    for coluna in colunas_texto:
        if coluna not in base.columns:
            base[coluna] = ""
        base[coluna] = base[coluna].map(lambda v: "" if formato.vazio(v) else formato.para_texto(v))
    for coluna in colunas_num:
        if coluna not in base.columns:
            base[coluna] = None
        base[coluna] = pd.to_numeric(base[coluna], errors="coerce")
    base = base[colunas_texto + colunas_num].reset_index(drop=True)

    botoes = st.columns(2)
    with botoes[0]:
        adicionar = st.button("Adicionar linha", key=f"add_{chave}", **kw_largura(st.button))
    with botoes[1]:
        limpar = st.button("Apagar linhas em branco", key=f"blank_{chave}", **kw_largura(st.button))

    if adicionar:
        if len(base) >= max_linhas:
            registrar_avisos(
                [f"Esta tabela aceita no máximo {max_linhas} linhas."],
                rerun=False,
            )
        else:
            extra = {coluna: [""] for coluna in colunas_texto}
            extra.update({coluna: [None] for coluna in colunas_num})
            novo = pd.concat([base, pd.DataFrame(extra)], ignore_index=True)
            salvar(novo)
            st.session_state[f"nonce_{chave}"] = int(st.session_state.get(f"nonce_{chave}", 0)) + 1
            st.rerun()
    if limpar:
        mascara = []
        for _, row in base.iterrows():
            vazia = all(formato.vazio(row[c]) for c in colunas_texto + colunas_num)
            mascara.append(not vazia)
        salvar(base.loc[mascara].reset_index(drop=True))
        st.session_state[f"nonce_{chave}"] = int(st.session_state.get(f"nonce_{chave}", 0)) + 1
        st.rerun()

    nonce = int(st.session_state.get(f"nonce_{chave}", 0))
    editado = st.data_editor(
        base,
        num_rows="dynamic",
        hide_index=True,
        column_config=config,
        key=f"editor_{chave}_{nonce}",
        **kw_largura(st.data_editor),
    )
    limpo, avisos, corrigiu = limpar_tabela(editado, colunas_texto, colunas_num, max_linhas)
    if corrigiu:
        salvar(limpo)
        st.session_state[f"nonce_{chave}"] = nonce + 1
        registrar_avisos(avisos, rerun=True)
    if linhas_tabela(limpo, colunas_texto, colunas_num) != linhas_tabela(base, colunas_texto, colunas_num):
        salvar(limpo)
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


def campo_dias() -> int:
    st.number_input(
        "Dias no mês para o rateio",
        min_value=1,
        max_value=31,
        step=1,
        key="dias_mes",
        help="Padrão: 30. O mesmo número vale nas telas Custos fixos e Painel.",
    )
    return int(st.session_state.dias_mes)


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
    valores = []
    linhas = []
    for _, row in df.iterrows():
        numero, _ = formato.para_nao_negativo(row["Valor mensal (R$)"])
        valores.append(numero)
        linhas.append(
            [
                formato.para_texto(row["Descrição"]) or "—",
                formato.moeda(numero) if numero is not None else "—",
            ]
        )
    total = calculos.somar(valores)
    por_dia = None if dias <= 0 else total / dias
    tabela_html(
        ["Descrição", "Valor mensal (R$)"],
        linhas,
        ["left", "right"],
        ["Total do mês", formato.moeda(total)],
    )
    exportacao = df.copy()
    exportacao["Valor mensal (R$)"] = exportacao["Valor mensal (R$)"].map(
        lambda v: formato.para_numero(v)
    )
    total_linha = pd.DataFrame([{"Descrição": "Total do mês", "Valor mensal (R$)": total}])
    botoes_exportar(pd.concat([exportacao, total_linha], ignore_index=True), "custos_fixos", "Custos fixos")
    grade(
        [
            ("Total de gastos fixos por mês", formato.moeda(total), "Soma dos valores preenchidos. Em branco entra como zero."),
            ("Gasto fixo por dia", formato.moeda(por_dia), f"Total do mês dividido por {formato.inteiro(dias)} dias."),
        ],
        2,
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
    st.number_input(
        "Comissão do Mercado Livre (%)",
        min_value=0.0,
        max_value=100.0,
        step=0.01,
        format="%.2f",
        key="comissao_ml",
        help="Digite com ponto. Exemplo: 10.50 significa 10,50%.",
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
            ]
        )
    colunas = [
        "Nome do produto",
        "Quantidade vendida",
        "Preço de venda (R$)",
        "Faturamento (R$)",
        "Comissão (R$)",
    ]
    tabela_html(
        colunas,
        linhas,
        ["left", "right", "right", "right", "right"],
        [
            "Total",
            formato.inteiro(totais["itens"]),
            "—",
            formato.moeda(totais["faturamento"]),
            formato.moeda(totais["comissao"]),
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
                "Ticket médio",
                formato.moeda(totais["ticket"]),
                "Faturamento total dividido pelos itens. Fica em branco se não houver itens.",
            ),
        ],
        4,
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
    st.selectbox(
        "Faixa de preço da taxa fixa",
        [item[0] for item in calculos.FAIXAS_SHOPEE],
        key="faixa_shopee",
        on_change=aplicar_faixa_shopee,
    )
    st.button(
        "Recolocar comissão e taxa fixa desta faixa",
        on_click=aplicar_faixa_shopee,
        key="repor_faixa",
    )
    esquerda, direita = st.columns(2)
    with esquerda:
        st.number_input(
            "Comissão da Shopee (%)",
            min_value=0.0,
            max_value=100.0,
            step=0.01,
            format="%.2f",
            key="comissao_shopee",
            help="Digite com ponto. Exemplo: 14.00 significa 14,00%. Até R$ 79,99 a faixa oficial é 20%.",
        )
    with direita:
        st.number_input(
            "Taxa fixa por item (R$)",
            min_value=0.0,
            max_value=100000.0,
            step=0.01,
            format="%.2f",
            key="taxa_fixa_shopee",
            help="Valor em reais cobrado em cada unidade vendida. Digite com ponto.",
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
    )
    detalhes, totais = _montar_vendas(df, comissao, taxa)
    linhas = []
    for item in detalhes:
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
            "—",
            "—",
            formato.moeda(totais["comissao"]),
        ],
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
                "Comissão variável (R$)": None,
                "Comissão fixa (R$)": None,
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
                "Ticket médio",
                formato.moeda(totais["ticket"]),
                "Faturamento total dividido pelos itens. Fica em branco se não houver itens.",
            ),
        ],
        4,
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
        st.number_input(
            "Caneleiras produzidas por dia",
            min_value=0,
            max_value=100000,
            step=1,
            key="producao_dia",
            help="Número inteiro de pares ou peças prontas no dia. Use 0 somente se ainda não houver produção.",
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

    st.subheader("Preço de venda sugerido")
    st.number_input(
        "Margem de lucro desejada sobre o preço de venda (%)",
        min_value=0.0,
        max_value=100.0,
        step=0.01,
        format="%.2f",
        key="margem",
        help="30 significa que 30% do preço de venda é lucro. Digite com ponto: 30.00.",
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
        "cola de contato 112,5 g. Peça-base: 0,50 m × 0,45 m = 0,225 m². "
        "Nos tecidos, o comprimento veio com o metro linear. Informe a largura do rolo, ou troque para 0,50 e 0,45 se quiser a área útil da peça."
    )

    coluna_tecido, coluna_outros = st.columns(2)
    with coluna_tecido:
        st.subheader("Tecidos e lâminas (m²)")
        config = {}
        config.update(coluna_texto("Material"))
        config.update(
            coluna_medida(
                "Largura por peça (m)",
                "Largura do rolo em metros, ou 0,50 m se usar a área da peça-base.",
            )
        )
        config.update(
            coluna_medida(
                "Comprimento por peça (m)",
                "Consumo linear de referência, ou 0,45 m da peça-base.",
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
        tabela_html(colunas, linhas, ["left", "right", "right", "right", "right", "right"])
        exportacao = pd.DataFrame(export_linhas)
        if exportacao.empty:
            exportacao = pd.DataFrame(columns=colunas)
        botoes_exportar(exportacao, "estoque_tecidos", "Tecidos")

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
        tabela_html(colunas_o, linhas_o, ["left", "right", "right", "right"])
        exportacao_o = pd.DataFrame(export_o)
        if exportacao_o.empty:
            exportacao_o = pd.DataFrame(columns=colunas_o)
        botoes_exportar(exportacao_o, "estoque_outros", "Outros materiais")

    total, nomes, detalhe = _resumo_estoque(capacidades)
    grade(
        [
            ("Caneleiras ainda produzíveis", total, detalhe),
            ("Material gargalo", nomes, "Material com o menor número de peças possíveis."),
        ],
        2,
    )


def main() -> None:
    banco.inicializar()
    iniciar_sessao()
    st.sidebar.markdown("### Caneleiras")
    st.sidebar.caption("Produção e preços da fábrica")
    pagina = st.sidebar.radio("Telas", PAGINAS, label_visibility="collapsed")
    st.sidebar.markdown("---")
    st.sidebar.caption("Tamanho padrão da perna: 0,50 m × 0,45 m.")
    st.sidebar.caption("Os lançamentos ficam neste computador, no arquivo dados.sqlite.")
    st.sidebar.caption("Para apagar uma linha da tabela, selecione a linha e pressione Delete.")

    try:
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
    except Exception as exc:
        traceback.print_exc()
        aviso(
            "Esta tela encontrou um problema, mas o aplicativo continua aberto. "
            f"Detalhe: {exc}"
        )


main()
