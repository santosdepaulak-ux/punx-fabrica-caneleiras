"""Telas do painel. Campos vazios viram traço, não erro."""

from __future__ import annotations

from datetime import date

import pandas as pd
import streamlit as st

from modulos import auth, banco, calculos, pdfrel
from modulos.formato import inteiro, medida, moeda, percentual_de_decimal, texto
from modulos.tema import alerta, cabecalho, kpis, nota, tabela


def _admin(usuario) -> bool:
    return usuario.get("perfil") == "admin"


def _ciclo() -> int:
    return int(st.session_state.get("ciclo", 0))


def _editor(chave, registros, campos, leitura=False):
    colunas = {}
    for nome, _rotulo, tipo in campos:
        if tipo == "texto":
            colunas[nome] = pd.Series([item.get(nome) or "" for item in registros], dtype="object")
        else:
            colunas[nome] = pd.Series([item.get(nome) for item in registros], dtype="float64")
    df = pd.DataFrame(colunas) if registros or campos else pd.DataFrame()
    if not leitura:
        df["Apagar"] = False
    config = {}
    for nome, rotulo, tipo in campos:
        if tipo == "texto":
            config[nome] = st.column_config.TextColumn(rotulo)
        elif tipo == "int":
            config[nome] = st.column_config.NumberColumn(rotulo, min_value=0, step=1, format="%d")
        else:
            config[nome] = st.column_config.NumberColumn(rotulo, min_value=0, step=0.01, format="%.2f")
    if not leitura:
        config["Apagar"] = st.column_config.CheckboxColumn("Apagar")
    editado = st.data_editor(
        df,
        key=f"{chave}_{_ciclo()}",
        hide_index=True,
        disabled=leitura,
        num_rows="fixed",
        column_config=config,
        width="stretch",
    )
    if not leitura and _diferente(editado, df):
        st.session_state["editando"] = True
    return editado


def _diferente(editado, df) -> bool:
    if list(editado.columns) != list(df.columns) or len(editado) != len(df):
        return True
    for coluna in df.columns:
        for esquerda, direita in zip(editado[coluna].tolist(), df[coluna].tolist()):
            if pd.isna(esquerda) and pd.isna(direita):
                continue
            if esquerda != direita:
                return True
    return False


def _linhas_editor(df, campos):
    saida = []
    for _, row in df.iterrows():
        apagar = row["Apagar"] if "Apagar" in df.columns else False
        if apagar is True or apagar == 1:
            continue
        item = {}
        for nome, _rotulo, _tipo in campos:
            valor = row[nome]
            item[nome] = None if pd.isna(valor) or valor == "" else valor
        saida.append(item)
    return saida


def _botoes_tabela(chave, editado, campos, salvar, vazio, limite):
    atuais = _linhas_editor(editado, campos)
    col1, col2, col3 = st.columns(3)
    with col1:
        salvar_click = st.button("Salvar", key=f"salvar_{chave}")
    with col2:
        adicionar = st.button("Adicionar linha", key=f"add_{chave}")
    with col3:
        descartar = st.button("Descartar alterações", key=f"descarte_{chave}")
    if descartar:
        st.session_state["ciclo"] = _ciclo() + 1
        st.session_state["editando"] = False
        st.rerun()
    if adicionar:
        if len(atuais) >= limite:
            alerta(f"Esta tabela aceita até {limite} linhas.")
        else:
            salvar(atuais + [vazio])
            st.session_state["ciclo"] = _ciclo() + 1
            st.session_state["editando"] = False
            st.rerun()
    return salvar_click


def _pdf(chave: str, usuario: dict) -> None:
    if st.button("Gerar PDF desta tela", key=f"pdfbtn_{chave}"):
        caminho, conteudo = pdfrel.gerar([chave], usuario)
        st.session_state[f"pdf_{chave}"] = (caminho.name, conteudo)
    pronto = st.session_state.get(f"pdf_{chave}")
    if pronto:
        st.download_button(
            "Baixar PDF",
            data=pronto[1],
            file_name=pronto[0],
            mime="application/pdf",
            key=f"pdfdown_{chave}",
        )


def _exemplo() -> None:
    if banco.config_get("exemplo", "0") == "1":
        nota(
            "Há números de exemplo neste painel (aluguel, produção de hoje, uma venda e produtos). "
            "Eles servem para ver as contas funcionando. Um administrador pode apagá-los em Configurações."
        )


def render_painel(usuario):
    cabecalho(
        "Painel geral",
        "Resumo do dia. Os cartões usam os custos fixos, a produção de hoje e o estoque já salvos.",
    )
    _exemplo()
    custos = banco.custos_atuais()
    margem = banco.config_float("margem", 0.30)
    com_ml = banco.config_float("comissao_ml", 0.105)
    com_sh = banco.config_float("comissao_shopee", 0.14)
    taxa_sh = banco.config_float("taxa_shopee", 20)
    ml = calculos.preco_canal(custos["total_peca"], margem, com_ml, 0, "Mercado Livre")
    sh = calculos.preco_canal(custos["total_peca"], margem, com_sh, taxa_sh, "Shopee")
    direta = calculos.preco_canal(custos["total_peca"], margem, 0, 0, "venda direta")
    medio = calculos.preco_medio([ml[0], sh[0], direta[0]])
    hoje = banco.producao_de(date.today().isoformat())
    capacidades = []
    for item in banco.listar_tecidos():
        capacidades.append((item["material"], calculos.pecas_possiveis(item["estoque_m2"], calculos.area_peca(item["largura"], item["comprimento"]))))
    for item in banco.listar_outros():
        capacidades.append((item["material"], calculos.pecas_possiveis(item["estoque"], item["consumo"])))
    menor, nomes = calculos.gargalo(capacidades)
    detalhes_ml = []
    for item in banco.listar_produtos("produtos_ml"):
        venda = calculos.venda_linha(item["quantidade"], item["preco"], com_ml, 0)
        venda["quantidade"] = item["quantidade"]
        detalhes_ml.append(venda)
    detalhes_sh = []
    for item in banco.listar_produtos("produtos_shopee"):
        venda = calculos.venda_linha(item["quantidade"], item["preco"], com_sh, taxa_sh)
        venda["quantidade"] = item["quantidade"]
        detalhes_sh.append(venda)
    tot_ml = calculos.totais_vendas(detalhes_ml)
    tot_sh = calculos.totais_vendas(detalhes_sh)
    ponderada = calculos.comissao_ponderada(tot_ml["faturamento"], tot_ml["comissao"], tot_sh["faturamento"], tot_sh["comissao"])
    kpis(
        [
            ("Custo por caneleira", moeda(custos["total_peca"]), "Fixo do dia + materiais, dividido pela produção de hoje.", "calcular"),
            ("Preço sugerido médio", moeda(medio), "Média entre Mercado Livre, Shopee e venda direta, quando dá para calcular.", "etiqueta"),
            ("Produzidas hoje", inteiro(hoje), "Quantidade salva na produção de hoje.", "caixa"),
            ("Ainda possíveis", inteiro(menor) if menor is not None else "—", calculos.juntar_nomes(nomes) if nomes else "Falta estoque ou consumo para achar o gargalo.", "alerta"),
            ("Comissão média", percentual_de_decimal(ponderada), "Comissão de ML e Shopee ponderada pelo faturamento lançado.", "grafico"),
            ("Custo do mês", moeda(custos["total_mes"]), "Custo do dia multiplicado pelos dias do rateio.", "caminhao"),
        ]
    )
    avisos = []
    limiar = banco.config_float("limiar_estoque", 0)
    for item in banco.listar_tecidos() + banco.listar_outros():
        estoque = item.get("estoque_m2", item.get("estoque"))
        minimo = item["minimo"] if item.get("minimo") is not None else (limiar if limiar > 0 else None)
        if minimo and estoque is not None and float(estoque) < float(minimo):
            avisos.append(f"{item['material'] or 'Material'} está abaixo do mínimo.")
    if margem + com_ml >= 1 or margem + com_sh >= 1:
        avisos.append("A margem e a comissão de um canal, somadas, chegaram a 100% ou mais. O preço desse canal não fecha.")
    if avisos:
        for mensagem in avisos:
            alerta(mensagem)
    else:
        nota("Nenhum alerta de estoque baixo ou de margem estourada.")
    c1, c2, c3 = st.columns(3)
    with c1:
        if st.button("Lançar produção", width="stretch"):
            st.session_state["pagina"] = "producao"
            st.rerun()
    with c2:
        if st.button("Atualizar estoque", width="stretch"):
            st.session_state["pagina"] = "estoque"
            st.rerun()
    with c3:
        if st.button("Gerar PDF", width="stretch"):
            st.session_state["pagina"] = "relatorios"
            st.rerun()
    st.subheader("Produção dos últimos 14 dias")
    serie = pd.DataFrame(banco.producao_periodo(14))
    serie["dia"] = pd.to_datetime(serie["data"]).dt.strftime("%d/%m")
    import altair as alt

    grafico = (
        alt.Chart(serie)
        .mark_bar(color="#C8102E", cornerRadiusTopLeft=3, cornerRadiusTopRight=3)
        .encode(x=alt.X("dia:N", sort=None, title="Dia"), y=alt.Y("quantidade:Q", title="Caneleiras"))
        .properties(height=240)
    )
    st.altair_chart(grafico, width="stretch")
    _pdf("painel", usuario)


def render_fixos(usuario):
    cabecalho("Custos fixos", "O que a fábrica paga por mês. Tecido e cola do dia ficam na produção, não aqui.")
    leitura = not _admin(usuario)
    if leitura:
        nota("Seu perfil pode consultar estes valores, mas não alterá-los.")
    campos = [("descricao", "Descrição", "texto"), ("valor", "Valor mensal (R$)", "num")]
    registros = banco.listar_fixos()
    editado = _editor("fixos", registros, campos, leitura)
    dias = banco.config_int("dias_mes", 30)
    if not leitura and _botoes_tabela("fixos", editado, campos, banco.salvar_fixos, {"descricao": "", "valor": None}, 80):
        avisos = banco.salvar_fixos(_linhas_editor(editado, campos))
        for aviso in avisos:
            alerta(aviso)
        st.session_state["ciclo"] = _ciclo() + 1
        st.session_state["editando"] = False
        st.rerun()
    total = banco.fixo_mes()
    por_dia = None if dias <= 0 else total / dias
    linhas = []
    for item in banco.listar_fixos():
        parte = None if not total or item["valor"] is None else float(item["valor"]) / total
        linhas.append([item["descricao"] or "—", moeda(item["valor"]), percentual_de_decimal(parte)])
    tabela(
        ["Descrição", "Valor mensal", "Participação"],
        linhas,
        ["left", "right", "right"],
        ["Total do mês", moeda(total), "100,00%" if total else "—"],
    )
    kpis(
        [
            ("Total no mês", moeda(total), "Soma do que está preenchido. Em branco entra como zero.", "calcular"),
            ("Gasto fixo por dia", moeda(por_dia), f"Total dividido por {dias} dias.", "grafico"),
        ]
    )
    _pdf("fixos", usuario)


def _render_canal(usuario, chave, titulo, ajuda, tabela_nome):
    cabecalho(titulo, ajuda)
    admin = _admin(usuario)
    if chave == "ml":
        taxa_padrao = banco.config_float("comissao_ml", 0.105) * 100
        campo = "comissao_ml_pct"
        if campo not in st.session_state:
            st.session_state[campo] = taxa_padrao
        st.number_input("Comissão do Mercado Livre (%)", min_value=0.0, max_value=99.0, step=0.01, key=campo, disabled=not admin, format="%.2f")
        nota("Na faixa de R$ 150 a R$ 700 a tarifa Clássica pode cair para 9,50%. Nesse caso, troque o percentual.")
        if admin and st.button("Salvar comissão", key="salvar_ml_taxa"):
            banco.config_set({"comissao_ml": float(st.session_state[campo]) / 100})
            st.rerun()
        comissao = banco.config_float("comissao_ml", 0.105)
        taxa = 0.0
    else:
        faixas = banco.faixas()
        indice = banco.config_int("faixa_shopee", 2)
        escolha = st.selectbox("Faixa da taxa fixa", [item["rotulo"] for item in faixas], index=min(indice, 3), disabled=not admin)
        novo_indice = [item["rotulo"] for item in faixas].index(escolha)
        if admin and st.button("Usar comissão e taxa desta faixa"):
            faixa = faixas[novo_indice]
            banco.config_set(
                {
                    "faixa_shopee": novo_indice,
                    "comissao_shopee": faixa["comissao"],
                    "taxa_shopee": faixa["taxa"],
                }
            )
            st.session_state.pop("comissao_shopee_pct", None)
            st.session_state.pop("taxa_shopee_rs", None)
            st.rerun()
        if "comissao_shopee_pct" not in st.session_state:
            st.session_state["comissao_shopee_pct"] = banco.config_float("comissao_shopee", 0.14) * 100
        if "taxa_shopee_rs" not in st.session_state:
            st.session_state["taxa_shopee_rs"] = banco.config_float("taxa_shopee", 20)
        c1, c2 = st.columns(2)
        with c1:
            st.number_input("Comissão (%)", min_value=0.0, max_value=99.0, step=0.01, key="comissao_shopee_pct", disabled=not admin, format="%.2f")
        with c2:
            st.number_input("Taxa fixa por item (R$)", min_value=0.0, step=0.01, key="taxa_shopee_rs", disabled=not admin, format="%.2f")
        if admin and st.button("Salvar comissão e taxa", key="salvar_shopee_taxa"):
            banco.config_set(
                {
                    "comissao_shopee": float(st.session_state["comissao_shopee_pct"]) / 100,
                    "taxa_shopee": float(st.session_state["taxa_shopee_rs"]),
                    "faixa_shopee": novo_indice,
                }
            )
            st.rerun()
        if not admin:
            nota("Seu perfil consulta a taxa, mas não a altera.")
        comissao = banco.config_float("comissao_shopee", 0.14)
        taxa = banco.config_float("taxa_shopee", 20)
    st.caption(f"Usado nas contas: comissão {percentual_de_decimal(comissao)}" + (f" e taxa fixa {moeda(taxa)} por item." if taxa else "."))
    campos = [
        ("nome", "Nome do produto", "texto"),
        ("quantidade", "Quantidade vendida", "int"),
        ("preco", "Preço de venda (R$)", "num"),
    ]
    registros = banco.listar_produtos(tabela_nome)
    editado = _editor(chave, registros, campos, False)
    if _botoes_tabela(chave, editado, campos, lambda linhas: banco.salvar_produtos(tabela_nome, linhas), {"nome": "", "quantidade": None, "preco": None}, 20):
        avisos = banco.salvar_produtos(tabela_nome, _linhas_editor(editado, campos))
        for aviso in avisos:
            alerta(aviso)
        st.session_state["ciclo"] = _ciclo() + 1
        st.session_state["editando"] = False
        st.rerun()
    detalhes = []
    for item in banco.listar_produtos(tabela_nome):
        venda = calculos.venda_linha(item["quantidade"], item["preco"], comissao, taxa)
        venda.update(nome=item["nome"], quantidade=item["quantidade"], preco=item["preco"])
        detalhes.append(venda)
    totais = calculos.totais_vendas(detalhes)
    if chave == "ml":
        linhas = [
            [item["nome"] or "—", inteiro(item["quantidade"]), moeda(item["preco"]), moeda(item["faturamento"]), moeda(item["comissao_total"]), moeda(None if item["faturamento"] is None else item["faturamento"] - item["comissao_total"])]
            for item in detalhes
        ]
        tabela(
            ["Produto", "Quantidade", "Preço", "Faturamento", "Comissão", "Líquido"],
            linhas,
            ["left", "right", "right", "right", "right", "right"],
            ["Total", inteiro(totais["itens"]), "—", moeda(totais["faturamento"]), moeda(totais["comissao"]), moeda(totais["liquido"])],
        )
    else:
        linhas = [
            [item["nome"] or "—", inteiro(item["quantidade"]), moeda(item["preco"]), moeda(item["faturamento"]), moeda(item["comissao_variavel"]), moeda(item["comissao_fixa"]), moeda(item["comissao_total"])]
            for item in detalhes
        ]
        tabela(
            ["Produto", "Quantidade", "Preço", "Faturamento", "Comissão variável", "Comissão fixa", "Comissão total"],
            linhas,
            ["left", "right", "right", "right", "right", "right", "right"],
            ["Total", inteiro(totais["itens"]), "—", moeda(totais["faturamento"]), moeda(totais["comissao_variavel"]), moeda(totais["comissao_fixa"]), moeda(totais["comissao"])],
        )
    kpis(
        [
            ("Itens", inteiro(totais["itens"]), "Soma das quantidades com preço preenchido.", "caixa"),
            ("Faturado", moeda(totais["faturamento"]), "Quantidade vezes o preço.", "grafico"),
            ("Comissões", moeda(totais["comissao"]), "O que a plataforma fica.", "etiqueta"),
            ("Ticket médio", moeda(totais["ticket"]), "Faturamento dividido pelos itens.", "calcular"),
        ]
    )
    _pdf(chave, usuario)


def render_ml(usuario):
    _render_canal(
        usuario,
        "ml",
        "Mercado Livre",
        "A comissão padrão da tarifa Clássica é 10,50%. O mesmo percentual entra no preço sugerido.",
        "produtos_ml",
    )


def render_shopee(usuario):
    _render_canal(
        usuario,
        "shopee",
        "Shopee",
        "A comissão padrão é 14%, mais uma taxa fixa por item, conforme a faixa de preço. A conta usa o que estiver salvo nos campos.",
        "produtos_shopee",
    )


def render_producao(usuario):
    cabecalho(
        "Produção e custos do dia",
        "Informe quantas caneleiras saíram hoje e quanto material foi gasto no dia, não o consumo de uma perna só.",
    )
    hoje = date.today().isoformat()
    atual = banco.producao_de(hoje) or 0
    campo = "producao_hoje"
    if campo not in st.session_state:
        st.session_state[campo] = int(atual)
    st.number_input("Caneleiras produzidas no dia", min_value=0, max_value=100000, step=1, key=campo)
    if st.button("Salvar produção de hoje"):
        banco.salvar_producao(hoje, int(st.session_state[campo]), usuario["login"])
        st.success("Produção de hoje salva. Se salvar de novo, a quantidade deste dia é substituída.")
    campos = [
        ("material", "Material", "texto"),
        ("consumo", "Consumo no dia", "num"),
        ("unidade", "Unidade", "texto"),
        ("custo_unitario", "Custo unitário (R$)", "num"),
    ]
    registros = banco.listar_materiais()
    editado = _editor("materiais", registros, campos, False)
    if _botoes_tabela("materiais", editado, campos, banco.salvar_materiais, {"material": "", "consumo": None, "unidade": "", "custo_unitario": None}, 10):
        avisos = banco.salvar_materiais(_linhas_editor(editado, campos))
        for aviso in avisos:
            alerta(aviso)
        st.session_state["ciclo"] = _ciclo() + 1
        st.session_state["editando"] = False
        st.rerun()
    custos = banco.custos_atuais()
    linhas = []
    for item in banco.listar_materiais():
        custo = None
        if item["consumo"] is not None and item["custo_unitario"] is not None:
            custo = float(item["consumo"]) * float(item["custo_unitario"])
        linhas.append([item["material"] or "—", medida(item["consumo"]), item["unidade"] or "—", moeda(item["custo_unitario"]), moeda(custo)])
    tabela(
        ["Material", "Consumo no dia", "Unidade", "Custo unitário", "Custo no dia"],
        linhas,
        ["left", "right", "left", "right", "right"],
        ["Total", "—", "—", "—", moeda(custos["materiais_dia"])],
    )
    kpis(
        [
            ("Fixo no mês", moeda(custos["fixo_mes"]), "Soma da tela Custos fixos.", "calcular"),
            ("Fixo no dia", moeda(custos["fixo_dia"]), "Fixo do mês dividido pelos dias.", "grafico"),
            ("Materiais no dia", moeda(custos["materiais_dia"]), "Consumo vezes o custo unitário.", "caixa"),
            ("Materiais por caneleira", moeda(custos["material_peca"]), "Materiais do dia divididos pela produção.", "etiqueta"),
            ("Custo total no dia", moeda(custos["total_dia"]), "Fixo do dia mais materiais.", "caminhao"),
            ("Custo total no mês", moeda(custos["total_mes"]), "Custo do dia vezes os dias do rateio.", "grafico"),
            ("Fixo por caneleira", moeda(custos["fixo_peca"]), "Fixo do dia dividido pela produção.", "calcular"),
            ("Custo por caneleira", moeda(custos["total_peca"]), "Fixo da peça mais material da peça.", "alerta"),
        ]
    )
    if custos["total_peca"] is None:
        alerta("Informe a produção do dia, com pelo menos 1 caneleira, para ver o custo e o preço por peça.")
    admin = _admin(usuario)
    if "margem_pct" not in st.session_state:
        st.session_state["margem_pct"] = banco.config_float("margem", 0.30) * 100
    st.number_input("Margem de lucro sobre o preço de venda (%)", min_value=0.0, max_value=99.0, step=0.01, key="margem_pct", disabled=not admin, format="%.2f")
    if admin and st.button("Salvar margem padrão"):
        banco.config_set({"margem": float(st.session_state["margem_pct"]) / 100})
        st.rerun()
    margem = banco.config_float("margem", 0.30) if not admin else float(st.session_state["margem_pct"]) / 100
    if admin:
        margem = float(st.session_state["margem_pct"]) / 100
    com_ml = banco.config_float("comissao_ml", 0.105)
    com_sh = banco.config_float("comissao_shopee", 0.14)
    taxa_sh = banco.config_float("taxa_shopee", 20)
    canais = [
        ("Mercado Livre", *calculos.preco_canal(custos["total_peca"], margem, com_ml, 0, "Mercado Livre")),
        ("Shopee", *calculos.preco_canal(custos["total_peca"], margem, com_sh, taxa_sh, "Shopee")),
        ("Venda direta", *calculos.preco_canal(custos["total_peca"], margem, 0, 0, "venda direta")),
    ]
    blocos = []
    for nome, preco, lucro, comissao, mensagem in canais:
        if mensagem:
            blocos.append((nome, "—", mensagem, "etiqueta"))
        else:
            blocos.append((nome, moeda(preco), f"Lucro {moeda(lucro)} · comissão {moeda(comissao)}", "etiqueta"))
    st.subheader("Preço sugerido")
    kpis(blocos)
    _pdf("producao", usuario)


def render_estoque(usuario):
    cabecalho(
        "Estoque",
        "Tecidos entram em metros quadrados. Metro linear vezes a largura do rolo vira m². A caneleira possível é um número inteiro, porque pedaço de peça não conta. Referência por perna, já sugerida: courvin 0,189 m; espuma D33 0,132 m; EVA 0,183 m; tecido acoplado 0,189 m; viés 2,052 m; velcro 0,36 m; cola 112,5 g. A perna mede 50 cm × 45 cm (0,225 m²).",
    )
    campos_t = [
        ("material", "Material", "texto"),
        ("largura", "Largura por peça (m)", "num"),
        ("comprimento", "Comprimento por peça (m)", "num"),
        ("estoque_m2", "Estoque (m²)", "num"),
        ("minimo", "Mínimo para alerta", "num"),
    ]
    campos_o = [
        ("material", "Material", "texto"),
        ("consumo", "Consumo por peça", "num"),
        ("estoque", "Estoque", "num"),
        ("unidade", "Unidade", "texto"),
        ("minimo", "Mínimo para alerta", "num"),
    ]
    tecidos = banco.listar_tecidos()
    outros = banco.listar_outros()
    st.subheader("Tecidos e lâminas")
    edit_t = _editor("tecidos", tecidos, campos_t, False)
    if _botoes_tabela("tecidos", edit_t, campos_t, banco.salvar_tecidos, {"material": "", "largura": None, "comprimento": None, "estoque_m2": None, "minimo": None}, 40):
        for aviso in banco.salvar_tecidos(_linhas_editor(edit_t, campos_t)):
            alerta(aviso)
        st.session_state["ciclo"] = _ciclo() + 1
        st.session_state["editando"] = False
        st.rerun()
    st.subheader("Outros materiais")
    edit_o = _editor("outros", outros, campos_o, False)
    if _botoes_tabela("outros", edit_o, campos_o, banco.salvar_outros, {"material": "", "consumo": None, "estoque": None, "unidade": "", "minimo": None}, 40):
        for aviso in banco.salvar_outros(_linhas_editor(edit_o, campos_o)):
            alerta(aviso)
        st.session_state["ciclo"] = _ciclo() + 1
        st.session_state["editando"] = False
        st.rerun()
    limiar = banco.config_float("limiar_estoque", 0)
    linhas_t = []
    baixas = set()
    capacidades = []
    for indice, item in enumerate(banco.listar_tecidos()):
        area = calculos.area_peca(item["largura"], item["comprimento"])
        pecas = calculos.pecas_possiveis(item["estoque_m2"], area)
        capacidades.append((item["material"], pecas))
        minimo = item["minimo"] if item["minimo"] is not None else (limiar if limiar > 0 else None)
        if minimo and item["estoque_m2"] is not None and float(item["estoque_m2"]) < float(minimo):
            baixas.add(indice)
        linhas_t.append([item["material"] or "—", medida(item["largura"]), medida(item["comprimento"]), medida(area), medida(item["estoque_m2"]), inteiro(pecas)])
    linhas_o = []
    baixas_o = set()
    for indice, item in enumerate(banco.listar_outros()):
        pecas = calculos.pecas_possiveis(item["estoque"], item["consumo"])
        capacidades.append((item["material"], pecas))
        minimo = item["minimo"] if item["minimo"] is not None else (limiar if limiar > 0 else None)
        if minimo and item["estoque"] is not None and float(item["estoque"]) < float(minimo):
            baixas_o.add(indice)
        linhas_o.append([item["material"] or "—", medida(item["consumo"]), item["unidade"] or "—", medida(item["estoque"]), inteiro(pecas)])
    menor, nomes = calculos.gargalo(capacidades)
    kpis(
        [
            ("Caneleiras ainda produzíveis", inteiro(menor) if menor is not None else "—", "O menor número inteiro entre os materiais preenchidos.", "caixa"),
            ("Material gargalo", calculos.juntar_nomes(nomes), "A linha que trava a produção.", "alerta"),
        ]
    )
    tabela(["Material", "Largura", "Comprimento", "Área por peça", "Estoque m²", "Caneleiras"], linhas_t, ["left", "right", "right", "right", "right", "right"], baixas=baixas)
    tabela(["Material", "Consumo por peça", "Unidade", "Estoque", "Caneleiras"], linhas_o, ["left", "right", "left", "right", "right"], baixas=baixas_o)
    _pdf("estoque", usuario)


def render_vendas(usuario):
    cabecalho("Vendas", "Um lançamento rápido. A comissão é a do canal, no momento da venda. O lucro desconta essa comissão e o custo atual da caneleira, se ele já existir.")
    custos = banco.custos_atuais()
    with st.form("venda_rapida"):
        c1, c2, c3 = st.columns(3)
        with c1:
            dia = st.date_input("Data", value=date.today())
            canal = st.selectbox("Canal", ["Mercado Livre", "Shopee", "Direta"])
        with c2:
            produto = st.text_input("Produto", value="Caneleira acolchoada")
            quantidade = st.number_input("Quantidade", min_value=1, step=1, value=1)
        with c3:
            preco = st.number_input("Preço unitário (R$)", min_value=0.0, step=0.01, value=0.0, format="%.2f")
        enviar = st.form_submit_button("Registrar venda")
    if enviar:
        if preco <= 0:
            alerta("Informe o preço unitário para registrar a venda.")
        else:
            if canal == "Mercado Livre":
                comissao, taxa = banco.config_float("comissao_ml", 0.105), 0
            elif canal == "Shopee":
                comissao, taxa = banco.config_float("comissao_shopee", 0.14), banco.config_float("taxa_shopee", 20)
            else:
                comissao, taxa = 0, 0
            venda = calculos.venda_linha(int(quantidade), float(preco), comissao, taxa)
            lucro = None
            if custos["total_peca"] is not None and venda["faturamento"] is not None:
                lucro = venda["faturamento"] - venda["comissao_total"] - custos["total_peca"] * int(quantidade)
            banco.inserir_venda(
                {
                    "data": dia.isoformat(),
                    "canal": canal,
                    "produto": texto(produto),
                    "quantidade": int(quantidade),
                    "preco": float(preco),
                    "comissao": venda["comissao_total"],
                    "lucro": lucro,
                    "usuario": usuario["login"],
                }
            )
            st.success("Venda registrada.")
    vendas = banco.listar_vendas()
    meses = sorted({item["data"][:7] for item in vendas}, reverse=True)
    c1, c2 = st.columns(2)
    with c1:
        mes = st.selectbox("Mês", ["Todos"] + meses)
    with c2:
        canal_f = st.selectbox("Canal do filtro", ["Todos", "Mercado Livre", "Shopee", "Direta"])
    filtradas = [
        item
        for item in vendas
        if (mes == "Todos" or item["data"].startswith(mes)) and (canal_f == "Todos" or item["canal"] == canal_f)
    ]
    linhas = []
    total_fat = total_com = 0.0
    lucros = []
    for item in filtradas:
        fat = (item["quantidade"] or 0) * (item["preco"] or 0)
        total_fat += fat
        total_com += item["comissao"] or 0
        if item["lucro"] is not None:
            lucros.append(item["lucro"])
        linhas.append([item["data"], item["canal"], item["produto"] or "—", inteiro(item["quantidade"]), moeda(item["preco"]), moeda(item["comissao"]), moeda(item["lucro"])])
    tabela(
        ["Data", "Canal", "Produto", "Qtd", "Preço", "Comissão", "Lucro estimado"],
        linhas,
        ["left", "left", "left", "right", "right", "right", "right"],
        ["Total", "—", "—", "—", moeda(total_fat), moeda(total_com), moeda(sum(lucros) if lucros else None)],
    )
    _pdf("vendas", usuario)


def render_relatorios(usuario):
    cabecalho("Relatórios", "O PDF usa o que já está salvo. Tabela vazia aparece como “Sem dados lançados”, com acentos corretos.")
    if st.button("Gerar PDF consolidado"):
        caminho, conteudo = pdfrel.gerar(list(pdfrel.TODAS), usuario)
        st.session_state["pdf_todos"] = (caminho.name, conteudo)
    pronto = st.session_state.get("pdf_todos")
    if pronto:
        st.download_button("Baixar PDF consolidado", data=pronto[1], file_name=pronto[0], mime="application/pdf")
    for chave, rotulo in (
        ("painel", "Painel geral"),
        ("fixos", "Custos fixos"),
        ("ml", "Mercado Livre"),
        ("shopee", "Shopee"),
        ("producao", "Produção"),
        ("estoque", "Estoque"),
        ("vendas", "Vendas"),
    ):
        if st.button(f"Gerar PDF — {rotulo}", key=f"rel_{chave}"):
            caminho, conteudo = pdfrel.gerar([chave], usuario)
            st.session_state[f"relpdf_{chave}"] = (caminho.name, conteudo)
        item = st.session_state.get(f"relpdf_{chave}")
        if item:
            st.download_button(f"Baixar {rotulo}", data=item[1], file_name=item[0], mime="application/pdf", key=f"reldown_{chave}")


def render_usuarios(usuario):
    if not _admin(usuario):
        alerta("Só o perfil administrador abre esta tela.")
        return
    cabecalho("Gerenciar usuários", "O operador vê os painéis e lança produção, estoque e vendas. Não muda taxa nem custo fixo.")
    linhas = [[item["nome"], item["login"], item["perfil"], "Ativo" if item["ativo"] else "Desativado"] for item in auth.listar_usuarios()]
    tabela(["Nome", "Login", "Perfil", "Status"], linhas, ["left", "left", "left", "left"])
    st.subheader("Adicionar usuário")
    with st.form("novo_usuario"):
        nome = st.text_input("Nome")
        login = st.text_input("Login")
        senha = st.text_input("Senha", type="password")
        perfil = st.selectbox("Perfil", ["operador", "admin"])
        if st.form_submit_button("Adicionar usuário"):
            erro = auth.criar_usuario(login, nome, senha, perfil)
            alerta(erro) if erro else st.success("Usuário adicionado.")
            if not erro:
                st.rerun()
    st.subheader("Redefinir senha ou ativar")
    logins = [item["login"] for item in auth.listar_usuarios()]
    if not logins:
        return
    escolhido = st.selectbox("Usuário", logins)
    nova = st.text_input("Nova senha", type="password", key="nova_senha_admin")
    c1, c2, c3 = st.columns(3)
    with c1:
        if st.button("Redefinir senha"):
            erro = auth.redefinir_senha(escolhido, nova)
            alerta(erro) if erro else st.success("Senha redefinida.")
    with c2:
        if st.button("Desativar"):
            erro = auth.alternar_ativo(escolhido, False, usuario["login"])
            alerta(erro) if erro else st.success("Usuário desativado.")
            if not erro:
                st.rerun()
    with c3:
        if st.button("Ativar"):
            erro = auth.alternar_ativo(escolhido, True, usuario["login"])
            alerta(erro) if erro else st.success("Usuário ativado.")
            if not erro:
                st.rerun()


def render_config(usuario):
    if not _admin(usuario):
        alerta("Só o perfil administrador abre esta tela.")
        return
    cabecalho("Configurações", "Estes ajustes valem para todo mundo que abre o painel nesta rede.")
    empresa = st.text_input("Nome da empresa", value=banco.config_get("empresa", "Fábrica de caneleiras"))
    dias = st.number_input("Dias no mês para o rateio", min_value=1, max_value=31, value=banco.config_int("dias_mes", 30), step=1)
    margem = st.number_input("Margem padrão (%)", min_value=0.0, max_value=99.0, value=banco.config_float("margem", 0.30) * 100, step=0.01, format="%.2f")
    limiar = st.number_input("Limiar de alerta de estoque", min_value=0.0, value=banco.config_float("limiar_estoque", 0), step=0.1, help="Usado quando a linha do estoque não tem mínimo próprio. Zero desliga.")
    logo = st.text_input("Caminho da logo", value=banco.config_get("logo", "assets/logo.png"))
    st.caption("Troque o arquivo assets/logo.png ou informe outro caminho dentro da pasta do projeto. PNG ou JPG.")
    if st.button("Salvar configurações"):
        banco.config_set(
            {
                "empresa": texto(empresa) or "Fábrica de caneleiras",
                "dias_mes": int(dias),
                "margem": float(margem) / 100,
                "limiar_estoque": float(limiar),
                "logo": texto(logo, 180) or "assets/logo.png",
            }
        )
        st.success("Configurações salvas.")
    st.subheader("Faixas da Shopee")
    faixas = banco.faixas()
    for indice, faixa in enumerate(faixas):
        st.markdown(f"**{faixa['rotulo']}**")
        c1, c2 = st.columns(2)
        with c1:
            faixas[indice]["comissao"] = st.number_input(
                f"Comissão decimal da faixa {indice + 1}",
                min_value=0.0,
                max_value=0.99,
                value=float(faixa["comissao"]),
                step=0.001,
                key=f"faixa_com_{indice}",
                help="0,105 significa 10,50%.",
            )
        with c2:
            faixas[indice]["taxa"] = st.number_input(
                f"Taxa fixa da faixa {indice + 1} (R$)",
                min_value=0.0,
                value=float(faixa["taxa"]),
                step=0.01,
                key=f"faixa_taxa_{indice}",
            )
    if st.button("Salvar faixas"):
        import json

        banco.config_set({"faixas_shopee": json.dumps(faixas, ensure_ascii=False)})
        st.success("Faixas salvas. Use o botão da tela Shopee para aplicar uma delas na comissão vigente.")
    st.subheader("Cópia e limpeza")
    st.download_button(
        "Exportar todos os dados (ZIP com CSVs)",
        data=banco.exportar_zip(),
        file_name="caneleiras-dados.zip",
        mime="application/zip",
    )
    arquivo = st.file_uploader("Restaurar backup (ZIP de CSVs ou arquivo .db)", type=["zip", "db"])
    if arquivo is not None and st.button("Restaurar este backup"):
        conteudo = arquivo.getvalue()
        if arquivo.name.endswith(".db"):
            from modulos.caminhos import BANCO

            BANCO.write_bytes(conteudo)
            banco.iniciar()
        else:
            banco.restaurar_zip(conteudo)
        st.success("Backup restaurado.")
        st.rerun()
    if banco.config_get("exemplo", "0") == "1" and st.button("Apagar dados de exemplo"):
        banco.apagar_exemplo()
        st.success("Os valores de exemplo foram apagados. As listas de materiais continuam, vazias de preço e estoque.")
        st.rerun()
    st.markdown("Para zerar os lançamentos e manter os usuários, digite **APAGAR**.")
    confirmacao = st.text_input("Confirmação", key="confirma_limpar")
    if st.button("Limpar lançamentos"):
        if confirmacao.strip().upper() == "APAGAR":
            banco.limpar_lancamentos()
            st.success("Lançamentos limpos. Os usuários continuam.")
            st.rerun()
        else:
            alerta("Digite APAGAR para confirmar. Nada foi apagado.")


def render_meus_dados(usuario):
    cabecalho("Meus dados", "Troque a sua senha. Ela fica só neste computador, embaralhada, nunca em texto puro.")
    if usuario.get("senha_inicial"):
        alerta("A senha inicial é admin. Troque quando puder. O painel continua aberto enquanto isso.")
    with st.form("troca_senha"):
        atual = st.text_input("Senha atual", type="password")
        nova = st.text_input("Nova senha", type="password")
        if st.form_submit_button("Trocar senha"):
            erro = auth.trocar_propria_senha(usuario["login"], atual, nova)
            if erro:
                alerta(erro)
            else:
                st.session_state["usuario"]["senha_inicial"] = 0
                st.success("Senha alterada.")


PAGINAS = {
    "painel": render_painel,
    "fixos": render_fixos,
    "ml": render_ml,
    "shopee": render_shopee,
    "producao": render_producao,
    "estoque": render_estoque,
    "vendas": render_vendas,
    "relatorios": render_relatorios,
    "usuarios": render_usuarios,
    "config": render_config,
    "meus": render_meus_dados,
}
