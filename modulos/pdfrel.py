"""PDFs com acento, logo e tabelas. Arquivos vão para a pasta relatorios/."""

from __future__ import annotations

from datetime import date, datetime
from pathlib import Path

from fpdf import FPDF

from modulos import banco, calculos
from modulos.caminhos import FONTES, RELATORIOS, logo_arquivo
from modulos.formato import inteiro, medida, moeda, percentual_de_decimal

FONTE = FONTES / "DejaVuSans.ttf"
FONTE_NEGRITO = FONTES / "DejaVuSans-Bold.ttf"


class Relatorio(FPDF):
    def __init__(self, empresa: str, usuario: str):
        super().__init__(format="A4")
        self.empresa = empresa
        self.usuario_nome = usuario
        self.add_font("DejaVu", "", str(FONTE))
        self.add_font("DejaVu", "B", str(FONTE_NEGRITO))
        self.set_auto_page_break(auto=True, margin=16)
        self.alias_nb_pages()

    def header(self):
        logo = logo_arquivo()
        if logo is not None:
            self.image(str(logo), 10, 8, 22)
            self.set_xy(36, 10)
        else:
            self.set_fill_color(200, 16, 46)
            self.rect(10, 10, 22, 12, style="F")
            self.set_xy(36, 10)
        self.set_text_color(17, 17, 17)
        self.set_font("DejaVu", "B", 12)
        self.cell(0, 6, self.empresa, ln=1)
        self.set_x(36 if logo is not None else 36)
        self.set_font("DejaVu", "", 9)
        self.set_text_color(80, 80, 80)
        self.cell(
            0,
            5,
            f"{datetime.now().strftime('%d/%m/%Y %H:%M')}  ·  Gerado por {self.usuario_nome}",
            ln=1,
        )
        self.ln(4)
        self.set_text_color(17, 17, 17)

    def footer(self):
        self.set_y(-12)
        self.set_font("DejaVu", "", 8)
        self.set_text_color(107, 107, 107)
        self.cell(0, 6, f"Página {self.page_no()}/{{nb}}", align="R")


def _larguras(qtd: int) -> list[float]:
    util = 190
    return [util / qtd] * qtd


def _tabela(pdf: Relatorio, colunas: list[str], linhas: list[list[str]], rodape=None) -> None:
    larguras = _larguras(len(colunas))
    pdf.set_font("DejaVu", "B", 8)
    pdf.set_fill_color(17, 17, 17)
    pdf.set_text_color(255, 255, 255)
    for texto, largura in zip(colunas, larguras):
        pdf.cell(largura, 7, str(texto)[:32], border=0, fill=True)
    pdf.ln()
    pdf.set_text_color(17, 17, 17)
    pdf.set_font("DejaVu", "", 8)
    if not linhas:
        pdf.cell(190, 8, "Sem dados lançados", ln=1)
        return
    for linha in linhas:
        if pdf.get_y() > 270:
            pdf.add_page()
        for texto, largura in zip(linha, larguras):
            pdf.cell(largura, 7, str(texto)[:32], border="B")
        pdf.ln()
    if rodape:
        pdf.set_font("DejaVu", "B", 8)
        for texto, largura in zip(rodape, larguras):
            pdf.cell(largura, 7, str(texto)[:32], border=0)
        pdf.ln()


def _secao_fixos():
    dias = banco.config_int("dias_mes", 30)
    linhas = []
    total = 0.0
    for item in banco.listar_fixos():
        if item["valor"] is not None:
            total += float(item["valor"])
        linhas.append([item["descricao"] or "—", moeda(item["valor"])])
    por_dia = None if dias <= 0 else total / dias
    return {
        "titulo": "Custos fixos",
        "colunas": ["Descrição", "Valor mensal"],
        "linhas": linhas,
        "rodape": ["Total do mês", moeda(total)],
        "notas": [f"Gasto fixo por dia: {moeda(por_dia)} ({dias} dias)."],
    }


def _secao_ml():
    comissao = banco.config_float("comissao_ml", 0.105)
    detalhes = []
    for item in banco.listar_produtos("produtos_ml"):
        venda = calculos.venda_linha(item["quantidade"], item["preco"], comissao, 0)
        venda["quantidade"] = item["quantidade"]
        venda["nome"] = item["nome"]
        venda["preco"] = item["preco"]
        detalhes.append(venda)
    totais = calculos.totais_vendas(detalhes)
    linhas = [
        [
            item["nome"] or "—",
            inteiro(item["quantidade"]),
            moeda(item["preco"]),
            moeda(item["faturamento"]),
            moeda(item["comissao_total"]),
        ]
        for item in detalhes
    ]
    return {
        "titulo": "Mercado Livre",
        "colunas": ["Produto", "Qtd", "Preço", "Faturamento", "Comissão"],
        "linhas": linhas,
        "rodape": ["Total", inteiro(totais["itens"]), "—", moeda(totais["faturamento"]), moeda(totais["comissao"])],
        "notas": [f"Comissão {percentual_de_decimal(comissao)}. Ticket médio {moeda(totais['ticket'])}."],
    }


def _secao_shopee():
    faixa = banco.faixa_atual()
    comissao = banco.config_float("comissao_shopee", faixa["comissao"])
    taxa = banco.config_float("taxa_shopee", faixa["taxa"])
    detalhes = []
    for item in banco.listar_produtos("produtos_shopee"):
        venda = calculos.venda_linha(item["quantidade"], item["preco"], comissao, taxa)
        venda.update(quantidade=item["quantidade"], nome=item["nome"], preco=item["preco"])
        detalhes.append(venda)
    totais = calculos.totais_vendas(detalhes)
    linhas = [
        [
            item["nome"] or "—",
            inteiro(item["quantidade"]),
            moeda(item["preco"]),
            moeda(item["faturamento"]),
            moeda(item["comissao_total"]),
        ]
        for item in detalhes
    ]
    return {
        "titulo": "Shopee",
        "colunas": ["Produto", "Qtd", "Preço", "Faturamento", "Comissão"],
        "linhas": linhas,
        "rodape": ["Total", inteiro(totais["itens"]), "—", moeda(totais["faturamento"]), moeda(totais["comissao"])],
        "notas": [
            f"Comissão {percentual_de_decimal(comissao)} e taxa fixa {moeda(taxa)} por item. Ticket {moeda(totais['ticket'])}."
        ],
    }


def _secao_producao():
    custos = banco.custos_atuais()
    linhas = []
    for item in banco.listar_materiais():
        custo = None
        if item["consumo"] is not None and item["custo_unitario"] is not None:
            custo = float(item["consumo"]) * float(item["custo_unitario"])
        linhas.append(
            [
                item["material"] or "—",
                medida(item["consumo"]),
                item["unidade"] or "—",
                moeda(item["custo_unitario"]),
                moeda(custo),
            ]
        )
    return {
        "titulo": "Produção e custos do dia",
        "colunas": ["Material", "Consumo", "Unidade", "Custo unitário", "Custo no dia"],
        "linhas": linhas,
        "rodape": ["Total de materiais", "—", "—", "—", moeda(custos["materiais_dia"])],
        "notas": [
            f"Custo por caneleira: {moeda(custos['total_peca'])}.",
            f"Fixo do mês {moeda(custos['fixo_mes'])} · fixo do dia {moeda(custos['fixo_dia'])}.",
        ],
    }


def _secao_estoque():
    linhas = []
    for item in banco.listar_tecidos():
        area = calculos.area_peca(item["largura"], item["comprimento"])
        pecas = calculos.pecas_possiveis(item["estoque_m2"], area)
        linhas.append([item["material"] or "—", medida(area), medida(item["estoque_m2"]), inteiro(pecas)])
    for item in banco.listar_outros():
        pecas = calculos.pecas_possiveis(item["estoque"], item["consumo"])
        linhas.append([item["material"] or "—", medida(item["consumo"]), medida(item["estoque"]), inteiro(pecas)])
    return {
        "titulo": "Estoque",
        "colunas": ["Material", "Uso por peça", "Estoque", "Caneleiras"],
        "linhas": linhas,
        "rodape": None,
        "notas": ["Peça de 50 cm × 45 cm, área 0,225 m². Caneleiras possíveis são um número inteiro."],
    }


def _secao_vendas():
    linhas = []
    for item in banco.listar_vendas():
        linhas.append(
            [
                item["data"],
                item["canal"],
                item["produto"] or "—",
                inteiro(item["quantidade"]),
                moeda(item["preco"]),
                moeda(item["comissao"]),
                moeda(item["lucro"]),
            ]
        )
    return {
        "titulo": "Vendas",
        "colunas": ["Data", "Canal", "Produto", "Qtd", "Preço", "Comissão", "Lucro"],
        "linhas": linhas,
        "rodape": None,
        "notas": [],
    }


def _secao_painel():
    custos = banco.custos_atuais()
    margem = banco.config_float("margem", 0.30)
    ml = calculos.preco_canal(custos["total_peca"], margem, banco.config_float("comissao_ml", 0.105), 0, "Mercado Livre")
    faixa = banco.faixa_atual()
    sh = calculos.preco_canal(
        custos["total_peca"],
        margem,
        banco.config_float("comissao_shopee", faixa["comissao"]),
        banco.config_float("taxa_shopee", faixa["taxa"]),
        "Shopee",
    )
    direta = calculos.preco_canal(custos["total_peca"], margem, 0, 0, "venda direta")
    medio = calculos.preco_medio([ml[0], sh[0], direta[0]])
    return {
        "titulo": "Painel geral",
        "colunas": ["Indicador", "Valor"],
        "linhas": [
            ["Custo por caneleira", moeda(custos["total_peca"])],
            ["Preço médio sugerido", moeda(medio)],
            ["Mercado Livre", ml[3] or moeda(ml[0])],
            ["Shopee", sh[3] or moeda(sh[0])],
            ["Venda direta", direta[3] or moeda(direta[0])],
            ["Custo do mês", moeda(custos["total_mes"])],
        ],
        "rodape": None,
        "notas": ["1 caneleira = 1 perna de 50 cm × 45 cm. 1 par = 2 pernas."],
    }


SECOES = {
    "painel": _secao_painel,
    "fixos": _secao_fixos,
    "ml": _secao_ml,
    "shopee": _secao_shopee,
    "producao": _secao_producao,
    "estoque": _secao_estoque,
    "vendas": _secao_vendas,
}

TODAS = ("painel", "fixos", "ml", "shopee", "producao", "estoque", "vendas")


def gerar(chaves: list[str], usuario: dict) -> tuple[Path, bytes]:
    RELATORIOS.mkdir(parents=True, exist_ok=True)
    pdf = Relatorio(banco.config_get("empresa", "Fábrica de caneleiras"), usuario.get("nome") or usuario.get("login"))
    for indice, chave in enumerate(chaves):
        secao = SECOES[chave]()
        pdf.add_page()
        pdf.set_font("DejaVu", "B", 14)
        pdf.set_text_color(17, 17, 17)
        pdf.cell(0, 10, secao["titulo"], ln=1)
        _tabela(pdf, secao["colunas"], secao["linhas"], secao.get("rodape"))
        pdf.ln(2)
        pdf.set_font("DejaVu", "", 9)
        for nota in secao.get("notas") or []:
            pdf.set_x(pdf.l_margin)
            pdf.multi_cell(pdf.epw, 5, nota)
    nome = "consolidado" if len(chaves) > 1 else chaves[0]
    caminho = RELATORIOS / f"{date.today().isoformat()}_{nome}.pdf"
    conteudo = bytes(pdf.output())
    caminho.write_bytes(conteudo)
    return caminho, conteudo
