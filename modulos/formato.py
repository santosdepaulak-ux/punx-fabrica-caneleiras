"""Números em português do Brasil e leitura segura de campos vazios."""

from __future__ import annotations

import math
from decimal import Decimal, ROUND_HALF_UP


def vazio(valor) -> bool:
    if valor is None:
        return True
    if isinstance(valor, str) and valor.strip() in {"", "—", "-"}:
        return True
    try:
        if valor != valor:
            return True
    except Exception:
        return False
    return False


def texto(valor, limite: int = 160) -> str:
    if vazio(valor):
        return ""
    limpo = " ".join(str(valor).split())
    return limpo[:limite]


def numero(valor):
    if vazio(valor):
        return None
    if isinstance(valor, str):
        bruto = valor.strip().replace("R$", "").replace("%", "").replace(" ", "")
        if not bruto:
            return None
        if "," in bruto and "." in bruto:
            bruto = bruto.replace(".", "").replace(",", ".")
        elif "," in bruto:
            bruto = bruto.replace(",", ".")
        valor = bruto
    try:
        saida = float(valor)
    except (TypeError, ValueError):
        return None
    if math.isnan(saida) or math.isinf(saida):
        return None
    return saida


def nao_negativo(valor):
    """Devolve (número ou None, aviso ou None). Vazio não é erro."""
    if vazio(valor):
        return None, None
    lido = numero(valor)
    if lido is None:
        return None, "Um campo numérico não foi entendido e ficou em branco."
    if lido < 0:
        return None, "Um valor negativo foi desconsiderado."
    return round(lido, 6), None


def inteiro_positivo(valor, maximo: int = 1_000_000):
    lido, aviso = nao_negativo(valor)
    if lido is None:
        return None, aviso
    return min(maximo, int(math.floor(lido + 1e-9))), None


def arredondar(valor, casas: int = 2) -> float:
    quant = Decimal("1").scaleb(-casas)
    return float(Decimal(str(valor)).quantize(quant, rounding=ROUND_HALF_UP))


def _br(valor, casas: int, aparar: bool = False) -> str:
    negativo = float(valor) < 0
    texto_num = f"{abs(float(valor)):,.{casas}f}".replace(",", "X").replace(".", ",").replace("X", ".")
    if aparar and "," in texto_num:
        inteiro, fracao = texto_num.split(",")
        fracao = fracao.rstrip("0")
        texto_num = inteiro if not fracao else f"{inteiro},{fracao}"
    return f"-{texto_num}" if negativo else texto_num


def moeda(valor) -> str:
    if vazio(valor):
        return "—"
    return "R$ " + _br(arredondar(float(valor), 2), 2)


def percentual_de_decimal(valor) -> str:
    """0.105 aparece como 10,50%."""
    if vazio(valor):
        return "—"
    return _br(arredondar(float(valor) * 100, 2), 2) + "%"


def inteiro(valor) -> str:
    if vazio(valor):
        return "—"
    numero_int = int(math.floor(float(valor) + 1e-9))
    corpo = f"{abs(numero_int):,}".replace(",", ".")
    return f"-{corpo}" if numero_int < 0 else corpo


def medida(valor) -> str:
    if vazio(valor):
        return "—"
    return _br(float(valor), 3, aparar=True)
