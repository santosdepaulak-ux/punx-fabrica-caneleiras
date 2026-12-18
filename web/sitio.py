"""Painel em páginas normais, sem a conexão que o navegador publicado não abre."""

from __future__ import annotations

import html
import json

import calculos
import estado as modelo
import formato
import persistencia
import pdfrel
from pathlib import Path

from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import HTMLResponse, JSONResponse, PlainTextResponse, Response
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles

PAGINA = HTMLResponse
ASSETS = Path(__file__).resolve().parent / "assets"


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
    for item in itens:
        if len(item) == 4:
            titulo, valor, detalhe, icone = item
        else:
            titulo, valor, detalhe = item
            icone = "circle-dot"
        blocos.append(
            "<article class='card kpi'>"
            f"<div class='topo'><i data-lucide='{e(icone)}'></i><span>{e(titulo)}</span></div>"
            f"<strong>{e(valor)}</strong><p>{e(detalhe)}</p></article>"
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
        cabecalho_tela("Custos fixos", "Gastos mensais da fábrica.")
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
                ("Total de gastos fixos por mês", formato.moeda(total), "Soma dos valores preenchidos. Em branco entra como zero.", "wallet"),
                ("Gasto fixo por dia", formato.moeda(por_dia), f"Total do mês dividido por {formato.inteiro(dias)} dias.", "calendar"),
                (
                    "Quanto cada caneleira carrega de fixo",
                    formato.moeda(fixo_peca),
                    "Só entra quando a produção do dia, no Painel, for pelo menos 1.",
                    "calculator",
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
        cabecalho_tela("Mercado Livre", "Vendas e comissão do canal.")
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
                ("Total de itens vendidos", formato.inteiro(totais["itens"]), "Soma das quantidades com preço preenchido.", "package"),
                ("Total faturado", formato.moeda(totais["faturamento"]), "Quantidade × preço de cada linha.", "banknote"),
                ("Total em comissões", formato.moeda(totais["comissao"]), f"Faturamento × {formato.percentual(comissao)}.", "percent"),
                (
                    "Líquido depois da comissão",
                    formato.moeda(totais["liquido"]),
                    "O que sobra do faturamento depois da comissão do Mercado Livre. Ainda não desconta o custo de produção.",
                    "circle-dollar-sign",
                ),
                ("Ticket médio", formato.moeda(totais["ticket"]), "Faturamento total dividido pelos itens. Fica em branco se não houver itens.", "tag"),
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
        cabecalho_tela("Shopee", "Vendas, % e taxa fixa por faixa.")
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
                ("Total de itens vendidos", formato.inteiro(totais["itens"]), "Soma das quantidades com preço preenchido.", "package"),
                ("Total faturado", formato.moeda(totais["faturamento"]), "Quantidade × preço de cada linha.", "banknote"),
                (
                    "Total em comissões",
                    formato.moeda(totais["comissao"]),
                    "Comissão variável (faturamento × %) mais a taxa fixa × quantidade.",
                    "percent",
                ),
                (
                    "Líquido depois da comissão",
                    formato.moeda(totais["liquido"]),
                    "Faturamento menos a comissão total. Ainda não desconta o custo de produção.",
                    "circle-dollar-sign",
                ),
                ("Ticket médio", formato.moeda(totais["ticket"]), "Faturamento total dividido pelos itens.", "tag"),
            ]
        )
    )


def card_preco(titulo, preco, lucro, comissao, mensagem, detalhe, icone="tag") -> str:
    if mensagem:
        corpo = f"<p>{e(mensagem)}</p>"
    else:
        corpo = (
            f"<strong>{e(formato.moeda(preco))}</strong>"
            f"<p>Lucro na peça: {e(formato.moeda(lucro))}</p>"
            f"<p>Comissão na peça: {e(formato.moeda(comissao))}</p>"
        )
    return (
        f"<article class='card kpi preco'><div class='topo'><i data-lucide='{e(icone)}'></i>"
        f"<span>{e(titulo)}</span></div>{corpo}<p>{e(detalhe)}</p></article>"
    )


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
        cabecalho_tela("Produção e preço", "Custo do dia e preço sugerido.")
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
                ("Gastos fixos por mês", valor(custos["fixo_mes"]), "Soma da tela Custos fixos.", "wallet"),
                ("Gasto fixo por dia", valor(custos["fixo_dia"]), f"Fixo do mês dividido por {formato.inteiro(est['dias_mes'])} dias.", "calendar"),
                ("Custo de materiais por dia", valor(custos["materiais_dia"]), "Soma de consumo × custo unitário.", "layers"),
                ("Custo total por dia", valor(custos["total_dia"]), "Gasto fixo do dia + materiais do dia.", "calculator"),
                ("Custo total por mês", valor(custos["total_mes"]), "Custo total do dia × dias do rateio.", "chart-column"),
                ("Custo de materiais por caneleira", valor(custos["material_peca"]), "Materiais do dia divididos pela produção.", "scissors"),
                ("Custo fixo rateado por caneleira", valor(custos["fixo_peca"]), "Gasto fixo do dia dividido pela produção.", "split"),
                ("Custo total de produção por caneleira", valor(custos["total_peca"]), "Custo fixo da peça + material da peça.", "badge-dollar-sign"),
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
            "store",
        )
        + card_preco(
            "Shopee",
            shopee[0],
            shopee[1],
            shopee[2],
            shopee[3],
            f"Preço = (custo + taxa fixa) ÷ (1 − margem − comissão). Comissão aproximada = preço × {formato.percentual(est['comissao_shopee'])} + {formato.moeda(est['taxa_fixa_shopee'])}.",
            "shopping-bag",
        )
        + card_preco(
            "Venda direta",
            direta[0],
            direta[1],
            direta[2],
            direta[3],
            "Sem comissão. Preço = custo da caneleira ÷ (1 − margem).",
            "hand-coins",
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
        cabecalho_tela("Estoque", "Quanto ainda dá para produzir.")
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
                    "ruler",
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



def pagina_gestao(est, avisos) -> str:
    custos = modelo.custos(est)
    caps = modelo.capacidades(est)
    menor, nomes = calculos.gargalo([(n, p) for n, p, _ in caps])
    alertas = []
    for nome, pecas, _ in caps:
        if pecas is not None and pecas <= 2:
            alertas.append(f"Estoque baixo: {e(nome)} ({e(formato.inteiro(pecas))} peç.)")
    if float(est.get("margem") or 0) + float(est.get("comissao_ml") or 0) >= 100:
        alertas.append("Margem + comissão do Mercado Livre está em 100% ou mais.")
    if float(est.get("margem") or 0) + float(est.get("comissao_shopee") or 0) >= 100:
        alertas.append("Margem + comissão da Shopee está em 100% ou mais.")
    if not est.get("producao_dia"):
        alertas.append("Informe a produção do dia no Painel para fechar o custo por peça.")
    lista_alerta = (
        "<ul class='lista-alerta'>" + "".join(f"<li><i data-lucide='triangle-alert'></i> {a}</li>" for a in alertas) + "</ul>"
        if alertas
        else "<p class='ok-linha'><i data-lucide='check-circle-2'></i> Nenhum alerta agora.</p>"
    )
    return (
        cabecalho_tela("Gestão do dia", "Visão rápida do que importa agora.")
        + notas(avisos)
        + cards(
            [
                ("Custo / caneleira", formato.moeda(custos["total_peca"]), "Fixo do dia + materiais ÷ produção.", "calculator"),
                ("Produção hoje", formato.inteiro(est.get("producao_dia")), "Lançada no Painel.", "factory"),
                ("Ainda possíveis", formato.inteiro(menor) if menor is not None else "—", calculos.juntar_nomes(nomes) or "Complete o estoque.", "package"),
                ("Fixo do mês", formato.moeda(custos["fixo_mes"]), "Soma dos custos fixos.", "wallet"),
            ]
        )
        + "<div class='painel-duplo'>"
        + "<section class='bloco'>"
        + "<h2>Alertas</h2>"
        + lista_alerta
        + "</section>"
        + "<section class='bloco'>"
        + "<h2>Atalhos</h2>"
        + "<div class='atalhos'>"
        + "<button type='button' data-acao='pagina' data-extra='Painel'><i data-lucide='layout-dashboard'></i> Lançar produção</button>"
        + "<button type='button' data-acao='pagina' data-extra='Estoque'><i data-lucide='package'></i> Atualizar estoque</button>"
        + "<button type='button' data-acao='pagina' data-extra='Custos fixos'><i data-lucide='wallet'></i> Custos fixos</button>"
        + "<button type='button' id='btn-pdf-atalho'><i data-lucide='file-down'></i> Baixar PDF desta visão</button>"
        + "</div>"
        + "<p class='miudo'>Dica: use o botão vermelho <strong>Baixar PDF</strong> no topo de qualquer tela.</p>"
        + "</section></div>"
    )


def cabecalho_tela(titulo: str, sub: str = "") -> str:
    sub_html = f"<p class='miudo subtela'>{e(sub)}</p>" if sub else ""
    return (
        "<div class='topo-tela'>"
        f"<div><h1>{e(titulo)}</h1>{sub_html}</div>"
        "<button type='button' class='btn-pdf' id='btn-pdf'>"
        "<i data-lucide='file-down'></i> Baixar PDF</button>"
        "</div>"
    )



PAGINA_DE = {
    "Gestão": pagina_gestao,
    "Custos fixos": pagina_custos,
    "Mercado Livre": pagina_ml,
    "Shopee": pagina_shopee,
    "Painel": pagina_painel,
    "Estoque": pagina_estoque,
}


ICONES_MENU = {
    "Gestão": "gauge",
    "Custos fixos": "wallet",
    "Mercado Livre": "store",
    "Shopee": "shopping-bag",
    "Painel": "layout-dashboard",
    "Estoque": "package",
}


def miolo(est, avisos) -> str:
    links = []
    for nome in modelo.PAGINAS:
        atual = " class='atual'" if nome == est["pagina"] else ""
        icone = ICONES_MENU.get(nome, "circle")
        links.append(
            f"<button type='button' data-acao='pagina' data-extra='{e(nome)}'{atual}>"
            f"<i data-lucide='{e(icone)}'></i><span>{e(nome)}</span></button>"
        )
    conteudo = PAGINA_DE[est["pagina"]](est, avisos)
    return (
        "<div class='casca entra'>"
        "<div class='coluna'>"
        "<nav>"
        "<div class='marca-bloco'>"
        "<img class='logo-nav' src='/assets/logo.jpg' alt='PUNX FIGHT'>"
        "<p class='marca'>PUNX FIGHT</p>"
        "<p class='miudo nav-sub'>Caneleiras · estoque, custos e preço</p>"
        "</div>"
        f"{''.join(links)}"
        "<button type='button' id='sair' class='sair'>"
        "<i data-lucide='log-out'></i><span>Sair</span></button>"
        "<p class='miudo rodape-user' id='quem-esta'></p>"
        "</nav>"
        f"<aside class='resumo'>{lateral(est)}"
        "<p class='miudo'>Os números ficam no servidor. Quem abrir o mesmo site vê e grava os mesmos valores.</p>"
        "<div class='botoes'>"
        "<button type='button' id='baixar'><i data-lucide='download'></i> Baixar cópia</button>"
        "<label class='arquivo'><i data-lucide='upload'></i> Restaurar cópia"
        "<input id='restaurar' type='file' accept='application/json,.json'></label>"
        "</div></aside></div>"
        f"<main class='entra'>{conteudo}</main></div>"
        f"<script type='application/json' id='dados'>{json_seguro(est)}</script>"
    )


ESTILO = """
:root {
  color-scheme: light;
  --tinta:#111111; --linha:#E6E6E6; --fundo:#FFFFFF; --marca:#C8102E;
  --marca-escura:#8E0B20; --marca-clara:#FDECEA; --secundario:#6B6B6B; --sidebar:#111111;
}
* { box-sizing: border-box; }
@keyframes entra { from { opacity:0; transform:translateY(8px); } to { opacity:1; transform:none; } }
@keyframes sobe { from { opacity:0; transform:translateY(16px) scale(.98); } to { opacity:1; transform:none; } }
body {
  margin:0; background:
    radial-gradient(1200px 500px at 10% -10%, rgba(200,16,46,.08), transparent 55%),
    radial-gradient(900px 400px at 100% 0%, rgba(17,17,17,.06), transparent 50%),
    var(--fundo);
  color:var(--tinta); font:16px/1.45 "Segoe UI", system-ui, sans-serif;
}
.entra { animation: entra .22s ease; }
.faixa {
  display:flex; justify-content:space-between; align-items:center; gap:16px;
  padding:14px 22px; background:#111; color:#fff; border-bottom:3px solid var(--marca);
}
.faixa-marca { display:flex; align-items:center; gap:14px; min-width:0; }
.faixa img { height:52px; width:auto; display:block; border-radius:8px; background:#000; }
.faixa strong { display:block; color:#fff; letter-spacing:.04em; }
.faixa span, .faixa .lado { color:#cfcfcf; font-size:.92rem; }
.casca { display:grid; grid-template-columns: 272px minmax(0, 1fr); align-items:start; min-width:0; }
.coluna { position:sticky; top:0; align-self:start; max-height:100vh; overflow:auto; background:var(--sidebar); color:#fff; }
nav { display:flex; flex-direction:column; gap:6px; margin:0; padding:18px 14px 12px; }
.marca-bloco { padding:0 6px 12px; border-bottom:1px solid #2a2a2a; margin-bottom:8px; }
.logo-nav { width:100%; max-height:160px; object-fit:contain; object-position:center top; background:#000; border-radius:10px; display:block; margin-bottom:10px; }
.marca { margin:0; font-weight:700; letter-spacing:.06em; color:#fff; }
.nav-sub, .rodape-user { color:#9a9a9a !important; }
nav button, .arquivo, .botoes > button {
  display:flex; align-items:center; gap:10px; width:100%; font:inherit; color:#fff; background:#1a1a1a;
  border:1px solid #2a2a2a; border-radius:11px; padding:11px 12px; min-height:44px; text-align:left; cursor:pointer;
  transition: transform .18s ease, box-shadow .18s ease, background .18s ease, border-color .18s ease;
}
nav button svg, .arquivo svg, .botoes > button svg, .topo svg { width:18px; height:18px; flex:0 0 auto; }
nav button:hover, .arquivo:hover, .botoes > button:hover {
  transform: translateY(-1px); box-shadow: 0 8px 18px rgba(0,0,0,.28); border-color:var(--marca);
}
nav button.atual {
  background:var(--marca); border-color:var(--marca-escura);
  box-shadow: inset 3px 0 0 #fff, 0 8px 18px rgba(200,16,46,.28);
}
nav button.sair { margin-top:10px; background:#000; }
.resumo { padding:8px 18px 18px; min-height:0; color:#fff; border-top:1px solid #2a2a2a; }
.resumo h2, .resumo strong, .resumo .par { color:#fff; }
.resumo .miudo { color:#9a9a9a; }
main { padding:22px; min-width:0; max-width:100%; }
main button, main .arquivo {
  color:var(--tinta); background:#fff; border:1px solid var(--linha); width:auto;
}
main button:hover, main .arquivo:hover { box-shadow: 0 8px 18px rgba(17,17,17,.12); border-color:var(--marca); color:var(--tinta); }
h1 { margin:0 0 12px; font-size:1.7rem; letter-spacing:-.02em; }
h2 { margin:22px 0 10px; font-size:1.15rem; }
.nota, .aviso {
  background:#fff; border:1px solid var(--linha); border-radius:12px; padding:12px 14px;
  box-shadow: 0 8px 24px rgba(17,17,17,.04);
}
.aviso { background:var(--marca-clara); border-color:var(--marca); margin-bottom:12px; }
.campo { display:flex; flex-direction:column; gap:4px; margin:12px 0; max-width:420px; }
.campo span { font-weight:600; }
input, select {
  font:inherit; color:var(--tinta); background:#fff; border:1px solid var(--linha);
  border-radius:10px; padding:10px 12px; width:100%; transition: border-color .18s ease, box-shadow .18s ease;
}
input:focus, select:focus { outline:none; border-color:var(--marca); box-shadow:0 0 0 3px rgba(200,16,46,.12); }
input.largo { min-width: 180px; }
small, .miudo { color:var(--secundario); font-size:.85rem; }
.dupla { display:grid; grid-template-columns:1fr 1fr; gap:12px; }
.grade { display:grid; grid-template-columns:repeat(auto-fit, minmax(180px, 1fr)); gap:12px; margin-top:14px; }
.card {
  background:#fff; border:1px solid var(--linha); border-radius:12px; padding:14px;
  box-shadow: 0 10px 24px rgba(17,17,17,.05); transition: transform .18s ease, box-shadow .18s ease;
}
.kpi:hover { transform: translateY(-2px); box-shadow: 0 14px 28px rgba(17,17,17,.08); }
.kpi .topo { display:flex; align-items:center; gap:8px; color:var(--marca); font-weight:600; font-size:.92rem; margin-bottom:6px; }
.card h3 { margin:0 0 6px; font-size:.95rem; }
.card strong { display:block; font-size:1.45rem; line-height:1.15; color:#111; }
.card p { margin:6px 0 0; color:var(--secundario); font-size:.85rem; }
.rolagem { overflow:auto; background:#fff; border:1px solid var(--linha); border-radius:12px; max-width:100%; min-width:0; -webkit-overflow-scrolling:touch; }
.pista { display:none; margin:0; padding:8px 10px; }
table { width:100%; border-collapse:collapse; }
th, td { padding:8px; border-bottom:1px solid var(--linha); vertical-align:middle; }
th { text-align:left; font-size:.85rem; background:#111; color:#fff; }
td.num, th:nth-child(n+2) { text-align:right; }
tr.gargalo { background:var(--marca-clara); }
.botoes { display:flex; flex-wrap:wrap; gap:8px; margin:10px 0; }
.par { display:flex; justify-content:space-between; gap:8px; margin:8px 0; }
.arquivo input { display:none; }
.erro { margin:12px 22px; }
#porta { min-height: 70vh; }
.login-fundo {
  min-height: calc(100vh - 84px); display:grid; place-items:center; padding:24px 16px;
  animation: entra .25s ease;
}
.login-card {
  width:min(420px, 100%); background:#fff; border:1px solid #111; border-radius:14px;
  padding:28px 24px 22px; box-shadow: 0 18px 40px rgba(17,17,17,.12); animation: sobe .28s ease;
}
.login-card img { display:block; width:min(220px, 70%); margin:0 auto 14px; border-radius:10px; background:#000; }
.login-card h1 { text-align:center; font-size:1.45rem; margin:0 0 6px; }
.login-card .subtitulo { text-align:center; color:var(--secundario); margin:0 0 18px; }
.login-card .campo-ico { position:relative; }
.login-card .campo-ico svg {
  position:absolute; left:12px; top:50%; transform:translateY(-50%); width:18px; height:18px; color:var(--marca);
}
.login-card .campo-ico input { padding-left:40px; }
.btn-entrar {
  width:100%; margin-top:8px; background:var(--marca) !important; color:#fff !important;
  border-color:var(--marca-escura) !important; justify-content:center; font-weight:700;
}
.login-card .msg { color:var(--marca); min-height:1.2em; margin:8px 0 0; font-size:.92rem; }
.login-card .rodape { text-align:center; margin-top:16px; color:var(--secundario); font-size:.85rem; }

.topo-tela { display:flex; justify-content:space-between; align-items:flex-start; gap:12px; margin-bottom:8px; flex-wrap:wrap; }
.topo-tela h1 { margin:0; }
.subtela { margin:4px 0 0; }
.btn-pdf, #btn-pdf-atalho {
  background:var(--marca) !important; color:#fff !important; border-color:var(--marca-escura) !important;
  font-weight:700; width:auto !important; justify-content:center;
}
.painel-duplo { display:grid; grid-template-columns:1.1fr .9fr; gap:14px; margin-top:16px; }
.bloco { background:#fff; border:1px solid var(--linha); border-radius:12px; padding:14px; box-shadow:0 10px 24px rgba(17,17,17,.05); }
.lista-alerta { list-style:none; margin:0; padding:0; display:grid; gap:8px; }
.lista-alerta li { display:flex; gap:8px; align-items:flex-start; background:var(--marca-clara); border:1px solid var(--marca); border-radius:10px; padding:10px 12px; }
.ok-linha { display:flex; gap:8px; align-items:center; color:#111; }
.atalhos { display:grid; gap:8px; }
.atalhos button { width:100%; justify-content:flex-start; }

@media (max-width: 800px) {
  body { padding-bottom: env(safe-area-inset-bottom); }
  .faixa { flex-direction:column; align-items:flex-start; gap:8px; padding:12px 14px; }
  .faixa img { height:44px; }
  .casca { display:flex; flex-direction:column; }
  .coluna { display:contents; min-height:0; border:0; background:transparent; }
  nav {
    position:sticky; top:0; z-index:2; flex-direction:row; width:100%; max-width:100%; min-width:0;
    overflow-x:auto; gap:8px; padding:8px; background:#111; border-bottom:1px solid #2a2a2a;
  }
  .marca-bloco, .rodape-user, nav .sair span { display:none; }
  nav button { flex:0 0 auto; white-space:nowrap; width:auto; }
  nav button.sair { margin-top:0; }
  main, .rolagem { min-width:0; max-width:100%; }
  main { padding:16px; }
  .resumo { order:2; background:#111; border-top:1px solid #2a2a2a; padding:16px; }
  .dupla, .grade { grid-template-columns:1fr; }
  .campo { max-width:none; }
  input, select, button, .arquivo { font-size:16px; }
  table { min-width:36rem; }
  td input { min-width:7.5rem; }
  .pista { display:block; }
  h1 { font-size:1.45rem; scroll-margin-top:64px; }
  .painel-duplo { grid-template-columns:1fr; }
}
"""


ROTEIRO = r"""
function icones() {
  if (window.lucide && lucide.createIcons) lucide.createIcons();
}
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
async function api(url, corpo) {
  const op = {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    credentials: "same-origin",
    body: JSON.stringify(corpo || {})
  };
  const resposta = await fetch(url, op);
  let pacote = null;
  try { pacote = await resposta.json(); } catch (e) { pacote = null; }
  return { ok: resposta.ok, status: resposta.status, pacote };
}
function telaLogin(modoCriar) {
  const titulo = modoCriar ? "Criar administrador" : "Entrar";
  const sub = modoCriar
    ? "Primeiro acesso neste servidor. Escolha usuário e senha do administrador."
    : "Estoque, custos e preço das caneleiras PUNX FIGHT.";
  const extra = modoCriar
    ? `<label class="campo"><span>Nome</span><div class="campo-ico"><i data-lucide="badge-check"></i>
       <input id="login-nome" autocomplete="name" placeholder="Seu nome"></div></label>`
    : "";
  return `<div class="login-fundo"><div class="login-card">
    <img src="/assets/logo.jpg" alt="PUNX FIGHT">
    <h1>${titulo}</h1>
    <p class="subtitulo">${sub}</p>
    ${extra}
    <label class="campo"><span>Usuário</span><div class="campo-ico"><i data-lucide="user"></i>
      <input id="login-user" autocomplete="username" placeholder="usuario"></div></label>
    <label class="campo"><span>Senha</span><div class="campo-ico"><i data-lucide="lock"></i>
      <input id="login-pass" type="password" autocomplete="${modoCriar ? "new-password" : "current-password"}" placeholder="••••"></div></label>
    <button type="button" class="btn-entrar" id="btn-entrar"><i data-lucide="log-in"></i> ${modoCriar ? "Criar e entrar" : "Entrar"}</button>
    <p class="msg" id="login-msg"></p>
    <p class="rodape">PUNX FIGHT · caneleiras · dados no servidor</p>
  </div></div>`;
}
let contaAtual = null;
async function aoEntrar(modoCriar) {
  const msg = document.getElementById("login-msg");
  const login = (document.getElementById("login-user").value || "").trim().toLowerCase();
  const senha = document.getElementById("login-pass").value || "";
  const nome = (document.getElementById("login-nome")?.value || "").trim() || login;
  if (!login || senha.length < 6) {
    msg.textContent = "Informe usuário e senha com pelo menos 6 caracteres.";
    return;
  }
  const url = modoCriar ? "/auth/setup" : "/auth/login";
  const { ok, pacote } = await api(url, { login, senha, nome });
  if (!ok) {
    msg.textContent = (pacote && pacote.erro) || "Não consegui entrar.";
    return;
  }
  contaAtual = pacote.usuario;
  await abrirPainel();
}
async function mostrarLogin() {
  const porta = document.getElementById("porta");
  const { ok, pacote } = await api("/auth/status", {});
  const criar = ok && pacote && pacote.precisa_setup;
  porta.innerHTML = telaLogin(!!criar);
  icones();
  document.getElementById("btn-entrar").addEventListener("click", () => {
    aoEntrar(!!criar).catch(() => {
      document.getElementById("login-msg").textContent = "Não consegui entrar. Tente de novo.";
    });
  });
  document.getElementById("login-pass").addEventListener("keydown", (ev) => {
    if (ev.key === "Enter") document.getElementById("btn-entrar").click();
  });
}
async function abrirPainel() {
  const falha = document.getElementById("falha");
  if (falha) falha.hidden = true;
  await enviar("salvar", "", null, true);
}

async function baixarPdf() {
  const resposta = await fetch("/pdf", {
    method: "POST",
    credentials: "same-origin",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ estado: coletar() })
  });
  if (resposta.status === 401) { contaAtual = null; await mostrarLogin(); return; }
  if (!resposta.ok) throw new Error("pdf");
  const blob = await resposta.blob();
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  const disp = resposta.headers.get("Content-Disposition") || "";
  const m = /filename=\"?([^\";]+)\"?/.exec(disp);
  link.href = url;
  link.download = m ? m[1] : "relatorio-punx.pdf";
  link.click();
  URL.revokeObjectURL(url);
}

let pedido = 0;
async function enviar(acao, extra, estado, forcarServidor) {
  clearTimeout(espera);
  const meu = ++pedido;
  let corpo = estado;
  if (!forcarServidor) corpo = estado || coletar();
  const resposta = await fetch("/calcular", {
    method: "POST",
    credentials: "same-origin",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      estado: forcarServidor ? null : corpo,
      usar_servidor: !!forcarServidor,
      acao: acao || "salvar",
      extra: extra || ""
    })
  });
  if (meu !== pedido) return;
  if (resposta.status === 401) {
    contaAtual = null;
    await mostrarLogin();
    return;
  }
  if (!resposta.ok) throw new Error("resposta");
  const pacote = await resposta.json();
  if (meu !== pedido) return;
  if (pacote.usuario) contaAtual = pacote.usuario;
  document.getElementById("porta").innerHTML = pacote.html;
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
  icones();

  const pdfBtn = document.getElementById("btn-pdf");
  if (pdfBtn) pdfBtn.addEventListener("click", () => baixarPdf().catch(falha));
  const pdfAtalho = document.getElementById("btn-pdf-atalho");
  if (pdfAtalho) pdfAtalho.addEventListener("click", () => baixarPdf().catch(falha));

  const quem = contaAtual;
  const elQuem = document.getElementById("quem-esta");
  if (elQuem && quem) elQuem.textContent = `${quem.nome} · ${quem.perfil}`;
  const sair = document.getElementById("sair");
  if (sair) sair.addEventListener("click", async () => {
    await api("/auth/logout", {});
    contaAtual = null;
    await mostrarLogin();
  });
  if (quem && quem.perfil !== "admin") {
    document.querySelectorAll(
      'input[data-c="comissao_ml"], input[data-c="comissao_shopee"], input[data-c="taxa_fixa_shopee"], input[data-c="dias_mes"], select[data-acao="faixa_shopee"]'
    ).forEach((el) => { el.disabled = true; });
    document.querySelectorAll('input[data-c^="custos."]').forEach((el) => { el.disabled = true; });
  } else if (quem && quem.perfil === "admin") {
    const resumo = document.querySelector("aside.resumo");
    if (resumo && !document.getElementById("box-usuarios")) {
      const box = document.createElement("div");
      box.id = "box-usuarios";
      box.innerHTML = `<h2>Usuários</h2>
        <p class="miudo">Operador lança números; só admin muda taxas e custos fixos.</p>
        <label class="campo"><span>Nome</span><input id="novo-nome"></label>
        <label class="campo"><span>Login</span><input id="novo-login"></label>
        <label class="campo"><span>Senha</span><input id="novo-senha" type="password"></label>
        <button type="button" id="btn-novo-op"><i data-lucide="user-plus"></i> Adicionar operador</button>
        <p class="miudo" id="msg-op"></p>`;
      resumo.appendChild(box);
      icones();
      document.getElementById("btn-novo-op").addEventListener("click", async () => {
        const msg = document.getElementById("msg-op");
        const nome = (document.getElementById("novo-nome").value || "").trim();
        const login = (document.getElementById("novo-login").value || "").trim().toLowerCase();
        const senha = document.getElementById("novo-senha").value || "";
        const { ok, pacote } = await api("/auth/usuarios", { nome, login, senha, perfil: "operador" });
        msg.textContent = ok ? "Operador criado no servidor." : ((pacote && pacote.erro) || "Não criou.");
        if (ok) {
          document.getElementById("novo-nome").value = "";
          document.getElementById("novo-login").value = "";
          document.getElementById("novo-senha").value = "";
        }
      });
    }
  }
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
document.addEventListener("DOMContentLoaded", async () => {
  icones();
  const { ok, pacote } = await api("/auth/me", {});
  if (ok && pacote && pacote.usuario) {
    contaAtual = pacote.usuario;
    await abrirPainel().catch(() => mostrarLogin());
  } else {
    await mostrarLogin();
  }
});
"""


def documento() -> str:
    # Sem números do painel: o estado só sai do servidor depois do login (/calcular).
    return (
        "<!DOCTYPE html><html lang='pt-BR'><head><meta charset='utf-8'>"
        "<meta name='viewport' content='width=device-width, initial-scale=1, viewport-fit=cover'>"
        "<title>PUNX FIGHT · Caneleiras</title>"
        "<script src='/assets/lucide.min.js' "
        "integrity='sha384-hJnF5AwidE18GSWTAGHv3ByzzvfNZ1Tcx5y1UUV3WkauuMCEzBJBMSwSt/PUPXnM' "
        "crossorigin='anonymous'></script>"
        "<style>"
        + ESTILO
        + "</style></head><body>"
        "<header class='faixa'>"
        "<div class='faixa-marca'>"
        "<img src='/assets/logo.jpg' alt='PUNX FIGHT'>"
        "<div><strong>PUNX FIGHT</strong>"
        "<span>Caneleiras · estoque, custos e preço</span></div></div>"
        "<div class='lado'>1 caneleira = 1 perna 50 cm × 45 cm · 1 par = 2 pernas</div>"
        "</header>"
        "<p id='falha' class='erro aviso' hidden>Não consegui concluir esta conta. Confira os números e tente de novo.</p>"
        "<div id='porta'></div>"
        f"<script>{ROTEIRO}</script></body></html>"
    )


COOKIE = "fabrica_sessao"


def _escrita_permitida(request: Request) -> bool:
    # Só aceita pedidos do próprio site (navegadores enviam Sec-Fetch-Site).
    site = request.headers.get("sec-fetch-site")
    return site in {"same-origin", "none"}


def _usuario(request: Request):
    return persistencia.usuario_da_sessao(request.cookies.get(COOKIE))


def _cookie_args(token: str) -> dict:
    return {
        "key": COOKIE,
        "value": token,
        "httponly": True,
        "samesite": "lax",
        "secure": persistencia.cookie_seguro(),
        "max_age": persistencia.SESSAO_HORAS * 3600,
        "path": "/",
    }


async def _ler_json(request: Request):
    corpo = await request.body()
    if len(corpo) > 300_000:
        return None, PlainTextResponse("Não consegui ler estes números.", status_code=400)
    try:
        bruto = json.loads(corpo or b"{}")
    except Exception:
        return None, PlainTextResponse("Não consegui ler estes números.", status_code=400)
    if not isinstance(bruto, dict):
        return None, PlainTextResponse("Não consegui ler estes números.", status_code=400)
    return bruto, None


async def inicio(request: Request):
    try:
        persistencia.iniciar()
    except OSError:
        # Disco indisponível: ainda mostra a casca e o login; gravações falharão com aviso.
        pass
    return PAGINA(documento())


async def auth_status(request: Request):
    if not _escrita_permitida(request):
        return PlainTextResponse("Pedido recusado.", status_code=403)
    persistencia.iniciar()
    return JSONResponse({"precisa_setup": not persistencia.tem_usuarios()})


async def auth_me(request: Request):
    if not _escrita_permitida(request):
        return PlainTextResponse("Pedido recusado.", status_code=403)
    persistencia.iniciar()
    user = _usuario(request)
    if not user:
        return JSONResponse({"usuario": None}, status_code=401)
    return JSONResponse({"usuario": user})


async def auth_setup(request: Request):
    if not _escrita_permitida(request):
        return PlainTextResponse("Pedido recusado.", status_code=403)
    persistencia.iniciar()
    bruto, erro = await _ler_json(request)
    if erro:
        return erro
    msg = persistencia.criar_admin(bruto.get("login"), bruto.get("nome"), bruto.get("senha"))
    if msg:
        return JSONResponse({"erro": msg}, status_code=400)
    user, _ = persistencia.autenticar(bruto.get("login"), bruto.get("senha"))
    token = persistencia.abrir_sessao(user["login"])
    resp = JSONResponse({"usuario": user})
    resp.set_cookie(**_cookie_args(token))
    return resp


async def auth_login(request: Request):
    if not _escrita_permitida(request):
        return PlainTextResponse("Pedido recusado.", status_code=403)
    persistencia.iniciar()
    bruto, erro = await _ler_json(request)
    if erro:
        return erro
    user, msg = persistencia.autenticar(bruto.get("login"), bruto.get("senha"))
    if msg:
        return JSONResponse({"erro": msg}, status_code=401)
    token = persistencia.abrir_sessao(user["login"])
    resp = JSONResponse({"usuario": user})
    resp.set_cookie(**_cookie_args(token))
    return resp


async def auth_logout(request: Request):
    if not _escrita_permitida(request):
        return PlainTextResponse("Pedido recusado.", status_code=403)
    persistencia.fechar_sessao(request.cookies.get(COOKIE))
    resp = JSONResponse({"ok": True})
    resp.delete_cookie(COOKIE, path="/")
    return resp


async def auth_usuarios(request: Request):
    if not _escrita_permitida(request):
        return PlainTextResponse("Pedido recusado.", status_code=403)
    user = _usuario(request)
    if not user:
        return JSONResponse({"erro": "Faça login."}, status_code=401)
    if user["perfil"] != "admin":
        return JSONResponse({"erro": "Só o administrador cria usuários."}, status_code=403)
    bruto, erro = await _ler_json(request)
    if erro:
        return erro
    msg = persistencia.criar_operador(bruto.get("login"), bruto.get("nome"), bruto.get("senha"))
    if msg:
        return JSONResponse({"erro": msg}, status_code=400)
    return JSONResponse({"ok": True})


def _aplicar_papel(est: dict, user: dict, atual: dict) -> dict:
    if user["perfil"] == "admin":
        return est
    # Operador não altera taxas nem custos fixos.
    for chave in ("comissao_ml", "comissao_shopee", "taxa_fixa_shopee", "faixa_shopee", "dias_mes", "custos"):
        est[chave] = atual[chave]
    return est


async def calcular(request: Request):
    if not _escrita_permitida(request):
        return PlainTextResponse("Pedido recusado.", status_code=403)
    user = _usuario(request)
    if not user:
        return JSONResponse({"erro": "Faça login."}, status_code=401)
    bruto, erro = await _ler_json(request)
    if erro:
        return erro
    try:
        atual = persistencia.ler_estado()
        if bruto.get("usar_servidor"):
            est = atual
        else:
            est = modelo.normalizar(bruto.get("estado"))
            est = _aplicar_papel(est, user, atual)
        if user["perfil"] != "admin" and str(bruto.get("acao") or "") in {"limpar"} and str(bruto.get("extra") or "") == "custos":
            est = atual
        avisos = modelo.aplicar(est, str(bruto.get("acao") or "salvar"), bruto.get("extra"))
        est = modelo.normalizar(est)
        est = _aplicar_papel(est, user, atual if user["perfil"] != "admin" else est)
        persistencia.salvar_estado(est)
    except Exception:
        return PlainTextResponse("Não consegui concluir esta conta.", status_code=400)
    return JSONResponse({"html": miolo(est, avisos), "estado": est, "usuario": user})



async def gerar_pdf(request: Request):
    if not _escrita_permitida(request):
        return PlainTextResponse("Pedido recusado.", status_code=403)
    user = _usuario(request)
    if not user:
        return JSONResponse({"erro": "Faça login."}, status_code=401)
    bruto, erro = await _ler_json(request)
    if erro:
        return erro
    try:
        atual = persistencia.ler_estado()
        if bruto.get("estado") is not None:
            est = modelo.normalizar(bruto.get("estado"))
            est = _aplicar_papel(est, user, atual)
        else:
            est = atual
        conteudo = pdfrel.montar(est, user.get("nome") or user.get("login") or "usuário")
    except Exception:
        return PlainTextResponse("Não consegui gerar o PDF.", status_code=400)
    nome = f"punx-{(est.get('pagina') or 'painel').lower().replace(' ', '-')}.pdf"
    return Response(
        conteudo,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{nome}"'},
    )


async def saude(request: Request):
    return PlainTextResponse("ok")


# Não inicia o SQLite na importação: em alguns hosts o disco do app é só leitura.
# A pasta gravável (ou /tmp) é escolhida na primeira requisição.

app = Starlette(
    routes=[
        Route("/", inicio),
        Route("/calcular", calcular, methods=["POST"]),
        Route("/pdf", gerar_pdf, methods=["POST"]),
        Route("/auth/status", auth_status, methods=["POST"]),
        Route("/auth/me", auth_me, methods=["POST"]),
        Route("/auth/setup", auth_setup, methods=["POST"]),
        Route("/auth/login", auth_login, methods=["POST"]),
        Route("/auth/logout", auth_logout, methods=["POST"]),
        Route("/auth/usuarios", auth_usuarios, methods=["POST"]),
        Route("/saude", saude),
        Mount("/assets", StaticFiles(directory=str(ASSETS)), name="assets"),
    ]
)
