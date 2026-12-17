"""Cálculos da fábrica. Não leem a tela nem o banco.

Uma caneleira, neste painel, é uma perna de 50 cm × 45 cm.
Em metros, a área é 0,50 × 0,45 = 0,225 m². Um par são duas pernas.
Percentuais entram como decimal: 30% é 0.30 e 10,50% é 0.105.
"""

from __future__ import annotations

import math

LARGURA_M = 0.50
COMPRIMENTO_M = 0.45
AREA_PECA = LARGURA_M * COMPRIMENTO_M

FAIXAS_PADRAO = [
    {"rotulo": "Até R$ 79,99", "ate": 79.99, "comissao": 0.20, "taxa": 4.50},
    {"rotulo": "De R$ 80,00 a R$ 99,99", "ate": 99.99, "comissao": 0.14, "taxa": 16.00},
    {"rotulo": "De R$ 100,00 a R$ 199,99", "ate": 199.99, "comissao": 0.14, "taxa": 20.00},
    {"rotulo": "Acima de R$ 200,00", "ate": None, "comissao": 0.14, "taxa": 26.00},
]


def somar(valores) -> float:
    total = 0.0
    for valor in valores:
        if valor is not None:
            total += float(valor)
    return total


def custo_producao(fixo_mes, dias, materiais_dia, producao):
    fixo = 0.0 if fixo_mes is None else float(fixo_mes)
    materiais = 0.0 if materiais_dia is None else float(materiais_dia)
    if dias is None or float(dias) <= 0:
        fixo_dia = total_dia = total_mes = None
    else:
        fixo_dia = fixo / float(dias)
        total_dia = fixo_dia + materiais
        total_mes = total_dia * float(dias)
    if producao is None or float(producao) <= 0 or fixo_dia is None:
        material_peca = fixo_peca = total_peca = None
    else:
        material_peca = materiais / float(producao)
        fixo_peca = fixo_dia / float(producao)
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


def preco_canal(custo, margem, comissao, taxa=0.0, canal="venda direta"):
    """Devolve (preço, lucro, comissão em R$, mensagem).

    Mensagem preenchida substitui o número. Margem e comissão são decimais.
    """
    if custo is None:
        return None, None, None, "Informe a produção do dia, com pelo menos 1 caneleira, para calcular o preço."
    try:
        margem_n = float(margem)
        comissao_n = float(comissao)
        taxa_n = float(taxa or 0)
        custo_n = float(custo)
    except (TypeError, ValueError):
        return None, None, None, "Não foi possível ler a margem, a comissão ou o custo."
    if margem_n < 0 or margem_n >= 1 or comissao_n < 0 or comissao_n >= 1 or taxa_n < 0:
        return None, None, None, "Use margem e comissão entre 0% e 100%, sem chegar a 100% na margem."
    if margem_n + comissao_n >= 1:
        return (
            None,
            None,
            None,
            f"Não dá para calcular o preço em {canal}: a margem e a comissão, somadas, precisam ficar abaixo de 100%.",
        )
    preco = (custo_n + taxa_n) / (1.0 - margem_n - comissao_n)
    lucro = preco * margem_n
    valor_comissao = preco * comissao_n + taxa_n
    return preco, lucro, valor_comissao, None


def venda_linha(quantidade, preco, comissao, taxa=0.0):
    if quantidade is None or preco is None:
        return {"faturamento": None, "comissao_variavel": None, "comissao_fixa": None, "comissao_total": None}
    faturamento = float(quantidade) * float(preco)
    variavel = faturamento * float(comissao)
    fixa = float(quantidade) * float(taxa or 0)
    return {
        "faturamento": faturamento,
        "comissao_variavel": variavel,
        "comissao_fixa": fixa,
        "comissao_total": variavel + fixa,
    }


def totais_vendas(linhas):
    itens = faturamento = comissao = variavel = fixa = 0.0
    alguma = False
    for linha in linhas:
        if linha["faturamento"] is None:
            continue
        alguma = True
        itens += float(linha["quantidade"])
        faturamento += float(linha["faturamento"])
        comissao += float(linha["comissao_total"])
        variavel += float(linha["comissao_variavel"] or 0)
        fixa += float(linha["comissao_fixa"] or 0)
    return {
        "itens": itens,
        "faturamento": faturamento if alguma else 0.0,
        "comissao": comissao if alguma else 0.0,
        "comissao_variavel": variavel if alguma else 0.0,
        "comissao_fixa": fixa if alguma else 0.0,
        "liquido": None if not alguma else faturamento - comissao,
        "ticket": None if itens == 0 else faturamento / itens,
    }


def area_peca(largura, comprimento):
    if largura is None or comprimento is None:
        return None
    if float(largura) < 0 or float(comprimento) < 0:
        return None
    return float(largura) * float(comprimento)


def pecas_possiveis(estoque, consumo):
    if estoque is None or consumo is None:
        return None
    if float(consumo) <= 0 or float(estoque) < 0:
        return None
    return int(math.floor(float(estoque) / float(consumo) + 1e-9))


def gargalo(itens):
    """itens: (nome, peças ou None). Devolve (menor, nomes)."""
    validos = []
    for nome, quantidade in itens:
        if quantidade is None:
            continue
        rotulo = str(nome).strip() or "Sem nome"
        validos.append((rotulo, int(quantidade)))
    if not validos:
        return None, []
    menor = min(qtd for _, qtd in validos)
    return menor, [nome for nome, qtd in validos if qtd == menor]


def juntar_nomes(nomes) -> str:
    if not nomes:
        return "—"
    if len(nomes) == 1:
        return nomes[0]
    if len(nomes) == 2:
        return f"{nomes[0]} e {nomes[1]}"
    return ", ".join(nomes[:-1]) + " e " + nomes[-1]


def comissao_ponderada(faturamento_ml, comissao_ml, faturamento_sh, comissao_sh):
    peso = float(faturamento_ml or 0) + float(faturamento_sh or 0)
    if peso <= 0:
        return None
    return (float(comissao_ml or 0) + float(comissao_sh or 0)) / peso


def preco_medio(precos):
    validos = [float(p) for p in precos if p is not None]
    if not validos:
        return None
    return sum(validos) / len(validos)


def _conferir():
    custos = custo_producao(3000, 30, 200, 10)
    assert abs(custos["fixo_dia"] - 100) < 1e-9
    assert abs(custos["material_peca"] - 20) < 1e-9
    assert abs(custos["fixo_peca"] - 10) < 1e-9
    assert abs(custos["total_peca"] - 30) < 1e-9
    assert custo_producao(3000, 30, 200, 0)["total_peca"] is None
    assert custo_producao(3000, 30, 200, None)["total_peca"] is None

    preco, lucro, comissao, msg = preco_canal(30, 0.30, 0.105, 0, "Mercado Livre")
    assert msg is None
    assert abs(preco - (30 / 0.595)) < 1e-9
    assert abs((preco - comissao - lucro) - 30) < 1e-6

    preco_s, lucro_s, com_s, msg_s = preco_canal(30, 0.30, 0.14, 20, "Shopee")
    assert msg_s is None
    assert abs(preco_s - ((30 + 20) / 0.56)) < 1e-9
    assert abs((preco_s - com_s - lucro_s) - 30) < 1e-6

    direto, _, _, msg_d = preco_canal(30, 0.30, 0, 0, "venda direta")
    assert msg_d is None and abs(direto - (30 / 0.70)) < 1e-9
    assert preco_canal(None, 0.30, 0.105)[3]
    assert preco_canal(30, 0.90, 0.15)[0] is None

    assert pecas_possiveis(1, AREA_PECA) == 4
    assert pecas_possiveis(0.2, AREA_PECA) == 0
    assert pecas_possiveis(None, AREA_PECA) is None
    assert abs(area_peca(0.50, 0.45) - 0.225) < 1e-9
    menor, nomes = gargalo([("Courvin", 4), ("Viés", 0), ("Cola", None)])
    assert menor == 0 and nomes == ["Viés"]
    linha = venda_linha(2, 50, 0.105, 0)
    assert linha["faturamento"] == 100
    assert abs(linha["comissao_total"] - 10.5) < 1e-9
    assert venda_linha(None, 50, 0.105)["faturamento"] is None
    assert comissao_ponderada(100, 10.5, 0, 0) == 0.105
    assert comissao_ponderada(0, 0, 0, 0) is None
    assert preco_medio([10, 20, None]) == 15


if __name__ == "__main__":
    _conferir()
    print("Cálculos conferidos.")
