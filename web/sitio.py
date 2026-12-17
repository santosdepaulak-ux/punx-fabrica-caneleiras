"""Painel em páginas normais, sem a conexão que o navegador publicado não abre."""

from __future__ import annotations

import html
import json

import calculos
import estado as modelo
import formato
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import HTMLResponse, JSONResponse, PlainTextResponse, Response
from starlette.routing import Route

PAGINA = HTMLResponse


def e(valor) -> str:
    return html.escape("" if valor is None else str(valor), quote=True)


def json_seguro(obj) -> str:
    return json.dumps(obj, ensure_ascii=False).replace("<", "\\u003c")


def num_input(valor) -> str:
    if valor is None:
        return ""
    texto = f"{float(valor):.6f}".rstrip("0").rstrip(".")
    return texto


def campo(rotulo, caminho, valor, ajuda=""):
    return (
        f"<label class='campo'><span>{e(rotulo)}</span>"
        f"<input data-c='{e(caminho)}' value='{e(num_input(valor) if not isinstance(valor, str) else valor)}' inputmode='decimal'>"
        f"{f'<small>{e(ajuda)}</small>' if ajuda else ''}</label>"
    )


def texto_input(caminho, valor, largo=False):
    classe = "largo" if largo else ""
    return f"<input class='{classe}' data-c='{e(caminho)}' value='{e(valor or '')}'>"


def numero_input(caminho, valor):
    return f"<input data-c='{e(caminho)}' value='{e(num_input(valor))}' inputmode='decimal'>"


def notas(avisos) -> str:
    if not avisos:
        return ""
    itens = "".join(f"<p>{e(texto)}</p>" for texto in avisos)
    return f"<div class='aviso'>{itens}</div>"


def nota(texto) -> str:
    return f"<p class='nota'>{e(texto)}</p>"


def cards(itens) -> str:
    blocos = []
    for titulo, valor, detalhe in itens:
        blocos.append(
            "<article class='card'>"
            f"<h3>{e(titulo)}</h3><strong>{e(valor)}</strong><p>{e(detalhe)}</p></article>"
        )
    return f"<div class='grade'>{''.join(blocos)}</div>"


def tabela(colunas, linhas, alinhamentos, rodape=None, marcas=None) -> str:
    cabeca = "".join(f"<th>{e(coluna)}</th>" for coluna in colunas)
    corpo = []
    for indice, linha in enumerate(linhas):
        classe = " class='gargalo'" if marcas and indice in marcas else ""
        celulas = []
        for posicao, celula in enumerate(linha):
            estilo = " class='num'" if alinhamentos[posicao] == "right" else ""
            if isinstance(celula, tuple):
                celulas.append(f"<td{estilo}>{celula[0]}</td>")
            else:
                celulas.append(f"<td{estilo}>{e(celula)}</td>")
        corpo.append(f"<tr{classe}>{''.join(celulas)}</tr>")
    fim = ""
    if rodape:
        celulas = []
        for posicao, celula in enumerate(rodape):
            estilo = " class='num'" if alinhamentos[posicao] == "right" else ""
            celulas.append(f"<td{estilo}>{e(celula)}</td>")
        fim = f"<tfoot><tr>{''.join(celulas)}</tr></tfoot>"
    return (
        "<div class='rolagem'><p class='pista'>Deslize para o lado para ver o restante da tabela.</p><table><thead><tr>"
        + cabeca
        + "</tr></thead><tbody>"
        + "".join(corpo)
        + "</tbody>"
        + fim
        + "</table></div>"
    )


def botoes_tabela(nome: str) -> str:
    return (
        "<div class='botoes'>"
        f"<button type='button' data-acao='adicionar' data-extra='{e(nome)}'>Adicionar linha</button>"
        f"<button type='button' data-acao='limpar' data-extra='{e(nome)}'>Apagar linhas em branco</button>"
        "</div>"
    )


def lateral(est) -> str:
    custos = modelo.custos(est)
    direto = calculos.preco_venda(custos["total_peca"], est["margem"], 0, 0, "venda direta")
    menor, nomes = calculos.gargalo([(nome, pecas) for nome, pecas, _ in modelo.capacidades(est)])
    gargalo = (
        f"Gargalo: {calculos.juntar_nomes(nomes)}."
        if menor is not None and nomes
        else "O gargalo aparece quando houver estoque e consumo lançados."
    )
    pecas = formato.inteiro(menor) if menor is not None else "—"
    return (
        "<h2>Situação agora</h2>"
        f"<p class='par'><span>Custo por caneleira</span><strong>{e(formato.moeda(custos['total_peca']))}</strong></p>"
        f"<p class='par'><span>Preço na venda direta</span><strong>{e(formato.moeda(direto[0]))}</strong></p>"
        f"<p class='par'><span>Caneleiras no estoque</span><strong>{e(pecas)}</strong></p>"
        f"<p class='miudo'>{e(gargalo)}</p>"
    )


def pagina_custos(est, avisos) -> str:
    dias = est["dias_mes"]
    total = modelo.fixo_mes(est)
    por_dia = None if dias <= 0 else total / dias
    linhas = []
    for indice, linha in enumerate(est["custos"]):
        parte = calculos.participacao(linha["valor"], total) if linha["valor"] is not None else None
        linhas.append(
            [
                (texto_input(f"custos.{indice}.descricao", linha["descricao"], True),),
                (numero_input(f"custos.{indice}.valor", linha["valor"]),),
                formato.percentual(parte) if parte is not None else "—",
            ]
        )
    fixo_peca = calculos.custo_producao(total, dias, 0, est["producao_dia"])["fixo_peca"]
    return (
        "<h1>Custos fixos</h1>"
        + notas(avisos)
        + nota(
            "Lance aqui o que a fábrica paga por mês, em reais. "
            "O total deste mês entra no Painel e é dividido pelos dias do rateio. "
            "Tecido, espuma, viés, velcro e cola do dia não entram nesta lista: eles vão no Painel, no consumo do dia."
        )
        + campo("Dias no mês para o rateio", "dias_mes", est["dias_mes"], "Padrão: 30. O mesmo número vale no Painel.")
        + "<p class='miudo'>Nos campos numéricos, digite o decimal com ponto. Exemplo: 1500.50 aparece depois como R$ 1.500,50.</p>"
        + botoes_tabela("custos")
        + tabela(
            ["Descrição", "Valor mensal (R$)", "Participação"],
            linhas,
            ["left", "right", "right"],
            ["Total do mês", formato.moeda(total), "100,00%" if total > 0 else "—"],
        )
        + cards(
            [
                ("Total de gastos fixos por mês", formato.moeda(total), "Soma dos valores preenchidos. Em branco entra como zero."),
                ("Gasto fixo por dia", formato.moeda(por_dia), f"Total do mês dividido por {formato.inteiro(dias)} dias."),
                (
                    "Quanto cada caneleira carrega de fixo",
                    formato.moeda(fixo_peca),
                    "Só entra quando a produção do dia, no Painel, for pelo menos 1.",
                ),
            ]
        )
    )


def _tabela_vendas(nome, linhas_estado, comissao, taxa, com_fixa: bool):
    detalhes, totais = modelo.vendas(linhas_estado, comissao, taxa)
    linhas = []
    fora = []
    for indice, item in enumerate(detalhes):
        if com_fixa:
            oficial = calculos.faixa_oficial(item["preco"])
            if oficial is not None and (
                abs(oficial[1] - comissao) > 0.001 or abs(oficial[2] - taxa) > 0.001
            ):
                fora.append(f"{item['nome'] or 'Produto sem nome'} está em «{oficial[0]}»")
        base = [
            (texto_input(f"{nome}.{indice}.nome", item["nome"], True),),
            (numero_input(f"{nome}.{indice}.quantidade", item["quantidade"]),),
            (numero_input(f"{nome}.{indice}.preco", item["preco"]),),
            formato.moeda(item["faturamento"]) if item["faturamento"] is not None else "—",
        ]
        if com_fixa:
            base.extend(
                [
                    formato.moeda(item["comissao_variavel"]) if item["comissao_variavel"] is not None else "—",
                    formato.moeda(item["comissao_fixa"]) if item["comissao_fixa"] is not None else "—",
                    formato.moeda(item["comissao_total"]) if item["comissao_total"] is not None else "—",
                ]
            )
        else:
            liquido = None if item["faturamento"] is None else item["faturamento"] - item["comissao_total"]
            base.extend(
                [
                    formato.moeda(item["comissao_total"]) if item["comissao_total"] is not None else "—",
                    formato.moeda(liquido) if liquido is not None else "—",
                ]
            )
        linhas.append(base)
    return linhas, totais, fora


def pagina_ml(est, avisos) -> str:
    comissao = est["comissao_ml"]
    linhas, totais, _ = _tabela_vendas("ml", est["ml"], comissao, 0, False)
    return (
        "<h1>Mercado Livre</h1>"
        + notas(avisos)
        + nota(
            "A comissão padrão da tarifa Clássica é 10,50%. "
            "Na faixa de R$ 150 a R$ 700, a Clássica pode cair para 9,50%: nesse caso, troque o percentual abaixo. "
            "A comissão de cada linha é o faturamento vezes esse percentual. O Painel usa o mesmo percentual para sugerir o preço."
        )
        + campo("Comissão do Mercado Livre (%)", "comissao_ml", comissao, "Digite com ponto. Exemplo: 10.50 significa 10,50%.")
        + f"<p class='miudo'>Comissão usada nos cálculos: {e(formato.percentual(comissao))}.</p>"
        + botoes_tabela("ml")
        + tabela(
            [
                "Nome do produto",
                "Quantidade vendida",
                "Preço de venda (R$)",
                "Faturamento (R$)",
                "Comissão (R$)",
                "Líquido depois da comissão (R$)",
            ],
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
        + cards(
            [
                ("Total de itens vendidos", formato.inteiro(totais["itens"]), "Soma das quantidades com preço preenchido."),
                ("Total faturado", formato.moeda(totais["faturamento"]), "Quantidade × preço de cada linha."),
                ("Total em comissões", formato.moeda(totais["comissao"]), f"Faturamento × {formato.percentual(comissao)}."),
                (
                    "Líquido depois da comissão",
                    formato.moeda(totais["liquido"]),
                    "O que sobra do faturamento depois da comissão do Mercado Livre. Ainda não desconta o custo de produção.",
                ),
                ("Ticket médio", formato.moeda(totais["ticket"]), "Faturamento total dividido pelos itens. Fica em branco se não houver itens."),
            ]
        )
    )


def pagina_shopee(est, avisos) -> str:
    opcoes = []
    for rotulo, _, _ in calculos.FAIXAS_SHOPEE:
        marca = " selected" if rotulo == est["faixa_shopee"] else ""
        opcoes.append(f"<option value='{e(rotulo)}'{marca}>{e(rotulo)}</option>")
    linhas, totais, fora = _tabela_vendas(
        "shopee", est["shopee"], est["comissao_shopee"], est["taxa_fixa_shopee"], True
    )
    aviso_faixa = ""
    if fora:
        aviso_faixa = nota(
            "A conta desta tela usa a comissão e a taxa fixa dos campos acima, em todas as linhas. "
            "Pelo preço de venda, estas linhas cairiam em outra faixa oficial: "
            + "; ".join(fora)
            + ". Se for o caso, troque a faixa ou separe as vendas."
        )
    return (
        "<h1>Shopee</h1>"
        + notas(avisos)
        + nota(
            "A comissão padrão é 14%, mais uma taxa fixa por item, conforme a faixa de preço. "
            "Ao trocar a faixa, a comissão e a taxa fixa são preenchidas sozinhas. "
            "Você ainda pode editar os dois números: o cálculo usa o que estiver escrito nos campos, em todas as linhas."
        )
        + "<label class='campo'><span>Faixa de preço da taxa fixa</span>"
        + f"<select data-c='faixa_shopee' data-acao='faixa'>{''.join(opcoes)}</select></label>"
        + "<div class='dupla'>"
        + campo("Comissão da Shopee (%)", "comissao_shopee", est["comissao_shopee"], "Até R$ 79,99 a faixa oficial é 20%.")
        + campo("Taxa fixa por item (R$)", "taxa_fixa_shopee", est["taxa_fixa_shopee"], "Valor em reais cobrado em cada unidade vendida.")
        + "</div>"
        + (
            f"<p class='miudo'>Usado nos cálculos: comissão {e(formato.percentual(est['comissao_shopee']))} "
            f"e taxa fixa {e(formato.moeda(est['taxa_fixa_shopee']))} por item.</p>"
        )
        + "<div class='botoes'><button type='button' data-acao='faixa'>Recolocar comissão e taxa fixa desta faixa</button></div>"
        + botoes_tabela("shopee")
        + tabela(
            [
                "Nome do produto",
                "Quantidade vendida",
                "Preço de venda (R$)",
                "Faturamento (R$)",
                "Comissão variável (R$)",
                "Comissão fixa (R$)",
                "Comissão total (R$)",
            ],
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
        + aviso_faixa
        + cards(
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
                ("Ticket médio", formato.moeda(totais["ticket"]), "Faturamento total dividido pelos itens."),
            ]
        )
    )


def card_preco(titulo, preco, lucro, comissao, mensagem, detalhe) -> str:
    if mensagem:
        miolo = f"<p>{e(mensagem)}</p>"
    else:
        miolo = (
            f"<strong>{e(formato.moeda(preco))}</strong>"
            f"<p>Lucro na peça: {e(formato.moeda(lucro))}</p>"
            f"<p>Comissão na peça: {e(formato.moeda(comissao))}</p>"
        )
    return f"<article class='card preco'><h3>{e(titulo)}</h3>{miolo}<p>{e(detalhe)}</p></article>"


def pagina_painel(est, avisos) -> str:
    custos = modelo.custos(est)
    linhas = []
    for indice, linha in enumerate(est["materiais"]):
        custo = None
        if linha["consumo"] is not None and linha["custo"] is not None:
            custo = linha["consumo"] * linha["custo"]
        linhas.append(
            [
                (texto_input(f"materiais.{indice}.material", linha["material"], True),),
                (numero_input(f"materiais.{indice}.consumo", linha["consumo"]),),
                (texto_input(f"materiais.{indice}.unidade", linha["unidade"]),),
                (numero_input(f"materiais.{indice}.custo", linha["custo"]),),
                formato.moeda(custo) if custo is not None else "—",
            ]
        )
    aviso_custo = ""
    if est["producao_dia"] <= 0:
        aviso_custo = nota("Para ver o custo por caneleira e o preço sugerido, informe a produção do dia com pelo menos 1.")
    elif custos["total_peca"] == 0:
        aviso_custo = nota(
            "O custo por caneleira está zerado. Na venda direta e no Mercado Livre o preço sugerido fica R$ 0,00. "
            "Na Shopee a taxa fixa por item ainda entra no preço. Lance os gastos fixos ou o custo dos materiais do dia."
        )
    custo = custos["total_peca"]
    ml = calculos.preco_venda(custo, est["margem"], est["comissao_ml"], 0, "Mercado Livre")
    shopee = calculos.preco_venda(
        custo, est["margem"], est["comissao_shopee"], est["taxa_fixa_shopee"], "Shopee"
    )
    direta = calculos.preco_venda(custo, est["margem"], 0, 0, "venda direta")
    pecas_mes = est["producao_dia"] * est["dias_mes"]
    previsoes = []
    for nome, preco, comissao, taxa in (
        ("Mercado Livre", ml[0], est["comissao_ml"], 0.0),
        ("Shopee", shopee[0], est["comissao_shopee"], est["taxa_fixa_shopee"]),
        ("Venda direta", direta[0], 0.0, 0.0),
    ):
        prev = calculos.previsao_mes(pecas_mes, preco, est["margem"], comissao, taxa, custo)
        previsoes.append(
            [
                nome,
                formato.moeda(preco),
                formato.moeda(prev["faturamento"]),
                formato.moeda(prev["comissao"]),
                formato.moeda(prev["lucro"]),
                formato.moeda(prev["custo"]),
                formato.moeda(prev["liquido"]),
            ]
        )
    valor = formato.moeda
    return (
        "<h1>Painel</h1>"
        + notas(avisos)
        + nota(
            "Esta é a tela principal. A produção do dia e os materiais consumidos hoje formam o custo de uma caneleira. "
            "Os gastos fixos vêm da tela Custos fixos. As comissões vêm de Mercado Livre e Shopee. "
            "O preço sugerido já deixa a margem em cima do preço de venda e, nos canais, reserva a comissão."
        )
        + "<div class='dupla'>"
        + campo(
            "Caneleiras produzidas por dia",
            "producao_dia",
            est["producao_dia"],
            "Número inteiro de pernas prontas no dia.",
        )
        + campo("Dias no mês para o rateio", "dias_mes", est["dias_mes"], "Padrão: 30.")
        + "</div>"
        + "<p class='miudo'>No consumo do dia, digite o total usado hoje, não o consumo de uma perna.</p>"
        + "<div class='botoes'><button type='button' data-acao='consumo'>Calcular consumo do dia pela referência de uma perna</button></div>"
        + botoes_tabela("materiais")
        + tabela(
            ["Material", "Consumo no dia", "Unidade", "Custo unitário (R$)", "Custo no dia (R$)"],
            linhas,
            ["left", "right", "left", "right", "right"],
            ["Total de materiais", "—", "—", "—", formato.moeda(custos["materiais_dia"])],
        )
        + cards(
            [
                ("Gastos fixos por mês", valor(custos["fixo_mes"]), "Soma da tela Custos fixos."),
                ("Gasto fixo por dia", valor(custos["fixo_dia"]), f"Fixo do mês dividido por {formato.inteiro(est['dias_mes'])} dias."),
                ("Custo de materiais por dia", valor(custos["materiais_dia"]), "Soma de consumo × custo unitário."),
                ("Custo total por dia", valor(custos["total_dia"]), "Gasto fixo do dia + materiais do dia."),
                ("Custo total por mês", valor(custos["total_mes"]), "Custo total do dia × dias do rateio."),
                ("Custo de materiais por caneleira", valor(custos["material_peca"]), "Materiais do dia divididos pela produção."),
                ("Custo fixo rateado por caneleira", valor(custos["fixo_peca"]), "Gasto fixo do dia dividido pela produção."),
                ("Custo total de produção por caneleira", valor(custos["total_peca"]), "Custo fixo da peça + material da peça."),
            ]
        )
        + aviso_custo
        + "<h2>Preço de venda sugerido</h2>"
        + campo(
            "Margem de lucro desejada sobre o preço de venda (%)",
            "margem",
            est["margem"],
            "30 significa que 30% do preço de venda é lucro.",
        )
        + (
            f"<p class='miudo'>Margem usada: {e(formato.percentual(est['margem']))}. "
            f"Mercado Livre: {e(formato.percentual(est['comissao_ml']))}. "
            f"Shopee: {e(formato.percentual(est['comissao_shopee']))} + {e(formato.moeda(est['taxa_fixa_shopee']))} por item.</p>"
        )
        + "<div class='grade'>"
        + card_preco(
            "Mercado Livre",
            ml[0],
            ml[1],
            ml[2],
            ml[3],
            f"Preço = custo da caneleira ÷ (1 − margem − comissão). Comissão aproximada = preço × {formato.percentual(est['comissao_ml'])}.",
        )
        + card_preco(
            "Shopee",
            shopee[0],
            shopee[1],
            shopee[2],
            shopee[3],
            f"Preço = (custo + taxa fixa) ÷ (1 − margem − comissão). Comissão aproximada = preço × {formato.percentual(est['comissao_shopee'])} + {formato.moeda(est['taxa_fixa_shopee'])}.",
        )
        + card_preco(
            "Venda direta",
            direta[0],
            direta[1],
            direta[2],
            direta[3],
            "Sem comissão. Preço = custo da caneleira ÷ (1 − margem).",
        )
        + "</div>"
        + "<h2>Previsão do mês, se vender tudo o que produzir</h2>"
        + nota(
            f"Ritmo de {formato.inteiro(est['producao_dia'])} caneleiras por dia, em {formato.inteiro(est['dias_mes'])} dias: "
            f"{formato.inteiro(pecas_mes)} caneleiras no mês. Isto é uma previsão, não um lançamento do que já foi vendido."
        )
        + tabela(
            ["Canal", "Preço sugerido", "Faturamento", "Comissão", "Lucro", "Custo de produção", "Líquido depois da comissão"],
            previsoes,
            ["left", "right", "right", "right", "right", "right", "right"],
        )
    )


def pagina_estoque(est, avisos) -> str:
    caps = modelo.capacidades(est)
    menor, nomes = calculos.gargalo([(nome, pecas) for nome, pecas, _ in caps])
    linhas_t = []
    marcas = set()
    for indice, linha in enumerate(est["tecidos"]):
        area = calculos.area_peca(linha["largura"], linha["comprimento"])
        pecas = calculos.pecas_possiveis(linha["estoque"], area)
        if menor is not None and pecas == menor:
            marcas.add(indice)
        linhas_t.append(
            [
                (texto_input(f"tecidos.{indice}.material", linha["material"], True),),
                (numero_input(f"tecidos.{indice}.largura", linha["largura"]),),
                (numero_input(f"tecidos.{indice}.comprimento", linha["comprimento"]),),
                formato.medida(area) if area is not None else "—",
                (numero_input(f"tecidos.{indice}.estoque", linha["estoque"]),),
                formato.inteiro(pecas) if pecas is not None else "—",
            ]
        )
    linhas_o = []
    marcas_o = set()
    for indice, linha in enumerate(est["outros"]):
        pecas = calculos.pecas_possiveis(linha["estoque"], linha["consumo"])
        if menor is not None and pecas == menor:
            marcas_o.add(indice)
        linhas_o.append(
            [
                (texto_input(f"outros.{indice}.material", linha["material"], True),),
                (numero_input(f"outros.{indice}.consumo", linha["consumo"]),),
                (numero_input(f"outros.{indice}.estoque", linha["estoque"]),),
                formato.inteiro(pecas) if pecas is not None else "—",
            ]
        )
    dias, sobra = calculos.cobertura(menor, est["producao_dia"])
    if menor is None:
        resumo = cards(
            [
                ("Caneleiras possíveis", "—", "Preencha o estoque e o consumo, ou a área, de pelo menos um material."),
                ("Material gargalo", "—", "A linha em cinza é a que permite menos peças."),
                ("Dias cobertos", "—", "Depende da produção por dia informada no Painel."),
            ]
        )
    else:
        cobertura = "—" if dias is None else f"{formato.inteiro(dias)} dias"
        if dias is not None and sobra:
            cobertura += f", sobram {formato.inteiro(sobra)}"
        resumo = cards(
            [
                ("Caneleiras possíveis", formato.inteiro(menor), "O menor número inteiro entre os materiais preenchidos."),
                ("Material gargalo", calculos.juntar_nomes(nomes), "A linha em cinza é a que trava a produção."),
                ("Dias cobertos", cobertura, f"Com {formato.inteiro(est['producao_dia'])} caneleiras por dia."),
            ]
        )
    area_rolo = None
    if est["conv_metros"] and est["conv_largura"]:
        area_rolo = est["conv_metros"] * est["conv_largura"]
    return (
        "<h1>Estoque</h1>"
        + notas(avisos)
        + nota(
            "O estoque de tecido, espuma, EVA e courvin entra em metros quadrados. "
            "As caneleiras possíveis são um número inteiro, porque pedaço de peça não conta. "
            "A perna mede 50 cm × 45 cm, o que dá 0,225 m²."
        )
        + "<p class='miudo'>Referência por perna, já colocada e editável: courvin 0,189 m; espuma D33 (20 mm) 0,132 m; EVA 5 mm 0,183 m; tecido acoplado 0,189 m; viés 2,052 m; velcro macho 0,36 m; velcro fêmea 0,36 m; cola de contato 112,5 g. Nos tecidos, informe a largura do rolo em metros. A área da peça usa 0,50 m de largura e 0,45 m de comprimento.</p>"
        + resumo
        + "<h2>Tecidos e lâminas (m²)</h2>"
        + botoes_tabela("tecidos")
        + tabela(
            ["Material", "Largura por peça (m)", "Comprimento por peça (m)", "Área por peça (m²)", "Estoque disponível (m²)", "Caneleiras possíveis"],
            linhas_t,
            ["left", "right", "right", "right", "right", "right"],
            marcas=marcas,
        )
        + "<h2>Outros materiais</h2>"
        + botoes_tabela("outros")
        + tabela(
            ["Material", "Consumo por peça", "Estoque disponível", "Caneleiras possíveis"],
            linhas_o,
            ["left", "right", "right", "right"],
            marcas=marcas_o,
        )
        + "<h2>Converter metro linear em m²</h2>"
        + "<div class='dupla'>"
        + campo("Metros lineares do rolo", "conv_metros", est["conv_metros"], "Quanto tecido ainda há no rolo.")
        + campo("Largura do rolo (m)", "conv_largura", est["conv_largura"], "Exemplo: 1.40")
        + "</div>"
        + cards(
            [
                (
                    "Estoque em m²",
                    formato.medida(area_rolo) if area_rolo is not None else "—",
                    "Copie este número para a coluna Estoque disponível (m²).",
                )
            ]
        )
        + "<h2>Dar baixa da produção</h2>"
        + nota(
            f"Desconta {formato.inteiro(est['producao_dia'])} caneleiras do saldo, usando a área ou o consumo por peça de cada linha. "
            "Não clique duas vezes para a mesma produção. Se errar, corrija o saldo direto na tabela."
        )
        + "<div class='botoes'><button type='button' data-acao='baixa'>Descontar esta produção do estoque</button></div>"
    )


PAGINA_DE = {
    "Custos fixos": pagina_custos,
    "Mercado Livre": pagina_ml,
    "Shopee": pagina_shopee,
    "Painel": pagina_painel,
    "Estoque": pagina_estoque,
}


def miolo(est, avisos) -> str:
    links = []
    for nome in modelo.PAGINAS:
        atual = " class='atual'" if nome == est["pagina"] else ""
        links.append(f"<button type='button' data-acao='pagina' data-extra='{e(nome)}'{atual}>{e(nome)}</button>")
    conteudo = PAGINA_DE[est["pagina"]](est, avisos)
    return (
        "<div class='casca'>"
        "<div class='coluna'>"
        f"<nav><p class='marca'>Caneleiras</p><p class='miudo nav-sub'>Estoque, custos e preço de venda</p>{''.join(links)}</nav>"
        f"<aside class='resumo'>{lateral(est)}"
        "<p class='miudo'>Os números ficam neste navegador. Outra pessoa, em outro aparelho, não vê este painel.</p>"
        "<div class='botoes'>"
        "<button type='button' id='baixar'>Baixar cópia</button>"
        "<label class='arquivo'>Restaurar cópia<input id='restaurar' type='file' accept='application/json,.json'></label>"
        "</div></aside></div>"
        f"<main>{conteudo}</main></div>"
        f"<script type='application/json' id='dados'>{json_seguro(est)}</script>"
    )


ESTILO = """
:root { color-scheme: light; --tinta:#111111; --linha:#E6E6E6; --fundo:#FFFFFF; --marca:#C8102E; }
* { box-sizing: border-box; }
body { margin:0; background:var(--fundo); color:var(--tinta); font:16px/1.45 "Segoe UI", sans-serif; }
.faixa { display:flex; justify-content:space-between; gap:16px; padding:18px 22px; background:#fff; border-bottom:1px solid var(--linha); }
.faixa strong { display:block; color:var(--marca); }
.casca { display:grid; grid-template-columns: 260px minmax(0, 1fr); align-items:start; min-width:0; }
.coluna { position:sticky; top:0; align-self:start; max-height:100vh; overflow:auto; background:#fff; border-right:1px solid var(--linha); }
nav { display:flex; flex-direction:column; gap:6px; margin:0; padding:18px 18px 8px; }
.resumo { padding:8px 18px 18px; min-height:0; }
main { padding:22px; min-width:0; max-width:100%; }
button, .arquivo { font:inherit; color:var(--tinta); background:#fff; border:1px solid var(--linha); border-radius:8px; padding:10px 12px; min-height:44px; text-align:left; cursor:pointer; }
nav button.atual { background:#C8102E; color:#fff; border-color:#8E0B20; }
h1 { margin:0 0 12px; font-size:1.7rem; }
h2 { margin:22px 0 10px; font-size:1.15rem; }
.nota, .aviso { background:#fff; border:1px solid var(--linha); border-radius:10px; padding:12px 14px; }
.aviso { background:#FDECEA; border-color:#C8102E; margin-bottom:12px; }
.campo { display:flex; flex-direction:column; gap:4px; margin:12px 0; max-width:420px; }
.campo span { font-weight:600; }
input, select { font:inherit; color:var(--tinta); background:#fff; border:1px solid var(--linha); border-radius:8px; padding:8px; width:100%; }
input.largo { min-width: 180px; }
small, .miudo { color:#666; font-size:.85rem; }
.dupla { display:grid; grid-template-columns:1fr 1fr; gap:12px; }
.grade { display:grid; grid-template-columns:repeat(auto-fit, minmax(180px, 1fr)); gap:10px; margin-top:14px; }
.card { background:#fff; border:1px solid var(--linha); border-radius:10px; padding:12px; }
.card h3 { margin:0 0 6px; font-size:.95rem; }
.card strong { font-size:1.25rem; }
.card p { margin:6px 0 0; color:#666; font-size:.85rem; }
.rolagem { overflow:auto; background:#fff; border:1px solid var(--linha); border-radius:10px; max-width:100%; min-width:0; -webkit-overflow-scrolling:touch; }
.pista { display:none; margin:0; padding:8px 10px; }
table { width:100%; border-collapse:collapse; }
th, td { padding:8px; border-bottom:1px solid var(--linha); vertical-align:middle; }
th { text-align:left; font-size:.85rem; background:#111; color:#fff; }
td.num, th:nth-child(n+2) { text-align:right; }
tr.gargalo { background:#FDECEA; }
.botoes { display:flex; flex-wrap:wrap; gap:8px; margin:10px 0; }
.par { display:flex; justify-content:space-between; gap:8px; margin:8px 0; }
.arquivo input { display:none; }
.erro { margin:12px 22px; }
@media (max-width: 800px) {
  body { padding-bottom: env(safe-area-inset-bottom); }
  .faixa { flex-direction:column; gap:4px; padding:14px 16px; }
  .casca { display:flex; flex-direction:column; }
  .coluna { display:contents; min-height:0; border:0; background:transparent; }
  nav { position:sticky; top:0; z-index:2; flex-direction:row; width:100%; max-width:100%; min-width:0; overflow-x:auto; gap:8px; padding:8px; background:#fff; border-bottom:1px solid var(--linha); }
  nav .marca, nav .nav-sub { display:none; }
  nav button { flex:0 0 auto; white-space:nowrap; }
  main, .rolagem { min-width:0; max-width:100%; }
  main { padding:16px; }
  .resumo { order:2; background:#fff; border-top:1px solid var(--linha); padding:16px; }
  .dupla, .grade { grid-template-columns:1fr; }
  .campo { max-width:none; }
  input, select, button, .arquivo { font-size:16px; }
  table { min-width:36rem; }
  td input { min-width:7.5rem; }
  .pista { display:block; }
  h1 { font-size:1.45rem; scroll-margin-top:64px; }
}
"""

ROTEIRO = r"""
const CHAVE = "caneleiras-painel-v1";
function dados() {
  return JSON.parse(document.getElementById("dados").textContent);
}
function colocar(caminho, raiz, valor) {
  const partes = caminho.split(".");
  let alvo = raiz;
  for (let i = 0; i < partes.length - 1; i++) {
    const pedaco = partes[i];
    const indice = Number(pedaco);
    alvo = String(indice) === pedaco ? alvo[indice] : alvo[pedaco];
  }
  const fim = partes[partes.length - 1];
  alvo[fim] = valor;
}
function coletar() {
  const estado = dados();
  document.querySelectorAll("[data-c]").forEach((el) => colocar(el.dataset.c, estado, el.value));
  return estado;
}
let pedido = 0;
async function enviar(acao, extra, estado) {
  clearTimeout(espera);
  const meu = ++pedido;
  const corpo = estado || coletar();
  const resposta = await fetch("/calcular", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ estado: corpo, acao: acao || "salvar", extra: extra || "" })
  });
  if (meu !== pedido) return;
  if (!resposta.ok) throw new Error("resposta");
  const pacote = await resposta.json();
  if (meu !== pedido) return;
  document.getElementById("miolo").innerHTML = pacote.html;
  localStorage.setItem(CHAVE, JSON.stringify(pacote.estado));
  ligar();
  const atual = document.querySelector("nav button.atual");
  if (atual) atual.scrollIntoView({ inline: "center", block: "nearest" });
  if (acao === "pagina") {
    const titulo = document.querySelector("main h1");
    if (titulo) titulo.scrollIntoView({ block: "start" });
  }
}
let espera = 0;
function ligar() {
  document.querySelectorAll("[data-acao]").forEach((el) => {
    const evento = el.tagName === "SELECT" ? "change" : "click";
    el.addEventListener(evento, () => {
      enviar(el.dataset.acao, el.dataset.extra || "").catch(falha);
    });
  });
  document.querySelectorAll("input[data-c]").forEach((el) => {
    el.addEventListener("change", () => {
      clearTimeout(espera);
      espera = setTimeout(() => enviar("salvar").catch(falha), 250);
    });
  });
  const baixar = document.getElementById("baixar");
  if (baixar) baixar.addEventListener("click", () => {
    const blob = new Blob([JSON.stringify(coletar(), null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = "caneleiras.json";
    link.click();
    URL.revokeObjectURL(url);
  });
  const restaurar = document.getElementById("restaurar");
  if (restaurar) restaurar.addEventListener("change", () => {
    const arquivo = restaurar.files && restaurar.files[0];
    if (!arquivo) return;
    const leitor = new FileReader();
    leitor.onload = () => {
      try {
        enviar("salvar", "", JSON.parse(String(leitor.result))).catch(falha);
      } catch (erro) {
        falha();
      }
    };
    leitor.readAsText(arquivo);
  });
}
function falha() {
  const aviso = document.getElementById("falha");
  if (aviso) aviso.hidden = false;
}
document.addEventListener("DOMContentLoaded", () => {
  const guardado = localStorage.getItem(CHAVE);
  if (!guardado) {
    ligar();
    return;
  }
  try {
    enviar("salvar", "", JSON.parse(guardado)).catch(() => ligar());
  } catch (erro) {
    ligar();
  }
});
"""


def documento(est, avisos) -> str:
    return (
        "<!DOCTYPE html><html lang='pt-BR'><head><meta charset='utf-8'>"
        "<meta name='viewport' content='width=device-width, initial-scale=1, viewport-fit=cover'>"
        "<title>Caneleiras</title><style>"
        + ESTILO
        + "</style></head><body>"
        "<header class='faixa'><div><strong>Fábrica de caneleiras</strong>"
        "<span>Estoque, custos fixos e preço de cada canal</span></div>"
        "<div>Cada caneleira é uma perna: 50 cm × 45 cm</div></header>"
        "<p id='falha' class='erro aviso' hidden>Não consegui concluir esta conta. Confira os números e tente de novo.</p>"
        f"<div id='miolo'>{miolo(est, avisos)}</div><script>{ROTEIRO}</script></body></html>"
    )


def _escrita_permitida(request: Request) -> bool:
    # Navegadores atuais enviam Sec-Fetch-Site; aceita same-origin ou none.
    # Sem o cabeçalho, só segue se Origin existir e não for "null".
    site = request.headers.get("sec-fetch-site")
    if site is not None:
        return site in {"same-origin", "none"}
    origem = request.headers.get("origin")
    if not origem or origem.strip().lower() == "null":
        return False
    return True


async def inicio(request: Request):
    return PAGINA(documento(modelo.estado_inicial(), []))


async def calcular(request: Request):
    if not _escrita_permitida(request):
        return PlainTextResponse("Pedido recusado.", status_code=403)
    try:
        corpo = await request.body()
        if len(corpo) > 300_000:
            return PlainTextResponse("Não consegui ler estes números.", status_code=400)
        bruto = json.loads(corpo)
    except Exception:
        return PlainTextResponse("Não consegui ler estes números.", status_code=400)
    if not isinstance(bruto, dict):
        return PlainTextResponse("Não consegui ler estes números.", status_code=400)
    try:
        est = modelo.normalizar(bruto.get("estado"))
        avisos = modelo.aplicar(est, str(bruto.get("acao") or "salvar"), bruto.get("extra"))
        est = modelo.normalizar(est)
    except Exception:
        return PlainTextResponse("Não consegui concluir esta conta.", status_code=400)
    return JSONResponse({"html": miolo(est, avisos), "estado": est})


async def saude(request: Request):
    return PlainTextResponse("ok")


app = Starlette(
    routes=[
        Route("/", inicio),
        Route("/calcular", calcular, methods=["POST"]),
        Route("/saude", saude),
    ]
)
