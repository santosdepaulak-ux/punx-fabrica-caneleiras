"""Formatação pt-BR e leitura segura de números."""

from __future__ import annotations

import math
from decimal import Decimal, ROUND_HALF_UP


def vazio(valor) -> bool:
    if valor is None:
        return True
    if isinstance(valor, str):
        return valor.strip() in {"", "—"}
    try:
        faltando = valor != valor
    except Exception:
        return False
    return faltando is True


def para_texto(valor, limite: int = 300) -> str:
    if vazio(valor):
        return ""
    texto = " ".join(str(valor).split())
    if len(texto) > limite:
        return texto[:limite]
    return texto


def para_numero(valor):
    if vazio(valor):
        return None
    if isinstance(valor, str):
        texto = valor.strip().replace("R$", "").replace("%", "").replace(" ", "")
        if not texto or texto == "—":
            return None
        if "," in texto and "." in texto:
            texto = texto.replace(".", "").replace(",", ".")
        elif "," in texto:
            texto = texto.replace(",", ".")
        valor = texto
    try:
        numero = float(valor)
    except (TypeError, ValueError):
        return None
    if math.isnan(numero) or math.isinf(numero):
        return None
    return numero


def para_nao_negativo(valor):
    """Devolve (número ou None, mensagem ou None). Vazio não é erro."""
    if vazio(valor):
        return None, None
    numero = para_numero(valor)
    if numero is None:
        return None, "Um campo numérico não foi entendido e ficou em branco. Use apenas números."
    if numero < 0:
        return None, "Um valor negativo foi desconsiderado. Use zero ou um número maior."
    return round(numero, 6), None


def arredondar(valor, casas: int = 2) -> float:
    quant = Decimal("1").scaleb(-casas)
    return float(Decimal(str(valor)).quantize(quant, rounding=ROUND_HALF_UP))


def numero_br(valor, casas: int = 2, aparar: bool = False) -> str:
    if vazio(valor):
        return "—"
    numero = float(valor)
    negativo = numero < 0
    texto = f"{abs(numero):,.{casas}f}"
    texto = texto.replace(",", "X").replace(".", ",").replace("X", ".")
    if aparar and "," in texto:
        inteiro, fracao = texto.split(",")
        fracao = fracao.rstrip("0")
        texto = inteiro if not fracao else f"{inteiro},{fracao}"
    if negativo:
        return f"-{texto}"
    return texto


def moeda(valor) -> str:
    if vazio(valor):
        return "—"
    return "R$ " + numero_br(arredondar(float(valor), 2), 2)


def percentual(valor) -> str:
    if vazio(valor):
        return "—"
    return numero_br(arredondar(float(valor), 2), 2) + "%"


def inteiro(valor) -> str:
    if vazio(valor):
        return "—"
    numero = int(math.floor(float(valor) + 1e-9))
    sinal = "-" if numero < 0 else ""
    return sinal + f"{abs(numero):,}".replace(",", ".")


def medida(valor) -> str:
    if vazio(valor):
        return "—"
    return numero_br(float(valor), 3, aparar=True)
