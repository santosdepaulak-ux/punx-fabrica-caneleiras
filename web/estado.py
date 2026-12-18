"""Números da fábrica: leitura, limites e cálculos.

A gravação compartilhada fica em persistencia.py (SQLite no servidor).
"""

from __future__ import annotations

import calculos
import formato

PAGINAS = (
    "Gestão",
    "Meta diária",
    "Simulador",
    "Custos fixos",
    "Mercado Livre",
    "Shopee",
    "Painel",
    "Estoque",
    "Baixa QR",
    "Minha conta",
    "Usuários",
)

LIMITE = {
    "custos": 40,
    "ml": 20,
    "shopee": 20,
    "materiais": 10,
    "tecidos": 30,
    "outros": 30,
}

CUSTOS = (
    "Aluguel",
    "Salários e mão de obra",
    "Energia elétrica",
    "Água",
    "Internet/telefone",
    "Material de limpeza",
    "Manutenção",
    "Marketing/divulgação",
    "Embalagens e insumos fixos",
    "Contador/encargos fixos",
    "Outro 1",
    "Outro 2",
)

MATERIAIS = (
    ("Courvin", "m"),
    ("Espuma D33 (20 mm)", "m"),
    ("EVA 5 mm", "m"),
    ("Tecido acoplado", "m"),
    ("Viés", "m"),
    ("Velcro macho", "m"),
    ("Velcro fêmea", "m"),
    ("Cola de contato", "g"),
)

TECIDOS = (
    ("Courvin", 0.189),
    ("Espuma D33 (20 mm)", 0.132),
    ("EVA 5 mm", 0.183),
    ("Tecido acoplado", 0.189),
)

OUTROS = (
    ("Viés (m)", 2.052),
    ("Velcro macho (m)", 0.36),
    ("Velcro fêmea (m)", 0.36),
    ("Cola de contato (g)", 112.5),
    ("Linha", None),
    ("Embalagem", None),
)


def estado_inicial() -> dict:
    return {
        "pagina": "Gestão",
        "dias_mes": 30,
        "comissao_ml": 10.5,
        "comissao_shopee": 14.0,
        "taxa_fixa_shopee": 20.0,
        "faixa_shopee": calculos.FAIXA_SHOPEE_PADRAO,
        "producao_dia": 0,
        "meta_dia": 20,
        "margem": 30.0,
        "ultima_baixa": "",
        "conv_metros": None,
        "conv_largura": None,
        "custos": [{"descricao": nome, "valor": None} for nome in CUSTOS],
        "ml": [],
        "shopee": [],
        "materiais": [
            {"material": nome, "consumo": None, "unidade": unidade, "custo": None}
            for nome, unidade in MATERIAIS
        ],
        "tecidos": [
            {"material": nome, "largura": None, "comprimento": comp, "estoque": None}
            for nome, comp in TECIDOS
        ],
        "outros": [
            {"material": nome, "consumo": consumo, "estoque": None} for nome, consumo in OUTROS
        ],
    }


def _texto(valor) -> str:
    return formato.para_texto(valor, 120)


def _numero(valor):
    numero, _ = formato.para_nao_negativo(valor)
    return numero


def _inteiro(valor, minimo: int, maximo: int, padrao: int) -> int:
    numero = _numero(valor)
    if numero is None:
        return padrao
    return min(maximo, max(minimo, int(round(numero))))


def _percentual(valor, padrao: float) -> float:
    numero = _numero(valor)
    if numero is None:
        return padrao
    return min(100.0, max(0.0, numero))


def _linhas(bruto, campos: tuple[str, ...], limite: int, texto: tuple[str, ...]) -> list[dict]:
    if not isinstance(bruto, list):
        return []
    saida = []
    for item in bruto[:limite]:
        if not isinstance(item, dict):
            continue
        linha = {}
        for campo in campos:
            if campo in texto:
                linha[campo] = _texto(item.get(campo))
            else:
                linha[campo] = _numero(item.get(campo))
        saida.append(linha)
    return saida


def _faixa(valor) -> str:
    rotulos = [item[0] for item in calculos.FAIXAS_SHOPEE]
    texto = _texto(valor)
    if texto in rotulos:
        return texto
    return calculos.FAIXA_SHOPEE_PADRAO


def normalizar(bruto) -> dict:
    base = estado_inicial()
    if not isinstance(bruto, dict):
        return base
    pagina = _texto(bruto.get("pagina"))
    base["pagina"] = pagina if pagina in PAGINAS else "Gestão"
    base["dias_mes"] = _inteiro(bruto.get("dias_mes"), 1, 31, 30)
    base["producao_dia"] = _inteiro(bruto.get("producao_dia"), 0, 100000, 0)
    base["meta_dia"] = _inteiro(bruto.get("meta_dia"), 0, 100000, 20)
    base["comissao_ml"] = _percentual(bruto.get("comissao_ml"), 10.5)
    base["comissao_shopee"] = _percentual(bruto.get("comissao_shopee"), 14.0)
    taxa = _numero(bruto.get("taxa_fixa_shopee"))
    base["taxa_fixa_shopee"] = 20.0 if taxa is None else min(100000.0, taxa)
    base["margem"] = _percentual(bruto.get("margem"), 30.0)
    base["faixa_shopee"] = _faixa(bruto.get("faixa_shopee"))
    base["ultima_baixa"] = _texto(bruto.get("ultima_baixa"))[:500]
    base["conv_metros"] = _numero(bruto.get("conv_metros"))
    base["conv_largura"] = _numero(bruto.get("conv_largura"))
    base["custos"] = _linhas(bruto.get("custos"), ("descricao", "valor"), LIMITE["custos"], ("descricao",))
    base["ml"] = _linhas(bruto.get("ml"), ("nome", "quantidade", "preco"), LIMITE["ml"], ("nome",))
    base["shopee"] = _linhas(
        bruto.get("shopee"), ("nome", "quantidade", "preco"), LIMITE["shopee"], ("nome",)
    )
    base["materiais"] = _linhas(
        bruto.get("materiais"),
        ("material", "consumo", "unidade", "custo"),
        LIMITE["materiais"],
        ("material", "unidade"),
    )
    base["tecidos"] = _linhas(
        bruto.get("tecidos"),
        ("material", "largura", "comprimento", "estoque"),
        LIMITE["tecidos"],
        ("material",),
    )
    base["outros"] = _linhas(
        bruto.get("outros"),
        ("material", "consumo", "estoque"),
        LIMITE["outros"],
        ("material",),
    )
    for linha in base["ml"] + base["shopee"]:
        if linha["quantidade"] is not None:
            linha["quantidade"] = float(int(linha["quantidade"]))
    return base


def _vazia(linha: dict, texto: tuple[str, ...]) -> bool:
    for chave, valor in linha.items():
        if chave in texto:
            if valor:
                return False
        elif valor is not None:
            return False
    return True


def _limpar(linhas: list[dict], texto: tuple[str, ...]) -> list[dict]:
    return [linha for linha in linhas if not _vazia(linha, texto)]


def _token_num(valor) -> str:
    if valor is None:
        return ""
    return f"{float(valor):.6f}"


def token_baixa(estado: dict) -> str:
    partes = [str(int(estado["producao_dia"]))]
    for linha in estado["tecidos"]:
        partes.append(
            "T{0}|{1}|{2}|{3}".format(
                linha["material"],
                _token_num(linha["largura"]),
                _token_num(linha["comprimento"]),
                _token_num(linha["estoque"]),
            )
        )
    for linha in estado["outros"]:
        partes.append(
            "O{0}|{1}|{2}".format(
                linha["material"],
                _token_num(linha["consumo"]),
                _token_num(linha["estoque"]),
            )
        )
    return "§".join(partes)


def aplicar(estado: dict, acao: str, extra: str | None = None) -> list[str]:
    """Muda o estado no lugar e devolve avisos desta ação."""
    acao = _texto(acao) or "salvar"
    if acao == "pagina":
        pagina = _texto(extra)
        if pagina in PAGINAS:
            estado["pagina"] = pagina
        return []
    if acao == "adicionar":
        tabela = _texto(extra)
        vagas = {
            "custos": {"descricao": "", "valor": None},
            "ml": {"nome": "", "quantidade": None, "preco": None},
            "shopee": {"nome": "", "quantidade": None, "preco": None},
            "materiais": {"material": "", "consumo": None, "unidade": "", "custo": None},
            "tecidos": {"material": "", "largura": None, "comprimento": None, "estoque": None},
            "outros": {"material": "", "consumo": None, "estoque": None},
        }
        if tabela not in vagas or len(estado[tabela]) >= LIMITE[tabela]:
            return [f"Esta tabela já está no limite de {LIMITE.get(tabela, 0)} linhas."]
        estado[tabela].append(vagas[tabela])
        return []
    if acao == "limpar":
        tabela = _texto(extra)
        texto = {
            "custos": ("descricao",),
            "ml": ("nome",),
            "shopee": ("nome",),
            "materiais": ("material", "unidade"),
            "tecidos": ("material",),
            "outros": ("material",),
        }
        if tabela in texto:
            estado[tabela] = _limpar(estado[tabela], texto[tabela])
        return ["Linhas em branco foram apagadas."]
    if acao == "faixa":
        for rotulo, percentual, taxa in calculos.FAIXAS_SHOPEE:
            if rotulo == estado["faixa_shopee"]:
                estado["comissao_shopee"] = percentual
                estado["taxa_fixa_shopee"] = taxa
                return ["Comissão e taxa fixa foram preenchidas com a faixa escolhida."]
        return []
    if acao == "consumo":
        producao = int(estado["producao_dia"])
        if producao <= 0:
            return ["Informe pelo menos 1 caneleira produzida por dia antes de calcular o consumo."]
        achou = 0
        for linha in estado["materiais"]:
            quantidade, unidade = calculos.consumo_referencia(linha["material"])
            if quantidade is None:
                continue
            linha["consumo"] = round(quantidade * producao, 6)
            if not linha["unidade"]:
                linha["unidade"] = unidade
            achou += 1
        if achou == 0:
            return [
                "Nenhum material desta tabela tem consumo de referência. "
                "Os nomes conhecidos são Courvin, Espuma D33 (20 mm), EVA 5 mm, Tecido acoplado, "
                "Viés, Velcro macho, Velcro fêmea e Cola de contato."
            ]
        return [
            f"Atualizei o consumo de {achou} material(is): referência de uma perna × {formato.inteiro(producao)} caneleiras. "
            "Os preços unitários continuam os mesmos. O estoque não foi alterado."
        ]
    if acao == "baixa":
        return _baixa(estado)
    return []


def _baixa(estado: dict) -> list[str]:
    producao = int(estado["producao_dia"])
    if producao <= 0:
        return ["Informe pelo menos 1 caneleira produzida por dia, no Painel, para descontar do estoque."]
    if estado["ultima_baixa"] == token_baixa(estado):
        return [
            "Esta produção já foi descontada deste saldo. "
            "Mude a quantidade produzida ou o estoque se quiser lançar outra baixa."
        ]
    alterou = False
    pulou = []
    faltou = []
    for linha in estado["tecidos"]:
        nome = linha["material"] or "Tecido sem nome"
        area = calculos.area_peca(linha["largura"], linha["comprimento"])
        saldo, falta = calculos.novo_saldo(linha["estoque"], area, producao)
        if saldo is None:
            if linha["largura"] is None or linha["comprimento"] is None or linha["estoque"] is None:
                pulou.append(nome)
            continue
        linha["estoque"] = saldo
        alterou = True
        if falta:
            faltou.append(f"{nome} acabou e ainda faltariam {formato.medida(falta)} m²")
    for linha in estado["outros"]:
        nome = linha["material"] or "Material sem nome"
        saldo, falta = calculos.novo_saldo(linha["estoque"], linha["consumo"], producao)
        if saldo is None:
            if linha["consumo"] is None or linha["estoque"] is None:
                pulou.append(nome)
            continue
        linha["estoque"] = saldo
        alterou = True
        if falta:
            faltou.append(f"{nome} acabou e ainda faltariam {formato.medida(falta)}")
    if not alterou:
        return [
            "Nenhuma linha tinha estoque e consumo (ou área) ao mesmo tempo, então nada foi descontado. "
            "Preencha esses campos e tente de novo."
        ]
    estado["ultima_baixa"] = token_baixa(estado)
    mensagens = [f"Baixa registrada: {formato.inteiro(producao)} caneleiras saíram do estoque."]
    if pulou:
        mensagens.append("Estas linhas ficaram como estavam, porque faltava dado: " + ", ".join(pulou) + ".")
    if faltou:
        mensagens.append("Estoque insuficiente. O saldo foi para zero em: " + "; ".join(faltou) + ".")
    mensagens.append("Se a baixa estiver errada, corrija o número direto na tabela de estoque.")
    return mensagens


def fixo_mes(estado: dict) -> float:
    return calculos.somar(linha["valor"] for linha in estado["custos"])


def materiais_dia(estado: dict) -> float:
    total = 0.0
    for linha in estado["materiais"]:
        if linha["consumo"] is not None and linha["custo"] is not None:
            total += linha["consumo"] * linha["custo"]
    return total


def custos(estado: dict) -> dict:
    return calculos.custo_producao(
        fixo_mes(estado),
        estado["dias_mes"],
        materiais_dia(estado),
        estado["producao_dia"],
    )


def vendas(linhas, comissao: float, taxa: float):
    detalhes = []
    for linha in linhas:
        item = calculos.calcular_venda(linha["quantidade"], linha["preco"], comissao, taxa)
        item["nome"] = linha["nome"]
        detalhes.append(item)
    return detalhes, calculos.totais_vendas(detalhes)


def capacidades(estado: dict):
    itens = []
    for linha in estado["tecidos"]:
        area = calculos.area_peca(linha["largura"], linha["comprimento"])
        pecas = calculos.pecas_possiveis(linha["estoque"], area)
        itens.append((linha["material"], pecas, area))
    for linha in estado["outros"]:
        pecas = calculos.pecas_possiveis(linha["estoque"], linha["consumo"])
        itens.append((linha["material"], pecas, linha["consumo"]))
    return itens
