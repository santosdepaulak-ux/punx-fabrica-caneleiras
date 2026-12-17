"""Cálculos da fábrica. Funções puras: não leem banco nem tela."""

from __future__ import annotations

import math


FAIXAS_SHOPEE = [
    ("Até R$ 79,99 — comissão 20% e taxa fixa R$ 4,50", 20.0, 4.50),
    ("De R$ 80,00 a R$ 99,99 — comissão 14% e taxa fixa R$ 16,00", 14.0, 16.00),
    ("De R$ 100,00 a R$ 199,99 — comissão 14% e taxa fixa R$ 20,00", 14.0, 20.00),
    ("Acima de R$ 200,00 — comissão 14% e taxa fixa R$ 26,00", 14.0, 26.00),
]
FAIXA_SHOPEE_PADRAO = FAIXAS_SHOPEE[2][0]

# A perna mede 50 cm × 45 cm. Em metros, para a área em m², isso é 0,50 × 0,45.
PECA_LARGURA_CM = 50.0
PECA_COMPRIMENTO_CM = 45.0
PECA_LARGURA_M = PECA_LARGURA_CM / 100.0
PECA_COMPRIMENTO_M = PECA_COMPRIMENTO_CM / 100.0
PECA_AREA_M2 = PECA_LARGURA_M * PECA_COMPRIMENTO_M

# Consumo de referência por perna. Uma caneleira, neste painel, é uma perna.
CONSUMO_REFERENCIA = (
    ("Courvin", 0.189, "m"),
    ("Espuma D33 (20 mm)", 0.132, "m"),
    ("EVA 5 mm", 0.183, "m"),
    ("Tecido acoplado", 0.189, "m"),
    ("Viés", 2.052, "m"),
    ("Velcro macho", 0.36, "m"),
    ("Velcro fêmea", 0.36, "m"),
    ("Cola de contato", 112.5, "g"),
)


def somar(valores) -> float:
    total = 0.0
    for valor in valores:
        if valor is not None:
            total += float(valor)
    return total


def custo_producao(fixo_mes, dias, custo_materiais_dia, producao) -> dict:
    fixo = 0.0 if fixo_mes is None else float(fixo_mes)
    materiais = 0.0 if custo_materiais_dia is None else float(custo_materiais_dia)
    if dias is None or float(dias) <= 0:
        fixo_dia = None
        total_dia = None
        total_mes = None
    else:
        fixo_dia = fixo / float(dias)
        total_dia = fixo_dia + materiais
        total_mes = total_dia * float(dias)

    producao_num = None if producao is None else float(producao)
    if producao_num is None or producao_num <= 0 or fixo_dia is None:
        material_peca = None
        fixo_peca = None
        total_peca = None
    else:
        material_peca = materiais / producao_num
        fixo_peca = fixo_dia / producao_num
        total_peca = material_peca + fixo_peca

    return {
        "fixo_mes": fixo,
        "fixo_dia": fixo_dia,
        "materiais_dia": materiais,
        "total_dia": total_dia,
        "total_mes": total_mes,
        "material_peca": material_peca,
        "fixo_peca": fixo_peca,
        "total_peca": total_peca,
    }


def calcular_venda(quantidade, preco, comissao_pct, taxa_fixa=0.0) -> dict:
    if quantidade is None or preco is None:
        return {
            "quantidade": quantidade,
            "preco": preco,
            "faturamento": None,
            "comissao_variavel": None,
            "comissao_fixa": None,
            "comissao_total": None,
        }
    faturamento = float(quantidade) * float(preco)
    variavel = faturamento * (float(comissao_pct) / 100.0)
    fixa = float(quantidade) * float(taxa_fixa)
    return {
        "quantidade": float(quantidade),
        "preco": float(preco),
        "faturamento": faturamento,
        "comissao_variavel": variavel,
        "comissao_fixa": fixa,
        "comissao_total": variavel + fixa,
    }


def totais_vendas(linhas) -> dict:
    itens = 0.0
    faturamento = 0.0
    comissao = 0.0
    variavel = 0.0
    fixa = 0.0
    alguma = False
    for linha in linhas:
        if linha["faturamento"] is None:
            continue
        alguma = True
        itens += float(linha["quantidade"])
        faturamento += float(linha["faturamento"])
        comissao += float(linha["comissao_total"])
        variavel += float(linha["comissao_variavel"] or 0.0)
        fixa += float(linha["comissao_fixa"] or 0.0)
    ticket = None if itens == 0 else faturamento / itens
    liquido = None if not alguma else faturamento - comissao
    if not alguma:
        faturamento = 0.0
        comissao = 0.0
        variavel = 0.0
        fixa = 0.0
    return {
        "itens": itens,
        "faturamento": faturamento,
        "comissao": comissao,
        "comissao_variavel": variavel,
        "comissao_fixa": fixa,
        "liquido": liquido,
        "ticket": ticket,
    }


def faixa_oficial(preco):
    """Faixa da Shopee pelo preço unitário. Devolve (rótulo, %, taxa) ou None."""
    if preco is None:
        return None
    valor = float(preco)
    if valor < 0:
        return None
    if valor <= 79.99:
        return FAIXAS_SHOPEE[0]
    if valor <= 99.99:
        return FAIXAS_SHOPEE[1]
    if valor <= 199.99:
        return FAIXAS_SHOPEE[2]
    return FAIXAS_SHOPEE[3]


def participacao(valor, total):
    if valor is None or total is None or float(total) <= 0:
        return None
    return float(valor) / float(total) * 100.0


def cobertura(pecas, producao_dia):
    """Dias inteiros de produção que o estoque ainda cobre, e a sobra de peças."""
    if pecas is None or producao_dia is None or float(producao_dia) <= 0:
        return None, None
    pecas_num = int(pecas)
    ritmo = int(float(producao_dia))
    if ritmo <= 0:
        return None, None
    return pecas_num // ritmo, pecas_num % ritmo


def previsao_mes(pecas, preco, margem_pct, comissao_pct=0.0, taxa_fixa=0.0, custo_peca=None):
    if pecas is None or preco is None or float(pecas) <= 0:
        return {
            "pecas": pecas,
            "faturamento": None,
            "comissao": None,
            "lucro": None,
            "custo": None,
            "liquido": None,
        }
    quantidade = float(pecas)
    venda = float(preco)
    faturamento = quantidade * venda
    comissao = quantidade * (venda * (float(comissao_pct) / 100.0) + float(taxa_fixa or 0.0))
    lucro = faturamento * (float(margem_pct) / 100.0)
    custo = None if custo_peca is None else quantidade * float(custo_peca)
    return {
        "pecas": quantidade,
        "faturamento": faturamento,
        "comissao": comissao,
        "lucro": lucro,
        "custo": custo,
        "liquido": faturamento - comissao,
    }


def novo_saldo(estoque, uso_por_peca, pecas):
    """Devolve (saldo novo, quanto faltou). None significa que a linha não muda."""
    if estoque is None or uso_por_peca is None or pecas is None:
        return None, None
    if float(pecas) <= 0 or float(uso_por_peca) < 0 or float(estoque) < 0:
        return None, None
    uso = float(uso_por_peca) * float(pecas)
    saldo = float(estoque) - uso
    if saldo < 0:
        return 0.0, abs(saldo)
    return saldo, 0.0


def consumo_referencia(nome: str):
    chave = " ".join(str(nome or "").casefold().split())
    for material, quantidade, unidade in CONSUMO_REFERENCIA:
        if material.casefold() == chave:
            return quantidade, unidade
    return None, None


def preco_venda(custo, margem_pct, comissao_pct=0.0, taxa_fixa=0.0, canal="venda direta"):
    """Preço a partir da margem sobre o preço de venda.

    Devolve (preço, lucro, comissão em R$, mensagem).
    Mensagem preenchida substitui os números.
    """
    if custo is None:
        return (
            None,
            None,
            None,
            "Informe a produção do dia, com pelo menos 1 caneleira, para calcular o preço.",
        )
    try:
        margem = float(margem_pct) / 100.0
        comissao = float(comissao_pct) / 100.0
        taxa = float(taxa_fixa or 0.0)
        custo_num = float(custo)
    except (TypeError, ValueError):
        return None, None, None, "Não foi possível ler a margem, a comissão ou o custo."

    if margem < 0 or margem > 1 or comissao < 0 or comissao > 1 or taxa < 0:
        return None, None, None, "Use percentuais entre 0% e 100% e taxa fixa igual ou maior que zero."

    if margem + comissao >= 1:
        if comissao == 0:
            return (
                None,
                None,
                None,
                "Não dá para calcular a venda direta: a margem precisa ser menor que 100%.",
            )
        return (
            None,
            None,
            None,
            f"Não dá para calcular o preço no canal {canal}: a margem e a comissão, somadas, precisam ficar abaixo de 100%.",
        )

    preco = (custo_num + taxa) / (1.0 - margem - comissao)
    lucro = preco * margem
    valor_comissao = preco * comissao + taxa
    return preco, lucro, valor_comissao, None


def area_peca(largura, comprimento):
    if largura is None or comprimento is None:
        return None
    if float(largura) < 0 or float(comprimento) < 0:
        return None
    return float(largura) * float(comprimento)


def pecas_possiveis(estoque, consumo_ou_area):
    if estoque is None or consumo_ou_area is None:
        return None
    consumo = float(consumo_ou_area)
    if consumo <= 0:
        return None
    if float(estoque) < 0:
        return None
    return int(math.floor((float(estoque) / consumo) + 1e-9))


def gargalo(itens):
    """itens: lista de (nome, peças ou None). Devolve (menor quantidade, nomes)."""
    validos = []
    for nome, quantidade in itens:
        if quantidade is None:
            continue
        rotulo = str(nome).strip() if nome is not None else ""
        validos.append((rotulo or "Sem nome", int(quantidade)))
    if not validos:
        return None, []
    menor = min(quantidade for _, quantidade in validos)
    nomes = [nome for nome, quantidade in validos if quantidade == menor]
    return menor, nomes


def juntar_nomes(nomes) -> str:
    if not nomes:
        return "—"
    if len(nomes) == 1:
        return nomes[0]
    if len(nomes) == 2:
        return f"{nomes[0]} e {nomes[1]}"
    return ", ".join(nomes[:-1]) + " e " + nomes[-1]


def _conferir():
    custos = custo_producao(300, 30, 20, 10)
    assert abs(custos["fixo_dia"] - 10) < 1e-9
    assert abs(custos["total_dia"] - 30) < 1e-9
    assert abs(custos["total_mes"] - 900) < 1e-9
    assert abs(custos["material_peca"] - 2) < 1e-9
    assert abs(custos["fixo_peca"] - 1) < 1e-9
    assert abs(custos["total_peca"] - 3) < 1e-9
    assert custo_producao(300, 30, 20, 0)["total_peca"] is None
    assert custo_producao(0, 30, 0, 0)["materiais_dia"] == 0

    preco, lucro, comissao, msg = preco_venda(10, 30, 10.5, 0, "Mercado Livre")
    assert msg is None
    assert abs((preco - comissao - lucro) - 10) < 1e-6

    preco_s, lucro_s, com_s, msg_s = preco_venda(10, 30, 14, 4.5, "Shopee")
    assert msg_s is None
    assert abs((preco_s - com_s - lucro_s) - 10) < 1e-6

    _, _, _, msg_d = preco_venda(10, 30, 0, 0, "venda direta")
    assert msg_d is None
    assert preco_venda(None, 30, 10.5)[3]
    assert preco_venda(10, 90, 15, 0, "Mercado Livre")[0] is None
    assert preco_venda(10, 100, 0, 0)[0] is None

    assert pecas_possiveis(1, 0.225) == 4
    assert pecas_possiveis(0.224, 0.225) == 0
    assert pecas_possiveis(None, 0.225) is None
    assert pecas_possiveis(10, 0) is None
    assert abs(area_peca(0.50, 0.45) - 0.225) < 1e-9
    assert area_peca(None, 0.189) is None

    menor, nomes = gargalo([("Courvin", 4), ("Viés", 0), ("Cola", None)])
    assert menor == 0 and nomes == ["Viés"]
    assert gargalo([("A", None)])[0] is None

    venda = calcular_venda(2, 50, 10, 0)
    assert venda["faturamento"] == 100
    assert abs(venda["comissao_total"] - 10) < 1e-9
    assert calcular_venda(None, 50, 10)["faturamento"] is None
    totais = totais_vendas([venda, calcular_venda(None, 10, 10)])
    assert totais["itens"] == 2
    assert totais["faturamento"] == 100
    assert abs(totais["ticket"] - 50) < 1e-9
    vazio = totais_vendas([calcular_venda(None, None, 10)])
    assert vazio["faturamento"] == 0 and vazio["ticket"] is None
    assert vazio["liquido"] is None
    assert abs(totais["liquido"] - 90) < 1e-9

    assert faixa_oficial(50)[1] == 20.0 and faixa_oficial(50)[2] == 4.50
    assert faixa_oficial(80)[2] == 16.00
    assert faixa_oficial(150)[2] == 20.00
    assert faixa_oficial(200)[2] == 26.00
    assert faixa_oficial(None) is None
    assert participacao(25, 100) == 25
    assert participacao(10, 0) is None
    assert cobertura(25, 10) == (2, 5)
    assert cobertura(4, 0) == (None, None)

    mes = previsao_mes(10, 20, 30, 10, 0, 10)
    assert abs(mes["faturamento"] - 200) < 1e-9
    assert abs(mes["comissao"] - 20) < 1e-9
    assert abs(mes["lucro"] - 60) < 1e-9
    assert abs(mes["liquido"] - 180) < 1e-9
    assert previsao_mes(0, 20, 30)["faturamento"] is None

    assert novo_saldo(10, 3, 2) == (4.0, 0.0)
    assert novo_saldo(5, 3, 2) == (0.0, 1.0)
    assert novo_saldo(None, 3, 2) == (None, None)
    assert consumo_referencia("Courvin") == (0.189, "m")
    assert consumo_referencia("  cola de contato ")[0] == 112.5
    assert consumo_referencia("Linha") == (None, None)


if __name__ == "__main__":
    _conferir()
    print("Cálculos conferidos.")
