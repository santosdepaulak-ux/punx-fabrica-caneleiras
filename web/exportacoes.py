"""Exportações CSV do painel."""

from __future__ import annotations

import csv
import io
from datetime import date


def _buf() -> io.StringIO:
    out = io.StringIO()
    out.write("\ufeff")  # Excel pt-BR
    return out


def csv_meta(lancamentos: list[dict], meta_dia: int) -> str:
    out = _buf()
    w = csv.writer(out, delimiter=";")
    w.writerow(["dia", "quantidade", "meta_dia", "bateu_meta", "login", "observacao"])
    for item in lancamentos:
        qtd = int(item.get("quantidade") or 0)
        bateu = "sim" if meta_dia > 0 and qtd >= meta_dia else "nao"
        w.writerow(
            [
                item.get("dia"),
                qtd,
                meta_dia,
                bateu,
                item.get("login"),
                item.get("observacao") or "",
            ]
        )
    return out.getvalue()


def csv_estoque(est: dict) -> str:
    out = _buf()
    w = csv.writer(out, delimiter=";")
    w.writerow(["tipo", "material", "largura_m", "comprimento_m", "consumo_peca", "estoque"])
    for linha in est.get("tecidos") or []:
        w.writerow(
            [
                "tecido",
                linha.get("material") or "",
                linha.get("largura") if linha.get("largura") is not None else "",
                linha.get("comprimento") if linha.get("comprimento") is not None else "",
                "",
                linha.get("estoque") if linha.get("estoque") is not None else "",
            ]
        )
    for linha in est.get("outros") or []:
        w.writerow(
            [
                "outro",
                linha.get("material") or "",
                "",
                "",
                linha.get("consumo") if linha.get("consumo") is not None else "",
                linha.get("estoque") if linha.get("estoque") is not None else "",
            ]
        )
    return out.getvalue()


def csv_custos(est: dict) -> str:
    out = _buf()
    w = csv.writer(out, delimiter=";")
    w.writerow(["descricao", "valor_mensal_reais", "dias_mes"])
    dias = est.get("dias_mes") or 30
    for linha in est.get("custos") or []:
        w.writerow(
            [
                linha.get("descricao") or "",
                linha.get("valor") if linha.get("valor") is not None else "",
                dias,
            ]
        )
    return out.getvalue()


def nome_arquivo(tipo: str) -> str:
    return f"punx-{tipo}-{date.today().isoformat()}.csv"
