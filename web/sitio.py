"""Painel em páginas normais, sem a conexão que o navegador publicado não abre."""

from __future__ import annotations

import calendar
import html
import json
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import calculos
import backup as backup_semanal
import emailer
import estado as modelo
import exportacoes
import formato
import os
import persistencia
import pdfrel
import perfis as papeis
import telas_extra
import whatsapp as zap
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import HTMLResponse, JSONResponse, PlainTextResponse, Response
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles

PAGINA = HTMLResponse
ASSETS = Path(__file__).resolve().parent / "assets"
FUSO = ZoneInfo("America/Sao_Paulo")


def hoje_local() -> date:
    return datetime.now(FUSO).date()


def data_br(iso: str) -> str:
    try:
        d = date.fromisoformat(iso[:10])
    except ValueError:
        return iso
    return d.strftime("%d/%m/%Y")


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
    hoje_d = hoje_local()
    hoje = hoje_d.isoformat()
    lancamento = next((item for item in persistencia.listar_producao(40) if item["dia"] == hoje), None)
    meta = int(est.get("meta_dia") or 0)
    produzido = int(lancamento["quantidade"]) if lancamento else int(est.get("producao_dia") or 0)
    sequencia = _sequencia_meta(meta, hoje_d)
    semana = _resumo_semana(hoje_d, meta)
    alertas = []
    for nome, pecas, _ in caps:
        if pecas is not None and pecas <= 2:
            alertas.append(f"Estoque baixo: {e(nome)} ({e(formato.inteiro(pecas))} peç.)")
    if float(est.get("margem") or 0) + float(est.get("comissao_ml") or 0) >= 100:
        alertas.append("Margem + comissão do Mercado Livre está em 100% ou mais.")
    if float(est.get("margem") or 0) + float(est.get("comissao_shopee") or 0) >= 100:
        alertas.append("Margem + comissão da Shopee está em 100% ou mais.")
    if not est.get("producao_dia") and not lancamento:
        alertas.append("Lance a produção de hoje na aba Meta diária.")
    elif meta > 0 and produzido < meta:
        alertas.append(
            f"Meta de hoje: {e(formato.inteiro(meta))} · feito {e(formato.inteiro(produzido))} "
            f"(faltam {e(formato.inteiro(meta - produzido))})."
        )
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
                ("Produção hoje", formato.inteiro(produzido), "Lançada na Meta diária / Painel.", "factory"),
                ("Meta do dia", formato.inteiro(meta) if meta else "—", "Meta em caneleiras (pernas).", "target"),
                (
                    "Sequência no alvo",
                    formato.inteiro(sequencia),
                    f"Últimos 7 dias: {formato.inteiro(semana['total'])} peç." if semana["dias"] else "Comece lançando a Meta diária.",
                    "flame",
                ),
                ("Ainda possíveis", formato.inteiro(menor) if menor is not None else "—", calculos.juntar_nomes(nomes) or "Complete o estoque.", "package"),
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
        + "<button type='button' data-acao='pagina' data-extra='Meta diária'><i data-lucide='target'></i> Lançar meta do dia</button>"
        + "<button type='button' data-acao='pagina' data-extra='Painel'><i data-lucide='layout-dashboard'></i> Custos e preço</button>"
        + "<button type='button' data-acao='pagina' data-extra='Estoque'><i data-lucide='package'></i> Atualizar estoque</button>"
        + "<button type='button' id='btn-pdf-atalho'><i data-lucide='file-down'></i> Baixar PDF desta visão</button>"
        + "</div>"
        + "<p class='miudo'>Dica: use o botão vermelho <strong>Baixar PDF</strong> no topo de qualquer tela.</p>"
        + "</section></div>"
    )


def _barra_meta(feito: int, meta: int, rotulo: str) -> str:
    if meta <= 0:
        pct = 0
        texto = "Defina a meta diária para acompanhar o ritmo."
    else:
        pct = min(100, int(round(100 * feito / meta)))
        texto = f"{formato.inteiro(feito)} de {formato.inteiro(meta)} · {formato.inteiro(pct)}%"
    classe = "bateu" if meta > 0 and feito >= meta else ("quase" if meta > 0 and pct >= 70 else "")
    return (
        f"<div class='meta-card {classe}'>"
        f"<div class='meta-topo'><span>{e(rotulo)}</span><strong>{e(texto)}</strong></div>"
        f"<div class='meta-trilha' aria-hidden='true'><span class='meta-preenche' style='--meta:{pct}%'></span></div>"
        "</div>"
    )


def _estado_vazio(icone: str, titulo: str, texto: str, acao_html: str = "") -> str:
    return (
        "<div class='vazio'>"
        f"<i data-lucide='{e(icone)}'></i>"
        f"<strong>{e(titulo)}</strong>"
        f"<p>{e(texto)}</p>"
        f"{acao_html}"
        "</div>"
    )


def _sequencia_meta(meta: int, referencia: date) -> int:
    """Dias seguidos batendo a meta, contando de trás a partir de hoje (ou ontem se hoje vazio)."""
    if meta <= 0:
        return 0
    mapa = {item["dia"]: int(item["quantidade"]) for item in persistencia.listar_producao(120)}
    d = referencia
    if d.isoformat() not in mapa:
        d = d - timedelta(days=1)
    streak = 0
    for _ in range(120):
        qtd = mapa.get(d.isoformat())
        if qtd is None or qtd < meta:
            break
        streak += 1
        d -= timedelta(days=1)
    return streak


def _resumo_semana(hoje: date, meta: int) -> dict:
    mapa = {item["dia"]: int(item["quantidade"]) for item in persistencia.listar_producao(21)}
    total = 0
    dias = 0
    bateu = 0
    for i in range(7):
        d = hoje - timedelta(days=i)
        qtd = mapa.get(d.isoformat())
        if qtd is None:
            continue
        total += qtd
        dias += 1
        if meta > 0 and qtd >= meta:
            bateu += 1
    return {"total": total, "dias": dias, "bateu": bateu, "media": (total / dias) if dias else 0}


def _semana_calendario(hoje: date, meta: int) -> dict:
    """Semana ISO (seg→dom): meta semanal, ritmo até hoje e ranking dos dias."""
    mapa = {item["dia"]: int(item["quantidade"]) for item in persistencia.listar_producao(21)}
    inicio = hoje - timedelta(days=hoje.weekday())
    nomes = ("Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom")
    ranking = []
    total = 0
    for i, nome in enumerate(nomes):
        d = inicio + timedelta(days=i)
        qtd = mapa.get(d.isoformat())
        if qtd is not None:
            total += qtd
        pct = None if (qtd is None or meta <= 0) else int(round(100 * qtd / meta))
        ranking.append(
            {
                "nome": nome,
                "dia": d.isoformat(),
                "qtd": qtd,
                "pct": pct,
                "hoje": d == hoje,
                "futuro": d > hoje,
            }
        )
    ranking_ordenado = sorted(
        [r for r in ranking if r["qtd"] is not None],
        key=lambda r: (-int(r["qtd"]), r["dia"]),
    )
    dias_ate_hoje = hoje.weekday() + 1
    meta_semana = meta * 7
    esperado = meta * dias_ate_hoje if meta > 0 else 0
    if meta <= 0:
        ritmo, texto = "sem_meta", "Defina a meta diária para ver o ritmo da semana."
    elif total >= esperado and total > 0:
        if total > esperado:
            ritmo, texto = "adiantado", f"Adiantado · +{formato.inteiro(total - esperado)} acima do ritmo"
        else:
            ritmo, texto = "no_ritmo", "No ritmo da meta semanal"
    elif esperado and total >= esperado * 0.85:
        ritmo, texto = "risco", f"Em risco · faltam {formato.inteiro(esperado - total)} até hoje"
    else:
        falta = max(0, esperado - total)
        ritmo, texto = "atrasado", f"Atrasado · faltam {formato.inteiro(falta)} até hoje"
    return {
        "inicio": inicio,
        "total": total,
        "meta_semana": meta_semana,
        "esperado": esperado,
        "ritmo": ritmo,
        "texto_ritmo": texto,
        "ranking": ranking,
        "ranking_ordenado": ranking_ordenado,
    }


def _chip_ritmo(ritmo: str, texto: str) -> str:
    return f"<span class='chip-ritmo {e(ritmo)}'><i data-lucide='activity'></i> {e(texto)}</span>"


def _ranking_semana(itens: list[dict], meta: int) -> str:
    if not itens:
        return _estado_vazio(
            "medal",
            "Sem ranking nesta semana",
            "Lance a produção nos próximos dias para ver quem lidera a semana.",
        )
    linhas = []
    for pos, item in enumerate(itens, start=1):
        qtd = item["qtd"] or 0
        classe = "lider" if pos == 1 else ""
        if item.get("hoje"):
            classe = (classe + " hoje").strip()
        situacao = "—"
        if meta > 0 and qtd is not None:
            situacao = "Meta batida" if qtd >= meta else "Abaixo"
        linhas.append(
            "<li class='rank-item {cls}'>"
            "<span class='rank-pos'>{pos}º</span>"
            "<span class='rank-dia'>{nome}<small>{data}</small></span>"
            "<strong>{qtd}</strong>"
            "<span class='rank-sit'>{sit}</span>"
            "</li>".format(
                cls=e(classe),
                pos=pos,
                nome=e(item["nome"]),
                data=e(data_br(item["dia"])),
                qtd=e(formato.inteiro(qtd)),
                sit=e(situacao),
            )
        )
    return "<ol class='ranking'>" + "".join(linhas) + "</ol>"


def pagina_meta(est, avisos, user=None) -> str:
    hoje = hoje_local()
    ano_mes = hoje.strftime("%Y-%m")
    meta = int(est.get("meta_dia") or 0)
    lancamentos = persistencia.producao_do_mes(ano_mes)
    por_dia = {item["dia"]: item for item in lancamentos}
    # Garante ontem mesmo quando vira o mês.
    ontem = hoje - timedelta(days=1)
    ontem_iso = ontem.isoformat()
    if ontem_iso not in por_dia:
        extras = {item["dia"]: item for item in persistencia.listar_producao(14)}
        if ontem_iso in extras:
            por_dia[ontem_iso] = extras[ontem_iso]
    hoje_iso = hoje.isoformat()
    atual = por_dia.get(hoje_iso)
    qtd_hoje = int(atual["quantidade"]) if atual else 0
    obs_hoje = atual["observacao"] if atual else ""
    qtd_ontem = int(por_dia[ontem_iso]["quantidade"]) if ontem_iso in por_dia else None
    if qtd_ontem is None:
        vs_ontem = "Sem lançamento ontem"
    else:
        delta = qtd_hoje - qtd_ontem
        if delta > 0:
            vs_ontem = f"+{formato.inteiro(delta)} vs ontem ({formato.inteiro(qtd_ontem)})"
        elif delta < 0:
            vs_ontem = f"{formato.inteiro(delta)} vs ontem ({formato.inteiro(qtd_ontem)})"
        else:
            vs_ontem = f"Igual a ontem ({formato.inteiro(qtd_ontem)})"
    sequencia = _sequencia_meta(meta, hoje)
    semana = _resumo_semana(hoje, meta)
    semana_cal = _semana_calendario(hoje, meta)
    prev = telas_extra.previsao_mes(meta, hoje)
    dias_mes = calendar.monthrange(hoje.year, hoje.month)[1]
    meta_mes = meta * dias_mes
    total_mes = sum(item["quantidade"] for item in lancamentos)
    dias_com_lancamento = len(lancamentos)
    dias_bateu = sum(1 for item in lancamentos if meta > 0 and item["quantidade"] >= meta)
    bateu_hoje = meta > 0 and qtd_hoje >= meta
    # Calendário visual do mês
    celulas = []
    primeiro_weekday = date(hoje.year, hoje.month, 1).weekday()  # seg=0
    for _ in range(primeiro_weekday):
        celulas.append("<div class='cal-vazio'></div>")
    for dia_n in range(1, dias_mes + 1):
        d = date(hoje.year, hoje.month, dia_n)
        iso = d.isoformat()
        item = por_dia.get(iso)
        qtd = item["quantidade"] if item else None
        classes = ["cal-dia"]
        if iso == hoje_iso:
            classes.append("hoje")
        if qtd is None:
            classes.append("sem")
        elif meta > 0 and qtd >= meta:
            classes.append("ok")
        elif meta > 0:
            classes.append("baixo")
        else:
            classes.append("feito")
        valor = "—" if qtd is None else formato.inteiro(qtd)
        celulas.append(
            f"<button type='button' class='{' '.join(classes)}' data-dia='{e(iso)}' data-qtd='{e('' if qtd is None else qtd)}' data-obs='{e(item['observacao'] if item else '')}'>"
            f"<span class='cal-num'>{dia_n}</span><strong>{e(valor)}</strong></button>"
        )
    historico = []
    for item in reversed(lancamentos):
        bateu = meta > 0 and item["quantidade"] >= meta
        historico.append(
            [
                data_br(item["dia"]),
                formato.inteiro(item["quantidade"]),
                formato.inteiro(meta) if meta else "—",
                "Meta batida" if bateu else ("Abaixo" if meta else "Lançado"),
                item["login"],
                item["observacao"] or "—",
            ]
        )
    admin = bool(user and user.get("perfil") == "admin")
    campo_meta = (
        campo(
            "Meta diária (caneleiras / pernas)",
            "meta_dia",
            est.get("meta_dia"),
            "Só administrador altera. Ex.: 20 caneleiras por dia.",
        )
        if admin
        else (
            f"<p class='nota'>Meta diária atual: <strong>{e(formato.inteiro(meta))}</strong> caneleiras. "
            "Só o administrador altera a meta.</p>"
        )
    )
    return (
        cabecalho_tela("Meta diária", "Lance o que a fábrica produziu e acompanhe a meta.")
        + notas(avisos)
        + nota(
            "Cada lançamento é por dia (fuso de São Paulo). "
            "Ao salvar a produção de hoje, o número também atualiza o Painel para o custo por caneleira."
        )
        + cards(
            [
                ("Produção de hoje", formato.inteiro(qtd_hoje), vs_ontem, "factory"),
                ("Meta do dia", formato.inteiro(meta) if meta else "—", "Caneleiras (pernas) por dia.", "target"),
                (
                    "Sequência batendo meta",
                    formato.inteiro(sequencia),
                    "Dias seguidos no alvo (fuso de São Paulo).",
                    "flame",
                ),
                (
                    "Últimos 7 dias",
                    formato.inteiro(semana["total"]),
                    (
                        f"Média {formato.inteiro(round(semana['media']))}/dia · "
                        f"{formato.inteiro(semana['bateu'])}/{formato.inteiro(semana['dias'])} no alvo"
                        if semana["dias"]
                        else "Sem lançamentos nesta semana."
                    ),
                    "calendar-range",
                ),
                (
                    "Dias que bateram a meta",
                    f"{formato.inteiro(dias_bateu)}/{formato.inteiro(dias_com_lancamento)}",
                    "No mês corrente, entre os dias lançados.",
                    "trophy",
                ),
                (
                    "Total do mês",
                    formato.inteiro(total_mes),
                    f"Meta do mês: {formato.inteiro(meta_mes) if meta else '—'} ({formato.inteiro(dias_mes)} dias).",
                    "chart-column",
                ),
                (
                    "Se continuar nesse ritmo",
                    formato.inteiro(prev["projetado"]),
                    (
                        f"Fecha o mês com ~{formato.inteiro(prev['projetado'])} "
                        f"(média {formato.inteiro(round(prev['media']))}/dia · restam {formato.inteiro(prev['dias_restantes'])} dias)."
                    ),
                    "trending-up",
                ),
            ]
        )
        + (
            f"<div class='celebracao' id='celebracao-meta' data-bateu='{'1' if bateu_hoje else '0'}' hidden>"
            "<strong>Meta do dia batida!</strong><p>A fábrica está no ritmo. Continue assim.</p></div>"
            if bateu_hoje
            else ""
        )
        + _barra_meta(qtd_hoje, meta, "Progresso de hoje")
        + _barra_meta(total_mes, meta_mes, "Progresso do mês")
        + "<div class='painel-duplo'>"
        + "<section class='bloco'>"
        + "<h2>Lançar produção</h2>"
        + campo_meta
        + "<label class='campo'><span>Dia</span>"
        f"<input id='prod-dia' type='date' value='{e(hoje_iso)}' max='{e(hoje_iso)}'></label>"
        + "<label class='campo'><span>Caneleiras produzidas</span>"
        f"<input id='prod-qtd' inputmode='numeric' min='0' value='{e(qtd_hoje or '')}' placeholder='Ex.: 18'></label>"
        + "<label class='campo'><span>Observação (opcional)</span>"
        f"<input id='prod-obs' maxlength='200' value='{e(obs_hoje)}' placeholder='Turno, sobras, atrasos…'></label>"
        + "<div class='botoes'>"
        + "<button type='button' class='btn-destaque' id='btn-lancar-prod'>"
        + "<i data-lucide='save'></i> Salvar lançamento</button>"
        + "<button type='button' id='btn-apagar-prod' class='btn-suave'>"
        + "<i data-lucide='trash-2'></i> Apagar este dia</button>"
        + "</div>"
        + "<p class='miudo' id='msg-prod'></p>"
        + "</section>"
        + "<section class='bloco'>"
        + "<h2>Calendário do mês</h2>"
        + "<p class='miudo'>Verde = meta batida · Rosa = abaixo · Cinza = sem lançamento. Toque no dia para editar.</p>"
        + "<div class='cal-semana'><span>Seg</span><span>Ter</span><span>Qua</span><span>Qui</span><span>Sex</span><span>Sáb</span><span>Dom</span></div>"
        + f"<div class='cal-grade'>{''.join(celulas)}</div>"
        + "</section></div>"
        + "<h2>Histórico do mês</h2>"
        + (
            tabela(
                ["Dia", "Produzido", "Meta", "Situação", "Quem lançou", "Observação"],
                historico,
                ["left", "right", "right", "left", "left", "left"],
            )
            if historico
            else _estado_vazio(
                "clipboard-list",
                "Nenhum lançamento neste mês",
                "Informe a produção de hoje no formulário acima e salve.",
                "<button type='button' class='btn-destaque' onclick=\"document.getElementById('prod-qtd')?.focus()\">"
                "<i data-lucide='factory'></i> Lançar agora</button>",
            )
        )
        + "<div class='painel-duplo'>"
        + "<section class='bloco'>"
        + "<h2>Meta da semana</h2>"
        + _chip_ritmo(semana_cal["ritmo"], semana_cal["texto_ritmo"])
        + _barra_meta(semana_cal["total"], semana_cal["meta_semana"], "Progresso seg → dom")
        + (
            f"<p class='miudo'>Esperado até hoje: {e(formato.inteiro(semana_cal['esperado']))}. "
            f"Produzido na semana: {e(formato.inteiro(semana_cal['total']))}.</p>"
            if meta
            else "<p class='miudo'>Com a meta diária definida, o ritmo da semana aparece aqui.</p>"
        )
        + "</section>"
        + "<section class='bloco'>"
        + "<h2>Ranking da semana</h2>"
        + "<p class='miudo'>Dias com mais caneleiras nesta semana (segunda a domingo).</p>"
        + _ranking_semana(semana_cal["ranking_ordenado"], meta)
        + "</section></div>"
        + "<div class='botoes'>"
        + "<button type='button' id='btn-csv-meta'><i data-lucide='sheet'></i> Exportar CSV da meta</button>"
        + "<button type='button' id='btn-pdf-semanal'><i data-lucide='file-down'></i> PDF semanal</button>"
        + "<a class='arquivo' href='/tv' target='_blank' rel='noopener'><i data-lucide='tv'></i> Abrir Dashboard TV</a>"
        + "</div>"
        + "<div class='barra-acao' id='barra-acao-meta'>"
        + "<button type='button' class='btn-destaque' id='btn-lancar-prod-fix'>"
        + "<i data-lucide='save'></i> Salvar lançamento</button>"
        + "</div>"
    )


def pagina_usuarios(est, avisos, user=None) -> str:
    if not user or user.get("perfil") != "admin":
        return (
            cabecalho_tela("Usuários", "Acesso restrito.")
            + "<p class='aviso'>Só o administrador vê e altera permissões.</p>"
        )
    usuarios = persistencia.listar_usuarios()
    linhas = []
    for item in usuarios:
        criado = datetime.fromtimestamp(item["criado_em"], tz=timezone.utc).astimezone(FUSO)
        opcoes = "".join(
            f"<option value='{e(p)}'{' selected' if item['perfil'] == p else ''}>{e(papeis.rotulo(p))}</option>"
            for p in papeis.PERFIS
        )
        ativo_chk = " checked" if item["ativo"] else ""
        proprio = item["login"] == user.get("login")
        linhas.append(
            [
                item["nome"],
                item["login"],
                (f"<select class='sel-perfil' data-login='{e(item['login'])}'>{opcoes}</select>",),
                (
                    f"<label class='chk'><input type='checkbox' class='chk-ativo' data-login='{e(item['login'])}'{ativo_chk}"
                    f"{' disabled' if proprio else ''}> Ativo</label>",
                ),
                (
                    f"<input class='email-user' data-login='{e(item['login'])}' type='email' "
                    f"value='{e(item.get('email') or '')}' placeholder='email@…'>",
                ),
                (
                    f"<input class='tel-user' data-login='{e(item['login'])}' type='tel' "
                    f"value='{e(item.get('telefone') or '')}' placeholder='5511999…'>",
                ),
                criado.strftime("%d/%m/%Y %H:%M"),
            ]
        )
    opcoes_novo = "".join(
        f"<option value='{e(p)}'>{e(papeis.rotulo(p))}</option>" for p in papeis.PERFIS
    )
    matriz = persistencia.matriz_permissoes()
    cab_perm = ["Tela"] + [papeis.rotulo(p) for p in papeis.PERFIS]
    linhas_perm = []
    for pagina in modelo.PAGINAS:
        cells = [pagina]
        for perfil in papeis.PERFIS:
            marcado = pagina in (matriz.get(perfil) or [])
            travado = perfil == "admin" and pagina == "Usuários"
            cells.append(
                (
                    f"<label class='chk'><input type='checkbox' class='chk-perm' "
                    f"data-perfil='{e(perfil)}' data-pagina='{e(pagina)}'"
                    f"{' checked' if marcado else ''}{' disabled' if travado else ''}></label>",
                )
            )
        linhas_perm.append(cells)
    return (
        cabecalho_tela("Usuários e permissões", "Quem entra, o que vê e para onde vão os alertas.")
        + notas(avisos)
        + nota(
            "E-mail: alertas de estoque/meta. WhatsApp: só Admin e Estoque com telefone "
            "(configure WHATSAPP_WEBHOOK_URL ou WHATSAPP_CALLMEBOT_KEY no Railway). "
            "Em Permissões Existentes você define quais abas cada perfil enxerga."
        )
        + cards(
            [
                ("Total de contas", formato.inteiro(len(usuarios)), "Inclui ativas e desativadas.", "users"),
                (
                    "Administradores ativos",
                    formato.inteiro(sum(1 for u in usuarios if u["perfil"] == "admin" and u["ativo"])),
                    "Precisa restar pelo menos um.",
                    "shield",
                ),
                (
                    "Com WhatsApp (admin/estoque)",
                    formato.inteiro(
                        sum(
                            1
                            for u in usuarios
                            if u.get("telefone")
                            and u["ativo"]
                            and u["perfil"] in {"admin", "estoque"}
                        )
                    ),
                    "Recebem estoque baixo e meta batida.",
                    "smartphone",
                ),
            ]
        )
        + "<div class='painel-duplo'>"
        + "<section class='bloco'>"
        + "<h2>Contas cadastradas</h2>"
        + (
            tabela(
                ["Nome", "Login", "Permissão", "Status", "E-mail", "WhatsApp", "Criado em"],
                linhas,
                ["left", "left", "left", "left", "left", "left", "left"],
            )
            if linhas
            else "<p class='nota'>Nenhum usuário ainda.</p>"
        )
        + "<p class='miudo' id='msg-user-lista'></p>"
        + "</section>"
        + "<section class='bloco'>"
        + "<h2>Nova conta</h2>"
        + "<label class='campo'><span>Nome</span><input id='novo-nome' autocomplete='name' minlength='3'></label>"
        + "<label class='campo'><span>Login</span><input id='novo-login' autocomplete='username' minlength='3' maxlength='40'></label>"
        + "<label class='campo'><span>E-mail (alertas)</span><input id='novo-email' type='email' placeholder='opcional'></label>"
        + "<label class='campo'><span>Telefone WhatsApp</span><input id='novo-tel' type='tel' placeholder='5511999999999'></label>"
        + "<label class='campo'><span>Senha</span><input id='novo-senha' type='password' autocomplete='new-password' minlength='3'></label>"
        + "<label class='campo'><span>Permissão</span>"
        + f"<select id='novo-perfil'>{opcoes_novo}</select></label>"
        + "<div class='botoes'><button type='button' class='btn-destaque' id='btn-novo-user'>"
        + "<i data-lucide='user-plus'></i> Criar usuário</button></div>"
        + "<p class='miudo' id='msg-op'></p>"
        + "</section></div>"
        + "<section class='bloco' style='margin-top:16px'>"
        + "<h2>Permissões Existentes</h2>"
        + "<p class='miudo'>Marque o que cada permissão consegue enxergar no menu. Admin sempre vê Usuários.</p>"
        + tabela(cab_perm, linhas_perm, ["left"] + ["center"] * len(papeis.PERFIS))
        + "<div class='botoes' style='margin-top:12px'>"
        + "<button type='button' class='btn-destaque' id='btn-salvar-perms'>"
        + "<i data-lucide='shield-check'></i> Salvar permissões de tela</button>"
        + "<button type='button' id='btn-backup-agora'><i data-lucide='mail'></i> Enviar backup agora</button>"
        + "</div>"
        + "<p class='miudo' id='msg-perms'></p>"
        + "</section>"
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



telas_extra.bind(
    {
        "cabecalho_tela": cabecalho_tela,
        "campo": campo,
        "cards": cards,
        "e": e,
        "notas": notas,
        "nota": nota,
        "hoje_local": hoje_local,
        "_barra_meta": _barra_meta,
        "_estado_vazio": _estado_vazio,
    }
)


PAGINA_DE = {
    "Gestão": pagina_gestao,
    "Meta diária": pagina_meta,
    "Simulador": telas_extra.pagina_simulador,
    "Custos fixos": pagina_custos,
    "Mercado Livre": pagina_ml,
    "Shopee": pagina_shopee,
    "Painel": pagina_painel,
    "Estoque": pagina_estoque,
    "Baixa QR": telas_extra.pagina_qr,
    "Minha conta": telas_extra.pagina_conta,
    "Usuários": pagina_usuarios,
}


ICONES_MENU = {
    "Gestão": "gauge",
    "Meta diária": "target",
    "Simulador": "flask-conical",
    "Custos fixos": "wallet",
    "Mercado Livre": "store",
    "Shopee": "shopping-bag",
    "Painel": "layout-dashboard",
    "Estoque": "package",
    "Baixa QR": "qr-code",
    "Minha conta": "user-cog",
    "Usuários": "users",
}


def _conteudo_pagina(est, avisos, user=None) -> str:
    pagina = est.get("pagina") or "Gestão"
    fn = PAGINA_DE.get(pagina, pagina_gestao)
    if pagina in {"Usuários", "Meta diária", "Simulador", "Baixa QR", "Minha conta"}:
        return fn(est, avisos, user)
    return fn(est, avisos)


def miolo(est, avisos, user=None) -> str:
    perfil = (user or {}).get("perfil") or "visualizacao"
    permitidas = papeis.paginas_de(perfil)
    links = []
    for nome in modelo.PAGINAS:
        if nome not in permitidas:
            continue
        atual = " class='atual'" if nome == est["pagina"] else ""
        icone = ICONES_MENU.get(nome, "circle")
        links.append(
            f"<button type='button' data-acao='pagina' data-extra='{e(nome)}'{atual}>"
            f"<i data-lucide='{e(icone)}'></i><span>{e(nome)}</span></button>"
        )
    conteudo = _conteudo_pagina(est, avisos, user)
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
        "<footer class='credito-dev'>Dev - Kaique Santos</footer>"
        f"<script type='application/json' id='dados'>{json_seguro(est)}</script>"
        f"<script type='application/json' id='prefs'>{json_seguro(persistencia.preferencias((user or {}).get('login') or ''))}</script>"
    )


ESTILO = """
@import url('https://fonts.googleapis.com/css2?family=Oswald:wght@500;700&family=Source+Sans+3:wght@400;600;700&display=swap');
:root {
  color-scheme: light;
  --tinta:#111111; --linha:#E6E6E6; --fundo:#F7F4F1; --marca:#C8102E;
  --marca-escura:#8E0B20; --marca-clara:#FDECEA; --secundario:#6B6B6B; --sidebar:#111111;
  --ok:#1F7A4C; --ok-clara:#E8F6EE;
  --font-display: "Oswald", "Segoe UI", sans-serif;
  --font-body: "Source Sans 3", "Segoe UI", sans-serif;
}
* { box-sizing: border-box; }
@keyframes entra { from { opacity:0; transform:translateY(10px); } to { opacity:1; transform:none; } }
@keyframes sobe { from { opacity:0; transform:translateY(18px) scale(.97); } to { opacity:1; transform:none; } }
@keyframes pulso-marca {
  0%, 100% { box-shadow: 0 0 0 0 rgba(200,16,46,.35); }
  50% { box-shadow: 0 0 0 8px rgba(200,16,46,0); }
}
@keyframes preenche { from { width:0; } to { width:var(--meta, 0%); } }
@keyframes desliza {
  from { opacity:0; transform:translateX(-8px); }
  to { opacity:1; transform:none; }
}
@keyframes brilho {
  0% { background-position: 0% 50%; }
  100% { background-position: 100% 50%; }
}
@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after {
    animation-duration: .01ms !important;
    animation-iteration-count: 1 !important;
    transition-duration: .01ms !important;
  }
}
body {
  margin:0; color:var(--tinta); font:16px/1.45 var(--font-body);
  background-color: var(--fundo);
  background-image:
    radial-gradient(1200px 500px at 10% -10%, rgba(200,16,46,.12), transparent 55%),
    radial-gradient(900px 400px at 100% 0%, rgba(17,17,17,.08), transparent 50%),
    repeating-linear-gradient(135deg, rgba(17,17,17,.018) 0 2px, transparent 2px 8px),
    linear-gradient(180deg, #fff 0%, var(--fundo) 45%, #fff 100%);
}
/* Tema ringue: lona/couro sutis + tipografia de placa */
body.tema-ringue {
  background-color: #f3efe9;
  background-image:
    radial-gradient(ellipse 80% 50% at 50% -10%, rgba(200,16,46,.14), transparent 55%),
    radial-gradient(circle at 90% 10%, rgba(90,55,30,.07), transparent 40%),
    repeating-linear-gradient(0deg, rgba(60,40,25,.035) 0 1px, transparent 1px 3px),
    repeating-linear-gradient(90deg, rgba(60,40,25,.02) 0 1px, transparent 1px 4px),
    linear-gradient(165deg, #faf7f2 0%, #efe8df 42%, #f7f2ec 100%);
}
body.tema-ringue main h1, body.tema-ringue .marca, body.tema-ringue .faixa strong {
  font-family: var(--font-display); letter-spacing: .06em; text-transform: uppercase; font-weight: 700;
}
body.tema-ringue .coluna {
  background:
    radial-gradient(ellipse at 30% 0%, rgba(200,16,46,.18), transparent 45%),
    linear-gradient(180deg, #0a0a0a 0%, #141210 45%, #0d0c0b 100%);
  box-shadow: inset -1px 0 0 rgba(212,160,23,.15);
}
body.tema-ringue .card.kpi, body.tema-ringue .bloco {
  border-color: rgba(60,40,25,.12);
  box-shadow: 0 10px 24px rgba(40,25,15,.06);
}
body.tema-ringue .btn-destaque {
  letter-spacing: .04em; text-transform: uppercase; font-family: var(--font-display); font-weight: 600;
}
.entra { animation: entra .28s ease both; }
.faixa {
  display:flex; justify-content:space-between; align-items:center; gap:16px;
  padding:14px 22px; background:#111; color:#fff; border-bottom:3px solid var(--marca);
  position:relative; overflow:hidden;
}
.faixa::after {
  content:""; position:absolute; left:0; right:0; bottom:0; height:3px;
  background:linear-gradient(90deg, var(--marca-escura), var(--marca), #ff5a6e, var(--marca));
  background-size:200% 100%; animation: brilho 4s linear infinite;
}
.faixa-marca { display:flex; align-items:center; gap:14px; min-width:0; }
.faixa img {
  height:52px; width:auto; display:block; border-radius:8px; background:#000;
  animation: pulso-marca 2.8s ease-in-out infinite;
}
.faixa strong { display:block; color:#fff; letter-spacing:.04em; }
.faixa span, .faixa .lado { color:#cfcfcf; font-size:.92rem; }
.faixa .lado { display:flex; flex-direction:column; align-items:flex-end; gap:6px; text-align:right; }
.casca { display:grid; grid-template-columns: 272px minmax(0, 1fr); align-items:start; min-width:0; }
.coluna {
  position:sticky; top:0; align-self:start; max-height:100vh; overflow:auto;
  background:linear-gradient(180deg, #0a0a0a 0%, #111 40%, #0d0d0d 100%); color:#fff;
  border-right:1px solid #1f1f1f;
}
nav { display:flex; flex-direction:column; gap:6px; margin:0; padding:18px 14px 12px; }
.marca-bloco { padding:0 6px 12px; border-bottom:1px solid #2a2a2a; margin-bottom:8px; }
.logo-nav {
  width:100%; max-height:160px; object-fit:contain; object-position:center top; background:#000;
  border-radius:10px; display:block; margin-bottom:10px; transition: transform .25s ease;
}
.logo-nav:hover { transform: scale(1.02); }
.marca { margin:0; font-weight:700; letter-spacing:.06em; color:#fff; }
.nav-sub, .rodape-user { color:#9a9a9a !important; }
nav button, .arquivo, .botoes > button {
  display:flex; align-items:center; gap:10px; width:100%; font:inherit; color:#fff; background:#1a1a1a;
  border:1px solid #2a2a2a; border-radius:11px; padding:11px 12px; min-height:44px; text-align:left; cursor:pointer;
  transition: transform .18s ease, box-shadow .18s ease, background .18s ease, border-color .18s ease;
}
nav button { animation: desliza .35s ease both; }
nav button:nth-child(2) { animation-delay:.02s; }
nav button:nth-child(3) { animation-delay:.04s; }
nav button:nth-child(4) { animation-delay:.06s; }
nav button:nth-child(5) { animation-delay:.08s; }
nav button:nth-child(6) { animation-delay:.10s; }
nav button:nth-child(7) { animation-delay:.12s; }
nav button:nth-child(8) { animation-delay:.14s; }
nav button:nth-child(9) { animation-delay:.16s; }
nav button svg, .arquivo svg, .botoes > button svg, .topo svg, .kpi .topo svg { width:18px; height:18px; flex:0 0 auto; }
nav button:hover, .arquivo:hover, .botoes > button:hover {
  transform: translateY(-1px); box-shadow: 0 8px 18px rgba(0,0,0,.28); border-color:var(--marca);
}
nav button.atual {
  background:linear-gradient(90deg, var(--marca-escura), var(--marca));
  border-color:var(--marca-escura);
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
h1 { margin:0 0 12px; font-size:1.7rem; letter-spacing:-.02em; font-family:var(--font-display); text-transform:uppercase; }
h2 { margin:22px 0 10px; font-size:1.15rem; font-family:var(--font-display); letter-spacing:.02em; }
.nota, .aviso {
  background:#fff; border:1px solid var(--linha); border-radius:12px; padding:12px 14px;
  box-shadow: 0 8px 24px rgba(17,17,17,.04); animation: entra .3s ease both;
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
  box-shadow: 0 10px 24px rgba(17,17,17,.05); transition: transform .2s ease, box-shadow .2s ease;
  animation: sobe .35s ease both;
}
.grade .card:nth-child(1) { animation-delay:.02s; }
.grade .card:nth-child(2) { animation-delay:.06s; }
.grade .card:nth-child(3) { animation-delay:.10s; }
.grade .card:nth-child(4) { animation-delay:.14s; }
.kpi:hover { transform: translateY(-3px); box-shadow: 0 16px 30px rgba(17,17,17,.10); }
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
body.modo-login > .faixa,
body.modo-login > #falha,
body.modo-login > #chip-salvo { display:none !important; }
body.modo-login #porta { min-height:100vh; }
body.modo-login { overflow-x:hidden; }
@keyframes gate-in {
  from { opacity:0; transform:translateY(28px) scale(.97); }
  to { opacity:1; transform:none; }
}
@keyframes rope-pulse {
  0%, 100% { opacity:.55; }
  50% { opacity:1; }
}
@keyframes spot-drift {
  0% { transform: translate3d(-4%, -2%, 0) scale(1); }
  50% { transform: translate3d(3%, 4%, 0) scale(1.06); }
  100% { transform: translate3d(-4%, -2%, 0) scale(1); }
}
@keyframes float-y {
  0%, 100% { transform: translateY(0); }
  50% { transform: translateY(-8px); }
}
@keyframes shake-x {
  0%, 100% { transform: translateX(0); }
  20% { transform: translateX(-8px); }
  40% { transform: translateX(8px); }
  60% { transform: translateX(-6px); }
  80% { transform: translateX(6px); }
}
@keyframes ring-spin {
  to { transform: rotate(360deg); }
}
.login-fundo {
  position:relative; min-height:100vh; display:grid; place-items:center;
  padding: clamp(16px, 4vw, 40px);
  overflow-x:hidden; overflow-y:auto; color:#f5f0ea;
  background:
    radial-gradient(900px 520px at var(--mx, 50%) var(--my, 18%), rgba(200,16,46,.38), transparent 55%),
    radial-gradient(700px 420px at 85% 90%, rgba(212,160,23,.12), transparent 50%),
    linear-gradient(165deg, #0a0908 0%, #151210 42%, #0c0b0a 100%);
}
.login-fundo::before {
  content:""; position:absolute; inset:-10%; pointer-events:none;
  background:
    repeating-linear-gradient(0deg, rgba(255,255,255,.015) 0 1px, transparent 1px 3px),
    repeating-linear-gradient(90deg, rgba(90,55,30,.05) 0 1px, transparent 1px 5px);
  animation: spot-drift 14s ease-in-out infinite;
}
.login-fundo::after {
  content:""; position:absolute; left:0; right:0; top:0; height:10px;
  background: repeating-linear-gradient(90deg,
    #c8102e 0 28px, #111 28px 36px, #f2efe8 36px 64px, #111 64px 72px);
  box-shadow: 0 12px 30px rgba(200,16,46,.25);
  animation: rope-pulse 3.2s ease-in-out infinite;
}
.login-particulas {
  position:absolute; inset:0; overflow:hidden; pointer-events:none; z-index:0;
}
.login-particulas i {
  position:absolute; width:3px; height:3px; border-radius:50%;
  background:rgba(255,255,255,.35); opacity:0;
  animation: float-y 5s ease-in-out infinite;
}
.login-cenario {
  position:relative; z-index:1; width:min(980px, 100%);
  display:grid; grid-template-columns: 1.05fr .95fr; gap: clamp(18px, 4vw, 48px);
  align-items:center;
}
.login-hero {
  padding: 8px 4px 8px 0; animation: gate-in .55s ease both;
}
.login-hero .selo {
  display:inline-flex; align-items:center; gap:8px;
  border:1px solid rgba(255,255,255,.18); border-radius:999px;
  padding:6px 12px; font-size:.78rem; letter-spacing:.14em; text-transform:uppercase;
  color:#d4c4b0; margin-bottom:18px; background:rgba(0,0,0,.25);
}
.login-hero .selo b { color:#fff; letter-spacing:.08em; }
.login-hero .marca-gigante {
  margin:0; font-family:var(--font-display); font-weight:700;
  font-size: clamp(2.6rem, 7vw, 4.6rem); line-height:.92;
  letter-spacing:.06em; text-transform:uppercase;
  text-shadow: 0 10px 40px rgba(200,16,46,.35);
}
.login-hero .marca-gigante span {
  display:block; color:var(--marca);
  -webkit-text-stroke: 0 transparent;
}
.login-hero .linha {
  width:72px; height:4px; margin:18px 0 16px;
  background:linear-gradient(90deg, var(--marca), #ff5a6e, transparent);
  border-radius:2px;
}
.login-hero p {
  margin:0; max-width:34ch; color:#c9b9a8; font-size:1.05rem; line-height:1.5;
}
.login-hero .stats {
  display:flex; flex-wrap:wrap; gap:10px; margin-top:22px;
}
.login-hero .stats em {
  font-style:normal; font-size:.78rem; letter-spacing:.06em; text-transform:uppercase;
  color:#9a8b7a; border:1px solid rgba(255,255,255,.1); border-radius:10px;
  padding:8px 12px; background:rgba(255,255,255,.03);
}
.login-card {
  position:relative; width:100%; max-width:420px; justify-self:end;
  background:
    linear-gradient(160deg, rgba(255,252,247,.97) 0%, rgba(245,237,228,.96) 100%);
  color:var(--tinta);
  border:1px solid rgba(60,40,25,.18);
  border-radius:18px;
  padding:28px 24px 22px;
  box-shadow:
    0 30px 60px rgba(0,0,0,.45),
    inset 0 1px 0 rgba(255,255,255,.7);
  animation: gate-in .55s ease .08s both;
  transform-style: preserve-3d;
  will-change: transform;
}
.login-card::before {
  content:""; position:absolute; inset:-1px; border-radius:19px; padding:1px;
  background:linear-gradient(135deg, rgba(200,16,46,.55), transparent 40%, rgba(212,160,23,.35));
  -webkit-mask: linear-gradient(#000 0 0) content-box, linear-gradient(#000 0 0);
  mask: linear-gradient(#000 0 0) content-box, linear-gradient(#000 0 0);
  -webkit-mask-composite: xor; mask-composite: exclude;
  pointer-events:none;
}
.login-card.erro-shake { animation: shake-x .42s ease; }
.login-card .topo-logo {
  display:flex; align-items:center; gap:14px; margin-bottom:16px;
}
.login-card .topo-logo img {
  width:64px; height:64px; object-fit:contain; border-radius:12px;
  background:#000; box-shadow:0 0 0 2px #111, 0 8px 20px rgba(200,16,46,.35);
  animation: float-y 4.5s ease-in-out infinite;
}
.login-card .topo-logo strong {
  display:block; font-family:var(--font-display); letter-spacing:.08em;
  text-transform:uppercase; font-size:1.15rem;
}
.login-card .topo-logo span { color:var(--secundario); font-size:.88rem; }
.login-card h1 {
  margin:0 0 6px; font-family:var(--font-display); letter-spacing:.05em;
  text-transform:uppercase; font-size:1.35rem;
}
.login-card .subtitulo { color:var(--secundario); margin:0 0 18px; }
.login-card .campo { margin-bottom:12px; }
.login-card .campo > span {
  display:flex; justify-content:space-between; align-items:baseline;
  font-size:.82rem; letter-spacing:.04em; text-transform:uppercase; color:#6b5d50;
}
.login-card .campo-ico { position:relative; margin-top:6px; }
.login-card .campo-ico > svg {
  position:absolute; left:12px; top:50%; transform:translateY(-50%);
  width:18px; height:18px; color:var(--marca); pointer-events:none; z-index:1;
  transition: color .2s ease, opacity .2s ease;
  opacity:.95;
}
.login-card .campo-ico input {
  padding:12px 44px 12px 40px; border-radius:12px; border:1px solid rgba(60,40,25,.2);
  background:#fff; transition: border-color .2s ease, box-shadow .2s ease, transform .15s ease;
}
.login-card .campo-ico input:focus {
  outline:none; border-color:var(--marca);
  box-shadow: 0 0 0 4px rgba(200,16,46,.15);
  transform: translateY(-1px);
}
.login-card .campo.focado .campo-ico > svg { color:var(--marca-escura); opacity:1; }
.login-card .ver-senha {
  position:absolute; right:8px; top:50%; transform:translateY(-50%);
  border:0; background:transparent; color:#6b5d50; cursor:pointer;
  width:36px; height:36px; border-radius:8px; display:grid; place-items:center; z-index:2;
}
.login-card .ver-senha:hover { background:rgba(200,16,46,.08); color:var(--marca); }
.login-card .ver-senha svg { width:18px; height:18px; position:static; transform:none; }
.btn-entrar, .btn-destaque {
  width:100%; margin-top:8px; background:var(--marca) !important; color:#fff !important;
  border-color:var(--marca-escura) !important; justify-content:center; font-weight:700;
}
.btn-entrar {
  position:relative; overflow:hidden; min-height:48px; border-radius:12px !important;
  font-family:var(--font-display); letter-spacing:.08em; text-transform:uppercase;
  display:inline-flex !important; align-items:center; justify-content:center; gap:10px;
  transition: transform .18s ease, box-shadow .18s ease !important;
}
.btn-entrar svg { width:18px; height:18px; flex:0 0 auto; }
.btn-entrar::after {
  content:""; position:absolute; inset:0; background:linear-gradient(110deg, transparent 30%, rgba(255,255,255,.22), transparent 70%);
  transform: translateX(-120%); transition: transform .55s ease;
}
.btn-entrar:hover { transform: translateY(-2px); box-shadow: 0 12px 28px rgba(200,16,46,.35) !important; }
.btn-entrar:hover::after { transform: translateX(120%); }
.btn-entrar.carregando { pointer-events:none; opacity:.85; }
.btn-entrar.carregando .spin {
  width:18px; height:18px; border:2px solid rgba(255,255,255,.35); border-top-color:#fff;
  border-radius:50%; animation: ring-spin .7s linear infinite;
}
.btn-destaque { width:auto !important; margin-top:0; }
.btn-suave { background:#fff !important; }
.login-card .msg {
  color:var(--marca); min-height:1.2em; margin:10px 0 0; font-size:.92rem;
  transition: opacity .2s ease;
}
.login-card .msg.ok { color:var(--ok); }
.login-card .forca {
  display:grid; grid-template-columns:repeat(3,1fr); gap:4px; margin-top:8px;
}
.login-card .forca i {
  height:4px; border-radius:2px; background:#e5ddd3; transition: background .2s ease;
}
.login-card .forca.n1 i:nth-child(1) { background:#c8102e; }
.login-card .forca.n2 i:nth-child(1), .login-card .forca.n2 i:nth-child(2) { background:#d4a017; }
.login-card .forca.n3 i { background:#1f7a4c; }
.login-card .rodape {
  text-align:center; margin-top:16px; color:#8a7b6c; font-size:.82rem;
}
.credito-dev {
  text-align:center; padding:14px 16px 20px; color:var(--secundario); font-size:.85rem;
  letter-spacing:.02em;
}
body.modo-login .credito-dev { display:none; }
body.tema-ringue .credito-dev {
  color:#8a7b6c; border-top:1px solid rgba(60,40,25,.08);
  background:linear-gradient(180deg, transparent, rgba(255,255,255,.35));
}
.login-card .link-login {
  border:0; background:none; color:var(--marca); font:inherit; cursor:pointer;
  text-decoration:underline; padding:0;
}
.login-card .atalhos {
  display:flex; justify-content:space-between; gap:8px; margin-top:4px;
  font-size:.78rem; color:#8a7b6c;
}
.login-card .atalhos kbd {
  font:inherit; border:1px solid #ddd; border-radius:4px; padding:0 5px; background:#f7f2ec;
}
#faixa-offline {
  display:none; position:sticky; top:0; z-index:50; background:#111; color:#fff;
  padding:8px 14px; text-align:center; font-size:.9rem; border-bottom:2px solid var(--marca);
}
#faixa-offline.visivel { display:block; }
#faixa-offline strong { color:#ffb4bd; }
@media (max-width: 860px) {
  .login-cenario { grid-template-columns:1fr; gap:22px; }
  .login-hero { text-align:center; order:0; }
  .login-hero p { margin-inline:auto; }
  .login-hero .linha { margin-inline:auto; }
  .login-hero .stats { justify-content:center; }
  .login-card { justify-self:center; max-width:440px; }
}
@media (prefers-reduced-motion: reduce) {
  .login-fundo::before, .login-fundo::after, .login-card .topo-logo img, .login-particulas i {
    animation: none !important;
  }
  .login-card { transform: none !important; }
}

.topo-tela { display:flex; justify-content:space-between; align-items:flex-start; gap:12px; margin-bottom:8px; flex-wrap:wrap; }
.topo-tela h1 { margin:0; }
.subtela { margin:4px 0 0; }
.btn-pdf, #btn-pdf-atalho {
  background:var(--marca) !important; color:#fff !important; border-color:var(--marca-escura) !important;
  font-weight:700; width:auto !important; justify-content:center;
}
.painel-duplo { display:grid; grid-template-columns:1.1fr .9fr; gap:14px; margin-top:16px; }
.bloco {
  background:#fff; border:1px solid var(--linha); border-radius:12px; padding:14px;
  box-shadow:0 10px 24px rgba(17,17,17,.05); animation: entra .32s ease both;
}
.lista-alerta { list-style:none; margin:0; padding:0; display:grid; gap:8px; }
.lista-alerta li { display:flex; gap:8px; align-items:flex-start; background:var(--marca-clara); border:1px solid var(--marca); border-radius:10px; padding:10px 12px; }
.ok-linha { display:flex; gap:8px; align-items:center; color:#111; }
.atalhos { display:grid; gap:8px; }
.atalhos button { width:100%; justify-content:flex-start; }

.meta-card {
  margin:14px 0; padding:14px; border-radius:12px; border:1px solid var(--linha); background:#fff;
  box-shadow:0 10px 24px rgba(17,17,17,.05); animation: sobe .35s ease both;
}
.meta-card.bateu { border-color:var(--ok); background:var(--ok-clara); }
.meta-card.quase { border-color:#D4A017; background:#FFF8E7; }
.meta-topo { display:flex; justify-content:space-between; gap:10px; align-items:baseline; flex-wrap:wrap; margin-bottom:10px; }
.meta-topo span { font-weight:600; }
.meta-trilha { height:12px; border-radius:999px; background:#EFEFEF; overflow:hidden; }
.meta-preenche {
  display:block; height:100%; width:var(--meta, 0%); border-radius:999px;
  background:linear-gradient(90deg, var(--marca-escura), var(--marca));
  animation: preenche .7s ease both;
}
.meta-card.bateu .meta-preenche { background:linear-gradient(90deg, #145C38, var(--ok)); }

.cal-semana {
  display:grid; grid-template-columns:repeat(7, minmax(0, 1fr)); gap:6px; margin:8px 0;
  color:var(--secundario); font-size:.78rem; text-align:center; font-weight:600;
}
.cal-grade { display:grid; grid-template-columns:repeat(7, minmax(0, 1fr)); gap:6px; }
.cal-vazio { min-height:64px; }
.cal-dia {
  min-height:64px; border-radius:10px; border:1px solid var(--linha); background:#fff;
  display:flex; flex-direction:column; align-items:flex-start; justify-content:space-between;
  padding:8px; cursor:pointer; transition: transform .15s ease, border-color .15s ease, box-shadow .15s ease;
  width:100%; text-align:left; color:var(--tinta);
}
.cal-dia:hover { transform: translateY(-2px); border-color:var(--marca); box-shadow:0 8px 16px rgba(17,17,17,.08); }
.cal-dia .cal-num { font-size:.78rem; color:var(--secundario); }
.cal-dia strong { font-size:.95rem; }
.cal-dia.hoje { outline:2px solid var(--marca); outline-offset:1px; }
.cal-dia.ok { background:var(--ok-clara); border-color:var(--ok); }
.cal-dia.baixo { background:var(--marca-clara); border-color:var(--marca); }
.cal-dia.sem { opacity:.72; }
.cal-dia.feito { background:#F4F4F4; }
.chk { display:inline-flex; align-items:center; gap:8px; min-height:44px; }
.chk input { width:auto; }
.sel-perfil { min-width:8rem; }

.vazio {
  display:grid; place-items:center; text-align:center; gap:8px; padding:28px 18px;
  border:1px dashed var(--linha); border-radius:14px; background:#fff; color:var(--secundario);
  animation: entra .3s ease both;
}
.vazio svg { width:36px; height:36px; color:var(--marca); }
.vazio strong { color:var(--tinta); font-size:1.05rem; }
.vazio p { margin:0; max-width:28rem; }

#toasts {
  position:fixed; right:14px; bottom:14px; z-index:40; display:grid; gap:8px;
  width:min(360px, calc(100vw - 28px)); pointer-events:none;
}
.toast {
  pointer-events:auto; background:#111; color:#fff; border-left:4px solid var(--marca);
  border-radius:12px; padding:12px 14px; box-shadow:0 14px 30px rgba(17,17,17,.22);
  animation: sobe .25s ease both; font-size:.95rem;
}
.toast.ok { border-left-color: var(--ok); }
.toast.erro { border-left-color: var(--marca); background:#1a0a0d; }
.toast.sumir { opacity:0; transform:translateY(8px); transition: opacity .3s ease, transform .3s ease; }

.chip-salvo {
  display:inline-flex; align-items:center; gap:6px; padding:4px 10px; border-radius:999px;
  background:rgba(255,255,255,.08); color:#cfcfcf; font-size:.8rem;
}
body.carregando::before {
  content:""; position:fixed; top:0; left:0; right:0; height:3px; z-index:50;
  background:linear-gradient(90deg, transparent, var(--marca), transparent);
  background-size:220% 100%; animation: brilho .75s linear infinite;
}
.barra-acao { display:none; }

.chip-ritmo {
  display:inline-flex; align-items:center; gap:8px; margin:4px 0 12px;
  padding:8px 12px; border-radius:999px; font-weight:600; font-size:.9rem;
  border:1px solid var(--linha); background:#fff;
}
.chip-ritmo svg { width:16px; height:16px; }
.chip-ritmo.adiantado, .chip-ritmo.no_ritmo { background:var(--ok-clara); border-color:var(--ok); color:#145C38; }
.chip-ritmo.risco { background:#FFF8E7; border-color:#D4A017; color:#7A5A00; }
.chip-ritmo.atrasado { background:var(--marca-clara); border-color:var(--marca); color:var(--marca-escura); }
.chip-ritmo.sem_meta { color:var(--secundario); }

.ranking { list-style:none; margin:0; padding:0; display:grid; gap:8px; }
.rank-item {
  display:grid; grid-template-columns:2.2rem 1fr auto auto; gap:10px; align-items:center;
  padding:10px 12px; border:1px solid var(--linha); border-radius:12px; background:#fff;
  transition: transform .15s ease, border-color .15s ease;
}
.rank-item.lider { border-color:var(--ok); background:var(--ok-clara); }
.rank-item.hoje { outline:2px solid var(--marca); outline-offset:1px; }
.rank-pos { font-weight:800; color:var(--marca); }
.rank-dia { display:flex; flex-direction:column; line-height:1.2; }
.rank-dia small { color:var(--secundario); font-size:.78rem; }
.rank-sit { color:var(--secundario); font-size:.85rem; }

.grade.carregando-skel .card strong,
.grade.carregando-skel .card p {
  color:transparent !important; border-radius:6px;
  background:linear-gradient(90deg, #eee 25%, #f7f7f7 50%, #eee 75%);
  background-size:200% 100%; animation: brilho 1.1s linear infinite;
}

.celebracao {
  margin:12px 0; padding:16px; border-radius:14px; border:1px solid var(--ok);
  background:var(--ok-clara); animation: sobe .35s ease both;
}
.celebracao strong { font-family:var(--font-display); font-size:1.3rem; letter-spacing:.04em; }
.confete {
  position:fixed; inset:0; pointer-events:none; z-index:60; overflow:hidden;
}
.confete i {
  position:absolute; top:-10px; width:8px; height:14px; border-radius:2px;
  animation: cair 2.2s linear forwards;
}
@keyframes cair {
  to { transform: translateY(110vh) rotate(520deg); opacity:0; }
}
.qr-grade {
  display:grid; grid-template-columns:repeat(auto-fit,minmax(150px,1fr)); gap:12px;
}
.qr-card {
  background:#fff; border:1px solid var(--linha); border-radius:12px; padding:12px;
  display:flex; flex-direction:column; gap:6px; align-items:center; text-align:center;
}
.qr-card img { width:120px; height:120px; object-fit:contain; background:#fff; }
.qr-card code { font-size:.72rem; color:var(--secundario); word-break:break-all; }
.onboarding {
  position:fixed; inset:0; z-index:70; background:rgba(0,0,0,.55);
  display:grid; place-items:center; padding:16px;
}
.onboarding .passo {
  width:min(420px,100%); background:#fff; border-radius:16px; padding:22px;
  border:2px solid #111; box-shadow:0 24px 50px rgba(0,0,0,.35); animation: sobe .3s ease;
}
.onboarding .passo h3 { margin:0 0 8px; font-family:var(--font-display); text-transform:uppercase; }
.onboarding .seta { color:var(--marca); font-size:1.4rem; margin-bottom:8px; }
.faixa .lado a, a.arquivo {
  color:inherit; text-decoration:none; display:inline-flex; align-items:center; gap:8px;
  border:1px solid #2a2a2a; border-radius:11px; padding:8px 12px; background:#1a1a1a;
}
main a.arquivo { color:var(--tinta); background:#fff; border-color:var(--linha); }
.btn-som {
  border:1px solid #2a2a2a; background:#1a1a1a; color:#fff; border-radius:999px;
  min-height:36px; padding:0 12px; cursor:pointer; font:inherit;
}

@media (max-width: 800px) {
  body { padding-bottom: env(safe-area-inset-bottom); }
  .faixa { flex-direction:column; align-items:flex-start; gap:8px; padding:12px 14px; }
  .faixa img { height:44px; }
  .casca { display:flex; flex-direction:column; }
  .coluna { display:contents; min-height:0; border:0; background:transparent; }
  nav {
    position:sticky; top:0; z-index:2; flex-direction:row; width:100%; max-width:100%; min-width:0;
    overflow-x:auto; gap:8px; padding:8px; background:#111; border-bottom:1px solid #2a2a2a;
    -webkit-overflow-scrolling:touch; scrollbar-width:thin;
  }
  .marca-bloco, .rodape-user, nav .sair span { display:none; }
  nav button { flex:0 0 auto; white-space:nowrap; width:auto; animation:none; }
  nav button.sair { margin-top:0; }
  main, .rolagem { min-width:0; max-width:100%; }
  main { padding:14px; }
  .resumo { order:2; background:#111; border-top:1px solid #2a2a2a; padding:16px; }
  .dupla, .grade { grid-template-columns:1fr; }
  .campo { max-width:none; }
  input, select, button, .arquivo { font-size:16px; }
  table { min-width:36rem; }
  td input, td select { min-width:7.5rem; }
  .pista { display:block; }
  h1 { font-size:1.35rem; scroll-margin-top:64px; }
  .painel-duplo { grid-template-columns:1fr; }
  .cal-dia { min-height:56px; padding:6px; }
  .cal-dia strong { font-size:.8rem; }
  .meta-topo { flex-direction:column; align-items:flex-start; }
  .btn-destaque, .btn-pdf { width:100% !important; }
  .barra-acao {
    display:flex; position:fixed; left:0; right:0; bottom:0; z-index:30; gap:8px;
    padding:10px 12px calc(10px + env(safe-area-inset-bottom));
    background:rgba(255,255,255,.94); border-top:1px solid var(--linha);
    backdrop-filter: blur(10px); -webkit-backdrop-filter: blur(10px);
  }
  .barra-acao .btn-destaque { width:100% !important; margin:0; min-height:48px; }
  body.tem-barra-acao { padding-bottom: calc(72px + env(safe-area-inset-bottom)); }
  #toasts { bottom: calc(76px + env(safe-area-inset-bottom)); right:10px; left:10px; width:auto; }
}
"""


ROTEIRO = r"""
let sonsLigados = true;
let audioCtx = null;
function prefsLocais() {
  try {
    const el = document.getElementById("prefs");
    if (el) return JSON.parse(el.textContent);
  } catch (e) {}
  return { sons: 1, onboarding_ok: 0 };
}
function icones() {
  if (window.lucide && lucide.createIcons) lucide.createIcons();
}
function tocar(tipo) {
  if (!sonsLigados) return;
  try {
    audioCtx = audioCtx || new (window.AudioContext || window.webkitAudioContext)();
    const o = audioCtx.createOscillator();
    const g = audioCtx.createGain();
    o.connect(g); g.connect(audioCtx.destination);
    const agora = audioCtx.currentTime;
    if (tipo === "meta") {
      o.frequency.setValueAtTime(523.25, agora);
      o.frequency.setValueAtTime(659.25, agora + 0.12);
      o.frequency.setValueAtTime(783.99, agora + 0.24);
      g.gain.setValueAtTime(0.0001, agora);
      g.gain.exponentialRampToValueAtTime(0.12, agora + 0.02);
      g.gain.exponentialRampToValueAtTime(0.0001, agora + 0.45);
      o.start(agora); o.stop(agora + 0.5);
    } else {
      o.type = "triangle";
      o.frequency.value = 880;
      g.gain.setValueAtTime(0.0001, agora);
      g.gain.exponentialRampToValueAtTime(0.06, agora + 0.01);
      g.gain.exponentialRampToValueAtTime(0.0001, agora + 0.12);
      o.start(agora); o.stop(agora + 0.14);
    }
  } catch (e) {}
}
function confete() {
  const box = document.createElement("div");
  box.className = "confete";
  document.body.appendChild(box);
  const cores = ["#C8102E", "#111", "#fff", "#1F7A4C", "#D4A017"];
  for (let i = 0; i < 40; i++) {
    const p = document.createElement("i");
    p.style.left = Math.random() * 100 + "%";
    p.style.background = cores[i % cores.length];
    p.style.animationDelay = (Math.random() * 0.4) + "s";
    box.appendChild(p);
  }
  setTimeout(() => box.remove(), 2400);
}
function toast(texto, tipo) {
  let caixa = document.getElementById("toasts");
  if (!caixa) {
    caixa = document.createElement("div");
    caixa.id = "toasts";
    document.body.appendChild(caixa);
  }
  const el = document.createElement("div");
  el.className = "toast " + (tipo || "ok");
  el.textContent = texto;
  caixa.appendChild(el);
  setTimeout(() => el.classList.add("sumir"), 2600);
  setTimeout(() => el.remove(), 3200);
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
  const titulo = modoCriar ? "Criar administrador" : "Entrar no ringue";
  const sub = modoCriar
    ? "Primeiro acesso neste servidor. Defina o dono do painel."
    : "Estoque, meta, custos e preço — mesmos números para toda a fábrica.";
  const extra = modoCriar
    ? `<label class="campo" data-campo><span>Nome</span><div class="campo-ico"><i data-lucide="badge-check"></i>
       <input id="login-nome" autocomplete="name" placeholder="Seu nome"></div></label>`
    : "";
  const forca = modoCriar
    ? `<div class="forca" id="login-forca" aria-hidden="true"><i></i><i></i><i></i></div>`
    : "";
  const particulas = Array.from({ length: 18 }, (_, i) => {
    const left = ((i * 37) % 100);
    const top = ((i * 53) % 100);
    const delay = ((i % 7) * 0.35).toFixed(2);
    const dur = (4 + (i % 5) * 0.6).toFixed(1);
    return `<i style="left:${left}%;top:${top}%;animation-delay:${delay}s;animation-duration:${dur}s"></i>`;
  }).join("");
  return `<div class="login-fundo" id="login-fundo">
    <div class="login-particulas">${particulas}</div>
    <div class="login-cenario">
      <div class="login-hero">
        <div class="selo"><b>PUNX</b> · fábrica de caneleiras</div>
        <h2 class="marca-gigante">PUNX<span>FIGHT</span></h2>
        <div class="linha"></div>
        <p>O painel do chão de fábrica: meta do dia, estoque, preço e baixa rápida por QR.</p>
        <div class="stats">
          <em>Meta ao vivo</em>
          <em>Estoque / QR</em>
          <em>Dashboard TV</em>
        </div>
      </div>
      <form class="login-card" id="login-card" autocomplete="on" novalidate>
        <div class="topo-logo">
          <img src="/assets/logo.jpg" alt="PUNX FIGHT">
          <div>
            <strong>PUNX FIGHT</strong>
            <span>${modoCriar ? "Setup inicial" : "Acesso da equipe"}</span>
          </div>
        </div>
        <h1>${titulo}</h1>
        <p class="subtitulo">${sub}</p>
        ${extra}
        <label class="campo" data-campo><span>Usuário</span><div class="campo-ico"><i data-lucide="user"></i>
          <input id="login-user" autocomplete="username" maxlength="40" placeholder="seu.login"></div></label>
        <label class="campo" data-campo>
          <span>Senha <small id="caps-aviso" hidden style="color:var(--marca);text-transform:none;letter-spacing:0">Caps Lock ligado</small></span>
          <div class="campo-ico"><i data-lucide="lock"></i>
          <input id="login-pass" type="password" autocomplete="${modoCriar ? "new-password" : "current-password"}" placeholder="mín. 3 caracteres">
          <button type="button" class="ver-senha" id="ver-senha" title="Mostrar senha" aria-label="Mostrar senha"><i data-lucide="eye"></i></button>
          </div>
          ${forca}
        </label>
        <button type="submit" class="btn-entrar" id="btn-entrar"><i data-lucide="log-in"></i> <span>${modoCriar ? "Criar e entrar" : "Entrar"}</span></button>
        <p class="msg" id="login-msg" role="status"></p>
        <p class="atalhos"><span>Enter para entrar</span><span><kbd>👁</kbd> ver senha</span></p>
        ${modoCriar ? "" : `<p class="rodape"><button type="button" class="link-login" id="btn-esqueci">Esqueci a senha</button></p>
        <div id="box-esqueci" hidden>
          <label class="campo" data-campo><span>Login ou e-mail</span><div class="campo-ico"><i data-lucide="mail"></i>
          <input id="esqueci-ident" placeholder="seu.login ou email@…"></div></label>
          <button type="button" class="btn-entrar" id="btn-enviar-reset"><i data-lucide="send"></i> <span>Enviar link</span></button>
          <p class="msg" id="msg-esqueci"></p>
        </div>`}
        <p class="rodape">Dev - Kaique Santos</p>
      </form>
    </div>
  </div>`;
}
let contaAtual = null;
function forcaSenha(senha) {
  let n = 0;
  if (senha.length >= 3) n = 1;
  if (senha.length >= 6) n = 2;
  if (senha.length >= 8 && /[0-9]/.test(senha) && /[A-Za-z]/.test(senha)) n = 3;
  return n;
}
function ligarLoginInterativo(modoCriar) {
  const fundo = document.getElementById("login-fundo");
  const card = document.getElementById("login-card");
  const pass = document.getElementById("login-pass");
  const user = document.getElementById("login-user");
  const btn = document.getElementById("btn-entrar");
  const ver = document.getElementById("ver-senha");
  const forca = document.getElementById("login-forca");
  const caps = document.getElementById("caps-aviso");
  document.querySelectorAll("[data-campo]").forEach((campo) => {
    const input = campo.querySelector("input");
    if (!input) return;
    const sync = () => campo.classList.toggle("focado", document.activeElement === input || !!input.value);
    input.addEventListener("focus", sync);
    input.addEventListener("blur", sync);
    input.addEventListener("input", sync);
    sync();
  });
  if (ver && pass) {
    ver.addEventListener("click", () => {
      const aberto = pass.type === "text";
      pass.type = aberto ? "password" : "text";
      ver.innerHTML = aberto ? '<i data-lucide="eye"></i>' : '<i data-lucide="eye-off"></i>';
      ver.title = aberto ? "Mostrar senha" : "Ocultar senha";
      icones();
      pass.focus();
    });
  }
  if (forca && pass) {
    const pintar = () => {
      forca.className = "forca n" + forcaSenha(pass.value || "");
    };
    pass.addEventListener("input", pintar);
    pintar();
  }
  if (caps && pass) {
    const checar = (ev) => {
      try { caps.hidden = !ev.getModifierState("CapsLock"); } catch (e) { caps.hidden = true; }
    };
    pass.addEventListener("keydown", checar);
    pass.addEventListener("keyup", checar);
  }
  if (fundo && card && !window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
    const mover = (ev) => {
      const r = fundo.getBoundingClientRect();
      const x = ((ev.clientX - r.left) / r.width) * 100;
      const y = ((ev.clientY - r.top) / r.height) * 100;
      fundo.style.setProperty("--mx", x.toFixed(1) + "%");
      fundo.style.setProperty("--my", y.toFixed(1) + "%");
      const dx = (x - 50) / 50;
      const dy = (y - 50) / 50;
      card.style.transform = `perspective(900px) rotateY(${dx * 4}deg) rotateX(${-dy * 3}deg)`;
    };
    fundo.addEventListener("pointermove", mover);
    fundo.addEventListener("pointerleave", () => {
      card.style.transform = "";
      fundo.style.setProperty("--mx", "50%");
      fundo.style.setProperty("--my", "18%");
    });
  }
  if (card) {
    card.addEventListener("submit", (ev) => {
      ev.preventDefault();
      aoEntrar(!!modoCriar).catch(() => {
        const msg = document.getElementById("login-msg");
        if (msg) msg.textContent = "Não consegui entrar. Tente de novo.";
        card.classList.remove("erro-shake");
        void card.offsetWidth;
        card.classList.add("erro-shake");
      });
    });
  }
  const esqueci = document.getElementById("btn-esqueci");
  if (esqueci) {
    esqueci.addEventListener("click", () => {
      const box = document.getElementById("box-esqueci");
      if (box) box.hidden = !box.hidden;
      icones();
    });
  }
  const enviarReset = document.getElementById("btn-enviar-reset");
  if (enviarReset) {
    enviarReset.addEventListener("click", async () => {
      const ident = (document.getElementById("esqueci-ident")?.value || "").trim();
      const msg = document.getElementById("msg-esqueci");
      const { ok, pacote } = await api("/auth/esqueci", { ident });
      const texto = (pacote && pacote.aviso) || (pacote && pacote.erro) || (ok ? "Se existir conta, enviamos o e-mail." : "Não enviei.");
      if (msg) { msg.textContent = texto; msg.classList.toggle("ok", !!ok); }
      toast(texto, ok ? "ok" : "erro");
    });
  }
  setTimeout(() => (user && user.focus()), 80);
}
async function aoEntrar(modoCriar) {
  const msg = document.getElementById("login-msg");
  const card = document.getElementById("login-card");
  const btn = document.getElementById("btn-entrar");
  const login = (document.getElementById("login-user").value || "").trim().toLowerCase();
  const senha = document.getElementById("login-pass").value || "";
  const nome = (document.getElementById("login-nome")?.value || "").trim() || login;
  if (login.length < 3 || senha.length < 3) {
    const erro = "Informe usuário e senha com pelo menos 3 caracteres.";
    if (msg) { msg.textContent = erro; msg.classList.remove("ok"); }
    if (card) { card.classList.remove("erro-shake"); void card.offsetWidth; card.classList.add("erro-shake"); }
    toast(erro, "erro");
    return;
  }
  if (btn) {
    btn.classList.add("carregando");
    btn.innerHTML = '<span class="spin" aria-hidden="true"></span> <span>Entrando…</span>';
  }
  const url = modoCriar ? "/auth/setup" : "/auth/login";
  const { ok, pacote } = await api(url, { login, senha, nome });
  if (!ok) {
    const erro = (pacote && pacote.erro) || "Não consegui entrar.";
    if (msg) { msg.textContent = erro; msg.classList.remove("ok"); }
    if (card) { card.classList.remove("erro-shake"); void card.offsetWidth; card.classList.add("erro-shake"); }
    if (btn) {
      btn.classList.remove("carregando");
      btn.innerHTML = `<i data-lucide="log-in"></i> <span>${modoCriar ? "Criar e entrar" : "Entrar"}</span>`;
      icones();
    }
    toast(erro, "erro");
    return;
  }
  if (msg) { msg.textContent = "Bem-vindo ao ringue."; msg.classList.add("ok"); }
  tocar("ok");
  contaAtual = pacote.usuario;
  toast("Bem-vindo, " + (contaAtual.nome || contaAtual.login) + "!", "ok");
  await abrirPainel();
}
async function mostrarLogin() {
  document.body.classList.add("modo-login");
  const porta = document.getElementById("porta");
  const { ok, pacote } = await api("/auth/status", {});
  const criar = ok && pacote && pacote.precisa_setup;
  porta.innerHTML = telaLogin(!!criar);
  icones();
  ligarLoginInterativo(!!criar);
}
async function abrirPainel() {
  document.body.classList.remove("modo-login");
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
  document.body.classList.add("carregando");
  const grade = document.querySelector("main .grade");
  if (grade) grade.classList.add("carregando-skel");
  try {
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
    if (pacote.prefs) {
      sonsLigados = pacote.prefs.sons !== 0;
      const btnSom = document.getElementById("btn-som");
      if (btnSom) btnSom.textContent = sonsLigados ? "🔊 Sons" : "🔇 Mudo";
    }
    document.getElementById("porta").innerHTML = pacote.html;
    ligar();
    const chip = document.getElementById("chip-salvo");
    if (chip) {
      const agora = new Date();
      chip.textContent = "Salvo " + agora.toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" });
    }
    const atual = document.querySelector("nav button.atual");
    if (atual) atual.scrollIntoView({ inline: "center", block: "nearest" });
    if (acao === "pagina") {
      const titulo = document.querySelector("main h1");
      if (titulo) titulo.scrollIntoView({ block: "start" });
    }
  } finally {
    if (meu === pedido) document.body.classList.remove("carregando");
  }
}
let espera = 0;
function ligar() {
  icones();
  document.body.classList.toggle("tem-barra-acao", !!document.getElementById("barra-acao-meta"));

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
    toast("Você saiu da conta.", "ok");
    await mostrarLogin();
  });
  if (quem) {
    const p = (quem.perfil || "").toLowerCase();
    const soLeitura = p === "visualizacao";
    const podeCustos = p === "admin" || p === "financeiro";
    const podeMeta = p === "admin";
    const podeEstoque = p === "admin" || p === "operador" || p === "estoque";
    if (!podeMeta) {
      document.querySelectorAll('input[data-c="meta_dia"]').forEach((el) => { el.disabled = true; });
    }
    if (!podeCustos) {
      document.querySelectorAll(
        'input[data-c="comissao_ml"], input[data-c="comissao_shopee"], input[data-c="taxa_fixa_shopee"], input[data-c="dias_mes"], select[data-acao="faixa_shopee"]'
      ).forEach((el) => { el.disabled = true; });
      document.querySelectorAll('input[data-c^="custos."]').forEach((el) => { el.disabled = true; });
    }
    if (!podeEstoque || soLeitura) {
      document.querySelectorAll(
        'input[data-c^="tecidos."], input[data-c^="outros."], input[data-c="conv_metros"], input[data-c="conv_largura"]'
      ).forEach((el) => { el.disabled = true; });
      document.querySelectorAll("[data-acao='baixa'], [data-acao='linha'], [data-acao='apagar']").forEach((el) => {
        if (soLeitura || !podeEstoque) el.disabled = true;
      });
    }
    if (soLeitura) {
      document.querySelectorAll("main input, main select, main textarea, main button.btn-destaque").forEach((el) => {
        if (el.id === "btn-pdf" || el.id === "btn-pdf-atalho" || el.id === "btn-csv-meta" || el.id === "btn-pdf-precos" || el.id === "btn-pdf-semanal" || el.id === "btn-csv-estoque" || el.id === "btn-csv-custos") return;
        el.disabled = true;
      });
    }
  }
  ligarMeta();
  ligarUsuarios();
  ligarSimulador();
  ligarQr();
  ligarConta();
  ligarExportacoes();
  talvezCelebrar();
  talvezOnboarding();
  atualizarFaixaOffline();
  sincronizarProducaoOffline().catch(() => {});
  document.querySelectorAll("[data-acao]").forEach((el) => {
    const evento = el.tagName === "SELECT" ? "change" : "click";
    el.addEventListener(evento, () => {
      enviar(el.dataset.acao, el.dataset.extra || "").catch(falha);
    });
  });
  document.querySelectorAll("input[data-c]").forEach((el) => {
    el.addEventListener("change", () => {
      clearTimeout(espera);
      espera = setTimeout(() => enviar("salvar").then(() => { toast("Números salvos.", "ok"); tocar("ok"); }).catch(falha), 250);
    });
  });
  const btnSom = document.getElementById("btn-som");
  if (btnSom && !btnSom.dataset.ligado) {
    btnSom.dataset.ligado = "1";
    const atualizarSom = () => { btnSom.textContent = sonsLigados ? "🔊 Sons" : "🔇 Mudo"; };
    atualizarSom();
    btnSom.addEventListener("click", async () => {
      sonsLigados = !sonsLigados;
      atualizarSom();
      await api("/auth/prefs", { sons: sonsLigados ? 1 : 0 });
      if (sonsLigados) tocar("ok");
    });
  }
  const baixar = document.getElementById("baixar");
  if (baixar) baixar.addEventListener("click", () => {
    const blob = new Blob([JSON.stringify(coletar(), null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = "caneleiras.json";
    link.click();
    URL.revokeObjectURL(url);
    toast("Cópia baixada.", "ok");
  });
  const restaurar = document.getElementById("restaurar");
  if (restaurar) restaurar.addEventListener("change", () => {
    const arquivo = restaurar.files && restaurar.files[0];
    if (!arquivo) return;
    const leitor = new FileReader();
    leitor.onload = () => {
      try {
        enviar("salvar", "", JSON.parse(String(leitor.result))).then(() => toast("Cópia restaurada.", "ok")).catch(falha);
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
  toast("Não consegui concluir esta conta.", "erro");
}
async function refrescarPagina(nome) {
  await enviar("pagina", nome || "", null, false).catch(falha);
}
function ligarMeta() {
  const btn = document.getElementById("btn-lancar-prod");
  if (!btn) return;
  const msg = document.getElementById("msg-prod");
  const diaEl = document.getElementById("prod-dia");
  const qtdEl = document.getElementById("prod-qtd");
  const obsEl = document.getElementById("prod-obs");
  document.querySelectorAll(".cal-dia").forEach((el) => {
    el.addEventListener("click", () => {
      if (diaEl) diaEl.value = el.dataset.dia || "";
      if (qtdEl) qtdEl.value = el.dataset.qtd || "";
      if (obsEl) obsEl.value = el.dataset.obs || "";
      qtdEl && qtdEl.focus();
    });
  });
  async function salvarLancamento() {
    const dia = (diaEl && diaEl.value) || "";
    const quantidade = Number((qtdEl && qtdEl.value) || 0);
    const observacao = (obsEl && obsEl.value) || "";
    const metaInput = document.querySelector('input[data-c="meta_dia"]');
    const corpo = { dia, quantidade, observacao };
    if (metaInput && !metaInput.disabled) corpo.meta_dia = Number(metaInput.value || 0);
    if (!navigator.onLine) {
      enfileirarProducao(corpo);
      msg.textContent = "Sem rede — guardado para sincronizar depois.";
      toast("Produção guardada offline.", "ok");
      atualizarFaixaOffline();
      return;
    }
    document.body.classList.add("carregando");
    let ok, pacote;
    try {
      ({ ok, pacote } = await api("/producao/lancar", corpo));
    } catch (err) {
      enfileirarProducao(corpo);
      document.body.classList.remove("carregando");
      msg.textContent = "Falha de rede — guardado offline.";
      toast("Produção guardada offline.", "ok");
      atualizarFaixaOffline();
      return;
    }
    document.body.classList.remove("carregando");
    if (!ok) {
      const erro = (pacote && pacote.erro) || "Não consegui salvar o lançamento.";
      msg.textContent = erro;
      toast(erro, "erro");
      return;
    }
    msg.textContent = "Lançamento salvo.";
    toast("Produção do dia salva.", "ok");
    tocar("ok");
    await refrescarPagina("Meta diária");
  }
  btn.addEventListener("click", () => salvarLancamento().catch(falha));
  const btnFixo = document.getElementById("btn-lancar-prod-fix");
  if (btnFixo) btnFixo.addEventListener("click", () => salvarLancamento().catch(falha));
  const apagar = document.getElementById("btn-apagar-prod");
  if (apagar) apagar.addEventListener("click", async () => {
    const dia = (diaEl && diaEl.value) || "";
    if (!dia) { msg.textContent = "Escolha o dia."; toast("Escolha o dia.", "erro"); return; }
    if (!window.confirm("Apagar o lançamento deste dia?")) return;
    const { ok, pacote } = await api("/producao/apagar", { dia });
    if (!ok) {
      const erro = (pacote && pacote.erro) || "Não apaguei.";
      msg.textContent = erro;
      toast(erro, "erro");
      return;
    }
    msg.textContent = "Dia apagado.";
    toast("Lançamento apagado.", "ok");
    await refrescarPagina("Meta diária");
  });
}
function ligarUsuarios() {
  const criar = document.getElementById("btn-novo-user");
  if (criar) criar.addEventListener("click", async () => {
    const msg = document.getElementById("msg-op");
    const nome = (document.getElementById("novo-nome").value || "").trim();
    const login = (document.getElementById("novo-login").value || "").trim().toLowerCase();
    const senha = document.getElementById("novo-senha").value || "";
    const email = (document.getElementById("novo-email")?.value || "").trim();
    const telefone = (document.getElementById("novo-tel")?.value || "").trim();
    const perfil = document.getElementById("novo-perfil").value || "operador";
    if (login.length < 3 || senha.length < 3) {
      const erro = "Login e senha com pelo menos 3 caracteres.";
      msg.textContent = erro;
      toast(erro, "erro");
      return;
    }
    const { ok, pacote } = await api("/auth/usuarios", { nome, login, senha, perfil, email, telefone });
    const texto = ok ? "Usuário criado." : ((pacote && pacote.erro) || "Não criou.");
    msg.textContent = texto;
    toast(texto, ok ? "ok" : "erro");
    if (ok) await refrescarPagina("Usuários");
  });
  const msgLista = document.getElementById("msg-user-lista");
  document.querySelectorAll(".sel-perfil").forEach((el) => {
    el.addEventListener("change", async () => {
      const { ok, pacote } = await api("/auth/usuarios/atualizar", {
        login: el.dataset.login, perfil: el.value
      });
      const texto = ok ? "Permissão atualizada." : ((pacote && pacote.erro) || "Não atualizou.");
      if (msgLista) msgLista.textContent = texto;
      toast(texto, ok ? "ok" : "erro");
      await refrescarPagina("Usuários");
    });
  });
  document.querySelectorAll(".chk-ativo").forEach((el) => {
    el.addEventListener("change", async () => {
      const { ok, pacote } = await api("/auth/usuarios/atualizar", {
        login: el.dataset.login, ativo: el.checked ? 1 : 0
      });
      const texto = ok ? "Status atualizado." : ((pacote && pacote.erro) || "Não atualizou.");
      if (msgLista) msgLista.textContent = texto;
      toast(texto, ok ? "ok" : "erro");
      await refrescarPagina("Usuários");
    });
  });
  document.querySelectorAll(".email-user").forEach((el) => {
    el.addEventListener("change", async () => {
      const { ok, pacote } = await api("/auth/usuarios/atualizar", {
        login: el.dataset.login, email: el.value
      });
      const texto = ok ? "E-mail atualizado." : ((pacote && pacote.erro) || "Não atualizou.");
      if (msgLista) msgLista.textContent = texto;
      toast(texto, ok ? "ok" : "erro");
    });
  });
  document.querySelectorAll(".tel-user").forEach((el) => {
    el.addEventListener("change", async () => {
      const { ok, pacote } = await api("/auth/usuarios/atualizar", {
        login: el.dataset.login, telefone: el.value
      });
      const texto = ok ? "Telefone atualizado." : ((pacote && pacote.erro) || "Não atualizou.");
      if (msgLista) msgLista.textContent = texto;
      toast(texto, ok ? "ok" : "erro");
    });
  });
  const salvarPerms = document.getElementById("btn-salvar-perms");
  if (salvarPerms) salvarPerms.addEventListener("click", async () => {
    const matriz = {};
    document.querySelectorAll(".chk-perm").forEach((el) => {
      const p = el.dataset.perfil;
      if (!matriz[p]) matriz[p] = [];
      if (el.checked) matriz[p].push(el.dataset.pagina);
    });
    const { ok, pacote } = await api("/auth/permissoes", { matriz });
    const msg = document.getElementById("msg-perms");
    const texto = ok ? "Permissões de tela salvas." : ((pacote && pacote.erro) || "Não salvei.");
    if (msg) msg.textContent = texto;
    toast(texto, ok ? "ok" : "erro");
    if (ok) await refrescarPagina("Usuários");
  });
  const backup = document.getElementById("btn-backup-agora");
  if (backup) backup.addEventListener("click", async () => {
    const { ok, pacote } = await api("/cron/backup", { forcar: 1 });
    const msg = document.getElementById("msg-perms");
    const texto = (pacote && (pacote.aviso || pacote.erro)) || (ok ? "Backup enviado." : "Não enviei.");
    if (msg) msg.textContent = texto;
    toast(texto, ok ? "ok" : "erro");
  });
}
function moedaBR(n) {
  if (n == null || Number.isNaN(n)) return "—";
  return n.toLocaleString("pt-BR", { style: "currency", currency: "BRL" });
}
function precoVenda(custo, margem, comissao, taxa) {
  if (custo == null || Number.isNaN(custo) || custo < 0) return null;
  const m = Number(margem||0)/100, c = Number(comissao||0)/100, t = Number(taxa||0);
  const den = 1 - m - c;
  if (den <= 0) return null;
  return (custo + t) / den;
}
function ligarSimulador() {
  const custoEl = document.getElementById("sim-custo");
  if (!custoEl) return;
  const custoRaw = custoEl.dataset.custo;
  const custo = custoRaw === "" ? null : Number(custoRaw);
  const recalc = () => {
    const margem = Number(document.getElementById("sim-margem").value||0);
    const ml = Number(document.getElementById("sim-ml").value||0);
    const sh = Number(document.getElementById("sim-shopee").value||0);
    const taxa = Number(document.getElementById("sim-taxa").value||0);
    const pMl = precoVenda(custo, margem, ml, 0);
    const pSh = precoVenda(custo, margem, sh, taxa);
    const pVd = precoVenda(custo, margem, 0, 0);
    document.getElementById("sim-preco-ml").textContent = moedaBR(pMl);
    document.getElementById("sim-preco-sh").textContent = moedaBR(pSh);
    document.getElementById("sim-preco-vd").textContent = moedaBR(pVd);
    document.getElementById("sim-det-ml").textContent = pMl == null ? "Margem+comissão inválidas" : "Preço sugerido ao vivo";
    document.getElementById("sim-det-sh").textContent = pSh == null ? "Margem+comissão inválidas" : "Com taxa fixa";
    document.getElementById("sim-det-vd").textContent = pVd == null ? "Margem inválida" : "Sem comissão";
  };
  ["sim-margem","sim-ml","sim-shopee","sim-taxa"].forEach((id) => {
    document.getElementById(id).addEventListener("input", recalc);
  });
  recalc();
  const pdf = document.getElementById("btn-pdf-precos");
  if (pdf) pdf.addEventListener("click", async () => {
    const r = await fetch("/pdf/precos", { method:"POST", credentials:"same-origin", headers:{"Content-Type":"application/json"}, body:"{}" });
    if (!r.ok) { toast("Não gerei o PDF de preços.", "erro"); return; }
    const blob = await r.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a"); a.href=url; a.download="punx-precos.pdf"; a.click();
    URL.revokeObjectURL(url);
    toast("PDF de preços baixado.", "ok");
  });
}
async function baixaQr(codigo, qtd) {
  const { ok, pacote } = await api("/estoque/qr", { codigo, quantidade: qtd || 1 });
  const msg = document.getElementById("msg-qr");
  if (!ok) {
    const erro = (pacote && pacote.erro) || "Não dei baixa.";
    if (msg) msg.textContent = erro;
    toast(erro, "erro");
    return;
  }
  if (msg) msg.textContent = pacote.aviso || "Baixa ok.";
  toast(pacote.aviso || "Baixa ok.", "ok");
  tocar("ok");
  await refrescarPagina("Baixa QR");
}
function ligarQr() {
  const btn = document.getElementById("btn-qr-baixa");
  if (!btn) return;
  btn.addEventListener("click", () => {
    const codigo = document.getElementById("qr-codigo").value;
    const qtd = Number(document.getElementById("qr-qtd").value || 1);
    baixaQr(codigo, qtd).catch(falha);
  });
  document.querySelectorAll(".btn-baixa-qr").forEach((el) => {
    el.addEventListener("click", () => baixaQr(el.dataset.codigo, 1).catch(falha));
  });
  const cam = document.getElementById("btn-qr-cam");
  const video = document.getElementById("qr-video");
  if (cam && video && navigator.mediaDevices) {
    cam.addEventListener("click", async () => {
      try {
        const stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: "environment" }, audio: false });
        video.srcObject = stream;
        video.style.display = "block";
        await video.play();
        if (!("BarcodeDetector" in window)) {
          toast("Seu navegador não lê QR pela câmera. Digite o código.", "erro");
          return;
        }
        const detector = new BarcodeDetector({ formats: ["qr_code"] });
        const loop = async () => {
          if (video.style.display === "none") return;
          try {
            const codes = await detector.detect(video);
            if (codes && codes[0] && codes[0].rawValue) {
              document.getElementById("qr-codigo").value = codes[0].rawValue;
              stream.getTracks().forEach((t) => t.stop());
              video.style.display = "none";
              await baixaQr(codes[0].rawValue, Number(document.getElementById("qr-qtd").value || 1));
              return;
            }
          } catch (e) {}
          requestAnimationFrame(loop);
        };
        requestAnimationFrame(loop);
      } catch (e) {
        toast("Não abri a câmera. Digite o código.", "erro");
      }
    });
  }
}
function ligarConta() {
  const emailBtn = document.getElementById("btn-salvar-email");
  if (emailBtn) emailBtn.addEventListener("click", async () => {
    const email = document.getElementById("conta-email").value || "";
    const telefone = document.getElementById("conta-tel")?.value || "";
    const { ok, pacote } = await api("/auth/meus-dados", { email, telefone });
    const msg = document.getElementById("msg-email");
    const texto = ok ? "Contato salvo." : ((pacote && pacote.erro) || "Não salvei.");
    if (msg) msg.textContent = texto;
    toast(texto, ok ? "ok" : "erro");
    if (ok && contaAtual) {
      contaAtual.email = email;
      contaAtual.telefone = telefone;
    }
  });
  const senhaBtn = document.getElementById("btn-trocar-senha");
  if (senhaBtn) senhaBtn.addEventListener("click", async () => {
    const senha_atual = document.getElementById("senha-atual").value || "";
    const senha_nova = document.getElementById("senha-nova").value || "";
    const senha_nova2 = document.getElementById("senha-nova2").value || "";
    const { ok, pacote } = await api("/auth/senha", { senha_atual, senha_nova, senha_nova2 });
    const msg = document.getElementById("msg-senha");
    const texto = ok ? "Senha atualizada." : ((pacote && pacote.erro) || "Não troquei.");
    if (msg) msg.textContent = texto;
    toast(texto, ok ? "ok" : "erro");
    if (ok) {
      document.getElementById("senha-atual").value = "";
      document.getElementById("senha-nova").value = "";
      document.getElementById("senha-nova2").value = "";
    }
  });
  const chk = document.getElementById("chk-sons");
  if (chk) chk.addEventListener("change", async () => {
    sonsLigados = !!chk.checked;
    await api("/auth/prefs", { sons: sonsLigados ? 1 : 0 });
    const btnSom = document.getElementById("btn-som");
    if (btnSom) btnSom.textContent = sonsLigados ? "🔊 Sons" : "🔇 Mudo";
  });
}
function ligarExportacoes() {
  const meta = document.getElementById("btn-csv-meta");
  if (meta) meta.addEventListener("click", () => { window.location.href = "/export/csv?tipo=meta"; });
  const pdf = document.getElementById("btn-pdf-semanal");
  if (pdf) pdf.addEventListener("click", async () => {
    const r = await fetch("/pdf/semanal", { method:"POST", credentials:"same-origin", headers:{"Content-Type":"application/json"}, body:"{}" });
    if (!r.ok) { toast("Não gerei o PDF semanal.", "erro"); return; }
    const blob = await r.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a"); a.href=url; a.download="punx-producao-semanal.pdf"; a.click();
    URL.revokeObjectURL(url);
    toast("PDF semanal baixado.", "ok");
  });
  const h1 = document.querySelector("main h1");
  const titulo = (h1 && h1.textContent) || "";
  if (/Estoque/i.test(titulo) && !document.getElementById("btn-csv-estoque")) {
    const b = document.createElement("button");
    b.id = "btn-csv-estoque"; b.type="button"; b.innerHTML = "<i data-lucide='sheet'></i> CSV estoque";
    b.addEventListener("click", () => { window.location.href = "/export/csv?tipo=estoque"; });
    const topo = document.querySelector(".topo-tela");
    if (topo) { topo.appendChild(b); icones(); }
  }
  if (/Custos/i.test(titulo) && !document.getElementById("btn-csv-custos")) {
    const b = document.createElement("button");
    b.id = "btn-csv-custos"; b.type="button"; b.innerHTML = "<i data-lucide='sheet'></i> CSV custos";
    b.addEventListener("click", () => { window.location.href = "/export/csv?tipo=custos"; });
    const topo = document.querySelector(".topo-tela");
    if (topo) { topo.appendChild(b); icones(); }
  }
}
function talvezCelebrar() {
  const cele = document.getElementById("celebracao-meta");
  if (!cele || cele.dataset.bateu !== "1") return;
  cele.hidden = false;
  const chave = "punx-meta-" + (new Date()).toISOString().slice(0,10);
  if (sessionStorage.getItem(chave)) return;
  sessionStorage.setItem(chave, "1");
  confete();
  tocar("meta");
  toast("Meta do dia batida!", "ok");
}
function talvezOnboarding() {
  const prefs = prefsLocais();
  if (prefs.onboarding_ok) return;
  if (!contaAtual) return;
  const box = document.getElementById("onboarding");
  if (!box || box.dataset.ativo) return;
  box.dataset.ativo = "1";
  box.hidden = false;
  const passos = [
    { seta: "↓", titulo: "1 · Meta diária", texto: "Lance quantas caneleiras saíram hoje e veja se bateu a meta." },
    { seta: "↓", titulo: "2 · Estoque / QR", texto: "Atualize materiais ou use Baixa QR no celular para descontar rápido." },
    { seta: "↓", titulo: "3 · Simulador e TV", texto: "Simule preços, exporte CSV/PDF e abra o Dashboard TV na parede." }
  ];
  let i = 0;
  const pintar = () => {
    const p = passos[i];
    box.innerHTML = `<div class="passo"><div class="seta">${p.seta}</div><h3>${p.titulo}</h3><p>${p.texto}</p>
      <div class="botoes"><button type="button" class="btn-destaque" id="ob-next">${i===passos.length-1?"Começar":"Próximo"}</button>
      <button type="button" id="ob-skip">Pular</button></div></div>`;
    document.getElementById("ob-next").onclick = async () => {
      if (i < passos.length - 1) { i++; pintar(); return; }
      box.hidden = true;
      await api("/auth/prefs", { onboarding_ok: 1 });
    };
    document.getElementById("ob-skip").onclick = async () => {
      box.hidden = true;
      await api("/auth/prefs", { onboarding_ok: 1 });
    };
  };
  pintar();
}
function registrarPwa() {
  if (!("serviceWorker" in navigator)) return;
  navigator.serviceWorker.register("/sw.js").catch(() => {});
}
const FILA_PROD = "punx-offline-prod";
function lerFilaProd() {
  try { return JSON.parse(localStorage.getItem(FILA_PROD) || "[]"); } catch (e) { return []; }
}
function gravarFilaProd(lista) {
  localStorage.setItem(FILA_PROD, JSON.stringify(lista || []));
}
function enfileirarProducao(corpo) {
  const fila = lerFilaProd();
  fila.push({ ...corpo, _em: Date.now() });
  gravarFilaProd(fila);
}
function atualizarFaixaOffline() {
  let faixa = document.getElementById("faixa-offline");
  if (!faixa) {
    faixa = document.createElement("div");
    faixa.id = "faixa-offline";
    document.body.prepend(faixa);
  }
  const n = lerFilaProd().length;
  const offline = !navigator.onLine;
  if (!offline && !n) { faixa.classList.remove("visivel"); faixa.textContent = ""; return; }
  faixa.classList.add("visivel");
  if (offline) {
    faixa.innerHTML = n
      ? `Você está <strong>offline</strong> · <strong>${n}</strong> lançamento(s) aguardando sincronizar`
      : `Você está <strong>offline</strong> · lançamentos de meta ficam guardados no celular`;
  } else {
    faixa.innerHTML = `Online de novo · sincronizando <strong>${n}</strong> lançamento(s)…`;
  }
}
async function sincronizarProducaoOffline() {
  if (!navigator.onLine || !contaAtual) return;
  const fila = lerFilaProd();
  if (!fila.length) { atualizarFaixaOffline(); return; }
  const restam = [];
  for (const item of fila) {
    try {
      const { ok } = await api("/producao/lancar", item);
      if (!ok) restam.push(item);
    } catch (e) {
      restam.push(item);
    }
  }
  gravarFilaProd(restam);
  atualizarFaixaOffline();
  if (fila.length && restam.length < fila.length) {
    toast("Produção offline sincronizada.", "ok");
    await refrescarPagina("Meta diária").catch(() => {});
  }
}
window.addEventListener("online", () => { atualizarFaixaOffline(); sincronizarProducaoOffline(); });
window.addEventListener("offline", atualizarFaixaOffline);
document.addEventListener("DOMContentLoaded", async () => {
  icones();
  registrarPwa();
  atualizarFaixaOffline();
  const prefs = prefsLocais();
  sonsLigados = prefs.sons !== 0;
  const btnSom = document.getElementById("btn-som");
  if (btnSom) btnSom.textContent = sonsLigados ? "🔊 Sons" : "🔇 Mudo";
  const { ok, pacote } = await api("/auth/me", {});
  if (ok && pacote && pacote.usuario) {
    contaAtual = pacote.usuario;
    await abrirPainel().catch(() => mostrarLogin());
    await sincronizarProducaoOffline();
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
        "<meta name='theme-color' content='#C8102E'>"
        "<meta name='apple-mobile-web-app-capable' content='yes'>"
        "<link rel='manifest' href='/assets/manifest.webmanifest'>"
        "<link rel='apple-touch-icon' href='/assets/icon-192.png'>"
        "<title>PUNX FIGHT · Caneleiras</title>"
        "<script src='/assets/lucide.min.js' "
        "integrity='sha384-hJnF5AwidE18GSWTAGHv3ByzzvfNZ1Tcx5y1UUV3WkauuMCEzBJBMSwSt/PUPXnM' "
        "crossorigin='anonymous'></script>"
        "<style>"
        + ESTILO
        + "</style></head><body class='tema-ringue'>"
        "<header class='faixa'>"
        "<div class='faixa-marca'>"
        "<img src='/assets/logo.jpg' alt='PUNX FIGHT'>"
        "<div><strong>PUNX FIGHT</strong>"
        "<span>Caneleiras · estoque, custos e preço</span></div></div>"
        "<div class='lado'>"
        "<button type='button' class='btn-som' id='btn-som' title='Sons'>🔊 Sons</button>"
        "<span class='chip-salvo' id='chip-salvo'>Pronto</span>"
        "<span>1 caneleira = 1 perna 50 cm × 45 cm · 1 par = 2 pernas</span>"
        "</div></header>"
        "<p id='falha' class='erro aviso' hidden>Não consegui concluir esta conta. Confira os números e tente de novo.</p>"
        "<div id='porta'></div>"
        "<footer class='credito-dev' id='credito-dev-fix'>Dev - Kaique Santos</footer>"
        "<div id='toasts' aria-live='polite'></div>"
        "<div id='onboarding' hidden></div>"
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
    resp = PAGINA(documento())
    resp.headers["Cache-Control"] = "no-store, no-cache, must-revalidate"
    resp.headers["Pragma"] = "no-cache"
    return resp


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
    perfil = str(bruto.get("perfil") or "operador").strip().casefold()
    msg = persistencia.criar_usuario(
        bruto.get("login"),
        bruto.get("nome"),
        bruto.get("senha"),
        perfil,
        bruto.get("email") or "",
        bruto.get("telefone") or "",
    )
    if msg:
        return JSONResponse({"erro": msg}, status_code=400)
    return JSONResponse({"ok": True})


async def auth_usuarios_atualizar(request: Request):
    if not _escrita_permitida(request):
        return PlainTextResponse("Pedido recusado.", status_code=403)
    user = _usuario(request)
    if not user:
        return JSONResponse({"erro": "Faça login."}, status_code=401)
    if user["perfil"] != "admin":
        return JSONResponse({"erro": "Só o administrador altera permissões."}, status_code=403)
    bruto, erro = await _ler_json(request)
    if erro:
        return erro
    ativo = bruto.get("ativo")
    if ativo is not None:
        try:
            ativo = 1 if int(ativo) else 0
        except (TypeError, ValueError):
            return JSONResponse({"erro": "Status inválido."}, status_code=400)
    msg = persistencia.atualizar_usuario(
        bruto.get("login"),
        perfil=bruto.get("perfil"),
        ativo=ativo,
        nome=bruto.get("nome"),
        email=bruto.get("email"),
        telefone=bruto.get("telefone"),
        quem=user.get("login"),
    )
    if msg:
        return JSONResponse({"erro": msg}, status_code=400)
    return JSONResponse({"ok": True})


async def producao_lancar(request: Request):
    if not _escrita_permitida(request):
        return PlainTextResponse("Pedido recusado.", status_code=403)
    user = _usuario(request)
    if not user:
        return JSONResponse({"erro": "Faça login."}, status_code=401)
    if not papeis.pode_producao(user["perfil"]):
        return JSONResponse({"erro": "Seu perfil não lança produção."}, status_code=403)
    bruto, erro = await _ler_json(request)
    if erro:
        return erro
    dia = str(bruto.get("dia") or hoje_local().isoformat())
    msg = persistencia.lancar_producao(
        dia,
        bruto.get("quantidade"),
        bruto.get("observacao") or "",
        user.get("login") or "",
    )
    if msg:
        return JSONResponse({"erro": msg}, status_code=400)
    est = persistencia.ler_estado()
    if papeis.pode_meta(user["perfil"]) and bruto.get("meta_dia") is not None:
        try:
            est["meta_dia"] = max(0, min(100000, int(round(float(bruto.get("meta_dia"))))))
        except (TypeError, ValueError):
            pass
    # Se for hoje, espelha no Painel para custo/estoque.
    if dia == hoje_local().isoformat():
        try:
            est["producao_dia"] = max(0, min(100000, int(bruto.get("quantidade") or 0)))
        except (TypeError, ValueError):
            pass
    est["pagina"] = "Meta diária"
    persistencia.salvar_estado(est)
    try:
        qtd = int(bruto.get("quantidade") or 0)
        meta = int(est.get("meta_dia") or 0)
        _aviso_meta_batida(qtd, meta, dia)
    except Exception:
        pass
    return JSONResponse({"ok": True})


async def producao_apagar(request: Request):
    if not _escrita_permitida(request):
        return PlainTextResponse("Pedido recusado.", status_code=403)
    user = _usuario(request)
    if not user:
        return JSONResponse({"erro": "Faça login."}, status_code=401)
    if not papeis.pode_producao(user["perfil"]):
        return JSONResponse({"erro": "Seu perfil não apaga lançamentos."}, status_code=403)
    bruto, erro = await _ler_json(request)
    if erro:
        return erro
    dia = str(bruto.get("dia") or "")
    msg = persistencia.apagar_producao(dia)
    if msg:
        return JSONResponse({"erro": msg}, status_code=400)
    if dia == hoje_local().isoformat():
        est = persistencia.ler_estado()
        est["producao_dia"] = 0
        est["pagina"] = "Meta diária"
        persistencia.salvar_estado(est)
    return JSONResponse({"ok": True})


def _aplicar_papel(est: dict, user: dict, atual: dict) -> dict:
    return papeis.aplicar_leitura(est, user, atual)


def _alertas_estoque_email(est: dict) -> None:
    baixos = []
    for nome, pecas, _ in modelo.capacidades(est):
        if pecas is not None and pecas <= 2:
            chave = f"baixo:{nome}:{int(pecas)}"
            if persistencia.alerta_ja_enviado(chave, horas=24):
                continue
            baixos.append((chave, nome, pecas))
    if not baixos:
        return
    linhas = "\n".join(f"- {n}: {formato.inteiro(p)} peç. possíveis" for _, n, p in baixos)
    texto = "Materiais com estoque baixo na fábrica:\n\n" + linhas + "\n\nAbra o painel e reponha."
    ok_mail = False
    destinos = persistencia.emails_alerta()
    if destinos:
        ok_mail, _msg = emailer.enviar(destinos, "PUNX · estoque baixo", texto)
    ok_zap = False
    tels = persistencia.telefones_whatsapp_alerta()
    if tels:
        n, _m = zap.enviar_varios(tels, "PUNX estoque baixo:\n" + linhas)
        ok_zap = n > 0
    if ok_mail or ok_zap:
        for chave, nome, pecas in baixos:
            persistencia.registrar_alerta(chave, nome, f"{pecas} peç.")


def _aviso_meta_batida(qtd: int, meta: int, dia: str) -> None:
    if meta <= 0 or qtd < meta:
        return
    chave = f"meta:{dia}:{meta}:{qtd}"
    if persistencia.alerta_ja_enviado(chave, horas=20):
        return
    texto = (
        f"Meta do dia batida! {formato.inteiro(qtd)} caneleiras "
        f"(meta {formato.inteiro(meta)}) em {dia}."
    )
    destinos = persistencia.emails_alerta()
    ok_mail = False
    if destinos:
        ok_mail, _ = emailer.enviar(destinos, "PUNX · meta batida", texto)
    ok_zap = False
    tels = persistencia.telefones_whatsapp_alerta()
    if tels:
        n, _ = zap.enviar_varios(tels, texto)
        ok_zap = n > 0
    if ok_mail or ok_zap:
        persistencia.registrar_alerta(chave, "meta", texto[:300])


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
        if not papeis.pode_escrever(user["perfil"]) and not bruto.get("usar_servidor"):
            # Visualização só muda de página.
            est = dict(atual)
            if str(bruto.get("acao") or "") == "pagina":
                pagina = str(bruto.get("extra") or "")
                if pagina in papeis.paginas_de(user["perfil"]):
                    est["pagina"] = pagina
            avisos = []
        else:
            if bruto.get("usar_servidor"):
                est = atual
            else:
                est = modelo.normalizar(bruto.get("estado"))
                est = _aplicar_papel(est, user, atual)
            if (not papeis.pode_custos_taxas(user["perfil"])) and str(bruto.get("acao") or "") in {"limpar"} and str(bruto.get("extra") or "") == "custos":
                est = atual
            if not papeis.pode_estoque_escrever(user["perfil"]) and str(bruto.get("acao") or "") == "baixa":
                est = atual
            avisos = modelo.aplicar(est, str(bruto.get("acao") or "salvar"), bruto.get("extra"))
            est = modelo.normalizar(est)
            est = _aplicar_papel(est, user, atual if user["perfil"] == "admin" else atual)
        if est.get("pagina") not in papeis.paginas_de(user["perfil"]):
            est["pagina"] = "Gestão"
        if papeis.pode_escrever(user["perfil"]):
            persistencia.salvar_estado(est)
            try:
                _alertas_estoque_email(est)
            except Exception:
                pass
            try:
                backup_semanal.talvez_rodar()
            except Exception:
                pass
    except Exception:
        return PlainTextResponse("Não consegui concluir esta conta.", status_code=400)
    prefs = persistencia.preferencias(user.get("login") or "")
    return JSONResponse(
        {"html": miolo(est, avisos, user), "estado": est, "usuario": user, "prefs": prefs}
    )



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

async def auth_senha(request: Request):
    if not _escrita_permitida(request):
        return PlainTextResponse("Pedido recusado.", status_code=403)
    user = _usuario(request)
    if not user:
        return JSONResponse({"erro": "Faça login."}, status_code=401)
    bruto, erro = await _ler_json(request)
    if erro:
        return erro
    if (bruto.get("senha_nova") or "") != (bruto.get("senha_nova2") or ""):
        return JSONResponse({"erro": "A confirmação da senha não confere."}, status_code=400)
    msg = persistencia.trocar_senha(user["login"], bruto.get("senha_atual"), bruto.get("senha_nova"))
    if msg:
        return JSONResponse({"erro": msg}, status_code=400)
    return JSONResponse({"ok": True})


async def auth_meus_dados(request: Request):
    if not _escrita_permitida(request):
        return PlainTextResponse("Pedido recusado.", status_code=403)
    user = _usuario(request)
    if not user:
        return JSONResponse({"erro": "Faça login."}, status_code=401)
    bruto, erro = await _ler_json(request)
    if erro:
        return erro
    msg = persistencia.atualizar_usuario(
        user["login"],
        email=bruto.get("email"),
        telefone=bruto.get("telefone"),
        quem=user["login"],
    )
    if msg:
        return JSONResponse({"erro": msg}, status_code=400)
    return JSONResponse(
        {
            "ok": True,
            "email": (bruto.get("email") or "").strip(),
            "telefone": (bruto.get("telefone") or "").strip(),
        }
    )


async def auth_prefs(request: Request):
    if not _escrita_permitida(request):
        return PlainTextResponse("Pedido recusado.", status_code=403)
    user = _usuario(request)
    if not user:
        return JSONResponse({"erro": "Faça login."}, status_code=401)
    bruto, erro = await _ler_json(request)
    if erro:
        return erro
    persistencia.salvar_preferencias(
        user["login"],
        sons=bruto.get("sons"),
        onboarding_ok=bruto.get("onboarding_ok"),
    )
    return JSONResponse({"ok": True, "prefs": persistencia.preferencias(user["login"])})


async def estoque_qr(request: Request):
    if not _escrita_permitida(request):
        return PlainTextResponse("Pedido recusado.", status_code=403)
    user = _usuario(request)
    if not user:
        return JSONResponse({"erro": "Faça login."}, status_code=401)
    if not papeis.pode_estoque_escrever(user["perfil"]):
        return JSONResponse({"erro": "Seu perfil não dá baixa no estoque."}, status_code=403)
    bruto, erro = await _ler_json(request)
    if erro:
        return erro
    est = persistencia.ler_estado()
    err, ok_msg = telas_extra.mensagem_baixa_qr(est, bruto.get("codigo") or "", bruto.get("quantidade") or 1)
    if err:
        return JSONResponse({"erro": err}, status_code=400)
    est["pagina"] = "Baixa QR"
    persistencia.salvar_estado(est)
    try:
        _alertas_estoque_email(est)
    except Exception:
        pass
    return JSONResponse({"ok": True, "aviso": ok_msg})


async def export_csv(request: Request):
    user = _usuario(request)
    if not user:
        return JSONResponse({"erro": "Faça login."}, status_code=401)
    tipo = (request.query_params.get("tipo") or "meta").strip().casefold()
    est = persistencia.ler_estado()
    if tipo == "estoque":
        corpo = exportacoes.csv_estoque(est)
    elif tipo == "custos":
        corpo = exportacoes.csv_custos(est)
    else:
        corpo = exportacoes.csv_meta(persistencia.listar_producao(366), int(est.get("meta_dia") or 0))
        tipo = "meta"
    nome = exportacoes.nome_arquivo(tipo)
    return Response(
        corpo.encode("utf-8"),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{nome}"'},
    )


async def pdf_precos(request: Request):
    if not _escrita_permitida(request):
        return PlainTextResponse("Pedido recusado.", status_code=403)
    user = _usuario(request)
    if not user:
        return JSONResponse({"erro": "Faça login."}, status_code=401)
    est = persistencia.ler_estado()
    conteudo = pdfrel.montar_precos(est, user.get("nome") or user.get("login") or "usuário")
    return Response(
        conteudo,
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="punx-precos.pdf"'},
    )


async def pdf_semanal(request: Request):
    if not _escrita_permitida(request):
        return PlainTextResponse("Pedido recusado.", status_code=403)
    user = _usuario(request)
    if not user:
        return JSONResponse({"erro": "Faça login."}, status_code=401)
    hoje = hoje_local()
    inicio = hoje - timedelta(days=hoje.weekday())
    fim = inicio + timedelta(days=6)
    mapa = {x["dia"]: x for x in persistencia.listar_producao(21)}
    lancamentos = []
    d = inicio
    while d <= fim:
        item = mapa.get(d.isoformat())
        if item:
            lancamentos.append(item)
        d += timedelta(days=1)
    est = persistencia.ler_estado()
    titulo = f"Semana {inicio.strftime('%d/%m')}–{fim.strftime('%d/%m/%Y')}"
    conteudo = pdfrel.montar_semanal(
        lancamentos,
        int(est.get("meta_dia") or 0),
        user.get("nome") or user.get("login") or "usuário",
        titulo,
    )
    return Response(
        conteudo,
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="punx-producao-semanal.pdf"'},
    )


async def dashboard_tv(request: Request):
    user = _usuario(request)
    if not user:
        return HTMLResponse(
            "<!DOCTYPE html><html lang='pt-BR'><body style='font-family:sans-serif;padding:40px'>"
            "<h1>PUNX TV</h1><p>Faça login no painel e abra esta página de novo.</p>"
            "<p><a href='/'>Ir para o login</a></p></body></html>",
            status_code=401,
        )
    est = persistencia.ler_estado()
    meta = int(est.get("meta_dia") or 0)
    prev = telas_extra.previsao_mes(meta)
    alertas = []
    for nome, pecas, _ in modelo.capacidades(est):
        if pecas is not None and pecas <= 2:
            alertas.append(f"Estoque baixo: {nome} ({formato.inteiro(pecas)} peç.)")
    return HTMLResponse(telas_extra.html_tv(est, meta, prev, alertas))


async def service_worker(_request: Request):
    caminho = ASSETS / "sw.js"
    if not caminho.is_file():
        return PlainTextResponse("// sw ausente", status_code=404)
    return Response(
        caminho.read_text(encoding="utf-8"),
        media_type="application/javascript",
        headers={"Cache-Control": "no-cache", "Service-Worker-Allowed": "/"},
    )


def _base_url(request: Request) -> str:
    env = (os.environ.get("PUBLIC_BASE_URL") or "").strip().rstrip("/")
    if env:
        return env
    return str(request.base_url).rstrip("/")


async def auth_esqueci(request: Request):
    if not _escrita_permitida(request):
        return PlainTextResponse("Pedido recusado.", status_code=403)
    persistencia.iniciar()
    bruto, erro = await _ler_json(request)
    if erro:
        return erro
    # Resposta genérica para não revelar se o login existe.
    aviso = "Se a conta existir e tiver e-mail, enviamos o link de redefinição."
    user = persistencia.buscar_usuario_por_login_ou_email(bruto.get("ident") or "")
    if user and user.get("email"):
        token = persistencia.criar_token_reset(user["login"])
        link = f"{_base_url(request)}/redefinir?token={token}"
        emailer.enviar(
            [user["email"]],
            "PUNX FIGHT · redefinir senha",
            f"Olá, {user.get('nome') or user['login']}.\n\n"
            f"Para criar uma nova senha, abra este link (válido por 2 horas):\n{link}\n\n"
            "Se você não pediu isso, ignore este e-mail.",
        )
    elif user and not user.get("email"):
        return JSONResponse(
            {"erro": "Esta conta não tem e-mail cadastrado. Peça ao admin para incluir."},
            status_code=400,
        )
    return JSONResponse({"ok": True, "aviso": aviso})


async def auth_redefinir(request: Request):
    if not _escrita_permitida(request):
        return PlainTextResponse("Pedido recusado.", status_code=403)
    persistencia.iniciar()
    bruto, erro = await _ler_json(request)
    if erro:
        return erro
    msg = persistencia.consumir_token_reset(bruto.get("token") or "", bruto.get("senha_nova") or "")
    if msg:
        return JSONResponse({"erro": msg}, status_code=400)
    return JSONResponse({"ok": True, "aviso": "Senha atualizada. Entre com a nova senha."})


async def auth_permissoes(request: Request):
    if not _escrita_permitida(request):
        return PlainTextResponse("Pedido recusado.", status_code=403)
    user = _usuario(request)
    if not user:
        return JSONResponse({"erro": "Faça login."}, status_code=401)
    if user["perfil"] != "admin":
        return JSONResponse({"erro": "Só o administrador altera permissões de tela."}, status_code=403)
    bruto, erro = await _ler_json(request)
    if erro:
        return erro
    msg = persistencia.salvar_matriz_permissoes(bruto.get("matriz") or {})
    if msg:
        return JSONResponse({"erro": msg}, status_code=400)
    return JSONResponse({"ok": True, "matriz": persistencia.matriz_permissoes()})


async def pagina_redefinir(request: Request):
    token = (request.query_params.get("token") or "").strip()
    html = f"""<!DOCTYPE html><html lang="pt-BR"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Redefinir senha · PUNX</title>
<link href="https://fonts.googleapis.com/css2?family=Oswald:wght@700&family=Source+Sans+3:wght@400;600&display=swap" rel="stylesheet">
<style>
body{{margin:0;min-height:100vh;display:grid;place-items:center;font-family:"Source Sans 3",sans-serif;
background:#111;color:#111;padding:20px}}
.card{{width:min(400px,100%);background:#f7f2ec;border-radius:16px;padding:24px;border:1px solid #333}}
h1{{font-family:Oswald,sans-serif;letter-spacing:.06em;text-transform:uppercase;margin:0 0 8px}}
input{{width:100%;padding:12px;border-radius:10px;border:1px solid #ccc;margin:8px 0 12px;font:inherit}}
button{{width:100%;padding:12px;border:0;border-radius:10px;background:#C8102E;color:#fff;font:inherit;font-weight:700;cursor:pointer}}
.msg{{min-height:1.2em;color:#C8102E;margin-top:10px}}
a{{color:#C8102E}}
</style></head><body><div class="card">
<h1>Nova senha</h1>
<p>PUNX FIGHT · escolha uma senha com pelo menos 3 caracteres.</p>
<input id="s1" type="password" placeholder="Nova senha" minlength="3">
<input id="s2" type="password" placeholder="Confirmar senha" minlength="3">
<button id="ok" type="button">Salvar senha</button>
<p class="msg" id="msg"></p>
<p><a href="/">Voltar ao login</a></p>
<p style="text-align:center;color:#8a7b6c;font-size:.85rem;margin-top:18px">Dev - Kaique Santos</p>
</div>
<script>
const token = {json.dumps(token)};
document.getElementById("ok").onclick = async () => {{
  const s1 = document.getElementById("s1").value || "";
  const s2 = document.getElementById("s2").value || "";
  const msg = document.getElementById("msg");
  if (s1 !== s2) {{ msg.textContent = "As senhas não conferem."; return; }}
  const r = await fetch("/auth/redefinir", {{
    method:"POST", credentials:"same-origin",
    headers:{{"Content-Type":"application/json"}},
    body: JSON.stringify({{ token, senha_nova: s1 }})
  }});
  const p = await r.json().catch(() => ({{}}));
  if (!r.ok) {{ msg.textContent = p.erro || "Não atualizei."; return; }}
  msg.style.color = "#1F7A4C";
  msg.textContent = p.aviso || "Senha atualizada.";
  setTimeout(() => location.href = "/", 1200);
}};
</script></body></html>"""
    return HTMLResponse(html)


async def cron_backup(request: Request):
    # Autenticado (admin) ou segredo de cron no Railway.
    if not _escrita_permitida(request):
        return PlainTextResponse("Pedido recusado.", status_code=403)
    persistencia.iniciar()
    segredo = (os.environ.get("FABRICA_CRON_SECRET") or "").strip()
    header = (request.headers.get("x-cron-secret") or "").strip()
    user = _usuario(request)
    forcar = False
    try:
        bruto = await request.json()
        forcar = bool(bruto.get("forcar"))
    except Exception:
        forcar = request.query_params.get("forcar") in {"1", "true"}
    if user and user.get("perfil") == "admin":
        forcar = True
    elif segredo and header and header == segredo:
        forcar = True
    elif not (user and user.get("perfil") == "admin"):
        return JSONResponse({"erro": "Não autorizado."}, status_code=401)
    ok, msg = backup_semanal.executar_agora(forcar=forcar)
    if ok:
        return JSONResponse({"ok": True, "aviso": msg})
    return JSONResponse({"erro": msg}, status_code=400)


app = Starlette(
    routes=[
        Route("/", inicio),
        Route("/redefinir", pagina_redefinir),
        Route("/calcular", calcular, methods=["POST"]),
        Route("/pdf", gerar_pdf, methods=["POST"]),
        Route("/pdf/precos", pdf_precos, methods=["POST"]),
        Route("/pdf/semanal", pdf_semanal, methods=["POST"]),
        Route("/export/csv", export_csv, methods=["GET"]),
        Route("/tv", dashboard_tv),
        Route("/sw.js", service_worker),
        Route("/auth/status", auth_status, methods=["POST"]),
        Route("/auth/me", auth_me, methods=["POST"]),
        Route("/auth/setup", auth_setup, methods=["POST"]),
        Route("/auth/login", auth_login, methods=["POST"]),
        Route("/auth/logout", auth_logout, methods=["POST"]),
        Route("/auth/usuarios", auth_usuarios, methods=["POST"]),
        Route("/auth/usuarios/atualizar", auth_usuarios_atualizar, methods=["POST"]),
        Route("/auth/senha", auth_senha, methods=["POST"]),
        Route("/auth/meus-dados", auth_meus_dados, methods=["POST"]),
        Route("/auth/prefs", auth_prefs, methods=["POST"]),
        Route("/auth/esqueci", auth_esqueci, methods=["POST"]),
        Route("/auth/redefinir", auth_redefinir, methods=["POST"]),
        Route("/auth/permissoes", auth_permissoes, methods=["POST"]),
        Route("/producao/lancar", producao_lancar, methods=["POST"]),
        Route("/producao/apagar", producao_apagar, methods=["POST"]),
        Route("/estoque/qr", estoque_qr, methods=["POST"]),
        Route("/cron/backup", cron_backup, methods=["POST", "GET"]),
        Route("/saude", saude),
        Mount("/assets", StaticFiles(directory=str(ASSETS)), name="assets"),
    ]
)
