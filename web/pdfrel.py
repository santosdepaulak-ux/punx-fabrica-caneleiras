"""PDF da tela atual (fpdf2 + DejaVu para acentos)."""

from __future__ import annotations

from datetime import datetime
from io import BytesIO
from pathlib import Path

from fpdf import FPDF

import calculos
import estado as modelo
import formato

FONTES = Path(__file__).resolve().parent / "assets" / "fontes"


class Relatorio(FPDF):
    def __init__(self, empresa: str, usuario: str):
        super().__init__(format="A4")
        self.empresa = empresa
        self.usuario = usuario
        self.set_auto_page_break(auto=True, margin=16)
        regular = FONTES / "DejaVuSans.ttf"
        bold = FONTES / "DejaVuSans-Bold.ttf"
        if regular.is_file():
            self.add_font("DejaVu", "", str(regular))
            self.add_font("DejaVu", "B", str(bold if bold.is_file() else regular))
            self.fonte = "DejaVu"
        else:
            self.fonte = "Helvetica"

    def header(self):
        self.set_font(self.fonte, "B", 12)
        self.set_text_color(200, 16, 46)
        self.cell(0, 8, self.empresa, new_x="LMARGIN", new_y="NEXT")
        self.set_font(self.fonte, "", 9)
        self.set_text_color(107, 107, 107)
        agora = datetime.now().strftime("%d/%m/%Y %H:%M")
        self.cell(0, 5, f"Gerado por {self.usuario} · {agora}", new_x="LMARGIN", new_y="NEXT")
        self.ln(4)

    def footer(self):
        self.set_y(-12)
        self.set_font(self.fonte, "", 8)
        self.set_text_color(107, 107, 107)
        self.cell(0, 8, f"Página {self.page_no()}", align="C")

    def titulo(self, texto: str):
        self.set_font(self.fonte, "B", 14)
        self.set_text_color(17, 17, 17)
        self.cell(0, 10, texto, new_x="LMARGIN", new_y="NEXT")
        self.ln(2)

    def nota(self, texto: str):
        self.set_x(self.l_margin)
        self.set_font(self.fonte, "", 9)
        self.set_text_color(107, 107, 107)
        self.multi_cell(self.epw, 5, texto)
        self.ln(2)

    def tabela(self, colunas, linhas, larguras=None):
        if not linhas:
            self.nota("Sem dados lançados.")
            return
        n = len(colunas)
        if not larguras:
            larguras = [self.epw / n] * n
        self.set_font(self.fonte, "B", 8)
        self.set_fill_color(17, 17, 17)
        self.set_text_color(255, 255, 255)
        for i, col in enumerate(colunas):
            self.cell(larguras[i], 7, str(col)[:40], border=0, fill=True)
        self.ln()
        self.set_font(self.fonte, "", 8)
        self.set_text_color(17, 17, 17)
        fill = False
        for linha in linhas:
            self.set_fill_color(253, 236, 234) if fill else self.set_fill_color(255, 255, 255)
            for i, cel in enumerate(linha):
                self.cell(larguras[i], 6, str(cel)[:42], border=0, fill=True)
            self.ln()
            fill = not fill
        self.ln(3)


def _v(valor, tipo="moeda"):
    if valor is None:
        return "—"
    if tipo == "moeda":
        return formato.moeda(valor)
    if tipo == "%":
        return formato.percentual(valor)
    if tipo == "int":
        return formato.inteiro(valor)
    return formato.medida(valor)


def montar(est: dict, usuario: str) -> bytes:
    pdf = Relatorio("PUNX FIGHT · Caneleiras", usuario or "usuário")
    pagina = est.get("pagina") or "Painel"
    pdf.add_page()
    pdf.titulo(pagina)

    if pagina == "Custos fixos":
        total = modelo.fixo_mes(est)
        linhas = [
            [l["descricao"] or "—", _v(l["valor"])]
            for l in est.get("custos") or []
            if (l.get("descricao") or "").strip() or l.get("valor") is not None
        ]
        pdf.tabela(["Descrição", "Valor mensal (R$)"], linhas, [120, 60])
        pdf.nota(f"Total do mês: {_v(total)} · Dias de rateio: {_v(est.get('dias_mes'), 'int')}")

    elif pagina in ("Mercado Livre", "Shopee"):
        canal = "ml" if pagina == "Mercado Livre" else "shopee"
        com = est["comissao_ml"] if canal == "ml" else est["comissao_shopee"]
        taxa = 0 if canal == "ml" else est["taxa_fixa_shopee"]
        detalhes, totais = modelo.vendas(est.get(canal) or [], com, taxa)
        linhas = []
        for item in detalhes:
            linhas.append(
                [
                    item.get("nome") or "—",
                    _v(item.get("quantidade"), "int"),
                    _v(item.get("preco")),
                    _v(item.get("faturamento")),
                    _v(item.get("comissao_total")),
                ]
            )
        pdf.tabela(["Produto", "Qtd", "Preço", "Faturamento", "Comissão"], linhas, [55, 20, 30, 35, 35])
        pdf.nota(
            f"Itens {_v(totais['itens'], 'int')} · Faturado {_v(totais['faturamento'])} · "
            f"Comissões {_v(totais['comissao'])} · Ticket {_v(totais['ticket'])}"
        )

    elif pagina == "Estoque":
        linhas_t = []
        for t in est.get("tecidos") or []:
            area = calculos.area_peca(t.get("largura"), t.get("comprimento"))
            pecas = calculos.pecas_possiveis(t.get("estoque"), area)
            linhas_t.append([t.get("material") or "—", _v(area, "m"), _v(t.get("estoque"), "m"), _v(pecas, "int")])
        pdf.titulo("Tecidos")
        pdf.tabela(["Material", "Área/peça", "Estoque m²", "Peças"], linhas_t, [60, 35, 40, 30])
        linhas_o = []
        for o in est.get("outros") or []:
            pecas = calculos.pecas_possiveis(o.get("estoque"), o.get("consumo"))
            linhas_o.append([o.get("material") or "—", _v(o.get("consumo"), "m"), _v(o.get("estoque"), "m"), _v(pecas, "int")])
        pdf.titulo("Outros materiais")
        pdf.tabela(["Material", "Consumo/peça", "Estoque", "Peças"], linhas_o, [60, 40, 40, 30])
        caps = modelo.capacidades(est)
        menor, nomes = calculos.gargalo([(n, p) for n, p, _ in caps])
        pdf.nota(f"Ainda possíveis: {_v(menor, 'int')} · Gargalo: {calculos.juntar_nomes(nomes) or '—'}")

    elif pagina == "Gestão":
        custos = modelo.custos(est)
        pdf.tabela(
            ["Indicador", "Valor"],
            [
                ["Custo por caneleira", _v(custos["total_peca"])],
                ["Fixo do mês", _v(custos["fixo_mes"])],
                ["Produção do dia", _v(est.get("producao_dia"), "int")],
                ["Margem", _v(est.get("margem"), "%")],
            ],
            [90, 70],
        )
        alertas = _alertas(est)
        pdf.nota("Alertas: " + ("; ".join(alertas) if alertas else "nenhum alerta no momento."))

    else:
        # Painel
        custos = modelo.custos(est)
        pdf.tabela(
            ["Indicador", "Valor"],
            [
                ["Custo total por caneleira", _v(custos["total_peca"])],
                ["Fixo / dia", _v(custos["fixo_dia"])],
                ["Materiais / dia", _v(custos["materiais_dia"])],
                ["Produção do dia", _v(est.get("producao_dia"), "int")],
                ["Margem", _v(est.get("margem"), "%")],
            ],
            [100, 60],
        )
        ml = calculos.preco_venda(custos["total_peca"], est["margem"], est["comissao_ml"], 0, "ml")
        sh = calculos.preco_venda(
            custos["total_peca"], est["margem"], est["comissao_shopee"], est["taxa_fixa_shopee"], "shopee"
        )
        di = calculos.preco_venda(custos["total_peca"], est["margem"], 0, 0, "direta")
        pdf.titulo("Preços sugeridos")
        pdf.tabela(
            ["Canal", "Preço", "Obs."],
            [
                ["Mercado Livre", _v(ml[0]) if not ml[3] else "—", ml[3] or ""],
                ["Shopee", _v(sh[0]) if not sh[3] else "—", sh[3] or ""],
                ["Venda direta", _v(di[0]) if not di[3] else "—", di[3] or ""],
            ],
            [45, 35, 90],
        )

    buf = BytesIO()
    pdf.output(buf)
    return buf.getvalue()


def _alertas(est: dict) -> list[str]:
    avisos = []
    limiar = 2
    for nome, pecas, _consumo in modelo.capacidades(est):
        if pecas is not None and pecas <= limiar:
            avisos.append(f"estoque baixo: {nome} ({formato.inteiro(pecas)} peç.)")
    margem = float(est.get("margem") or 0)
    if margem + float(est.get("comissao_ml") or 0) >= 100:
        avisos.append("margem + comissão ML ≥ 100%")
    if margem + float(est.get("comissao_shopee") or 0) >= 100:
        avisos.append("margem + comissão Shopee ≥ 100%")
    if not est.get("producao_dia"):
        avisos.append("produção do dia vazia")
    return avisos


def montar_precos(est: dict, usuario: str) -> bytes:
    custos = modelo.custos(est)
    custo = custos["total_peca"]
    ml = calculos.preco_venda(custo, est["margem"], est["comissao_ml"], 0, "Mercado Livre")
    shopee = calculos.preco_venda(
        custo, est["margem"], est["comissao_shopee"], est["taxa_fixa_shopee"], "Shopee"
    )
    direta = calculos.preco_venda(custo, est["margem"], 0, 0, "venda direta")
    pdf = Relatorio("PUNX FIGHT · Tabela de preços", usuario or "usuário")
    pdf.add_page()
    pdf.titulo("Preço sugerido por canal")
    pdf.nota(
        f"Custo por caneleira: {_v(custo)}. Margem: {_v(est.get('margem'), '%')}. "
        "Valores para impressão no chão / comercial."
    )
    pdf.tabela(
        ["Canal", "Preço sugerido", "Comissão/taxa", "Lucro unit.", "Fórmula"],
        [
            [
                "Mercado Livre",
                _v(ml[0]),
                _v(est.get("comissao_ml"), "%"),
                _v(ml[1]),
                "custo ÷ (1 − margem − comissão)",
            ],
            [
                "Shopee",
                _v(shopee[0]),
                f"{_v(est.get('comissao_shopee'), '%')} + {_v(est.get('taxa_fixa_shopee'))}",
                _v(shopee[1]),
                "(custo + taxa) ÷ (1 − margem − comissão)",
            ],
            ["Venda direta", _v(direta[0]), "—", _v(direta[1]), "custo ÷ (1 − margem)"],
        ],
        [32, 32, 42, 28, 56],
    )
    buf = BytesIO()
    pdf.output(buf)
    return buf.getvalue()


def montar_semanal(lancamentos: list[dict], meta_dia: int, usuario: str, titulo: str) -> bytes:
    pdf = Relatorio("PUNX FIGHT · Produção semanal", usuario or "usuário")
    pdf.add_page()
    pdf.titulo(titulo)
    total = sum(int(x.get("quantidade") or 0) for x in lancamentos)
    bateu = sum(1 for x in lancamentos if meta_dia > 0 and int(x.get("quantidade") or 0) >= meta_dia)
    pdf.nota(
        f"Total produzido: {formato.inteiro(total)} · Dias no alvo: {formato.inteiro(bateu)}/"
        f"{formato.inteiro(len(lancamentos))} · Meta diária: {formato.inteiro(meta_dia) if meta_dia else '—'}"
    )
    linhas = []
    for item in lancamentos:
        qtd = int(item.get("quantidade") or 0)
        linhas.append(
            [
                item.get("dia"),
                formato.inteiro(qtd),
                formato.inteiro(meta_dia) if meta_dia else "—",
                "Sim" if meta_dia > 0 and qtd >= meta_dia else "Não",
                item.get("login") or "",
                (item.get("observacao") or "")[:30],
            ]
        )
    pdf.tabela(
        ["Dia", "Qtd", "Meta", "Bateu", "Quem", "Obs."],
        linhas,
        [28, 18, 18, 18, 28, 80],
    )
    buf = BytesIO()
    pdf.output(buf)
    return buf.getvalue()
