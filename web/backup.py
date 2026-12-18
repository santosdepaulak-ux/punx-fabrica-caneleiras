"""Backup semanal automático por e-mail."""

from __future__ import annotations

import json
from datetime import datetime
from zoneinfo import ZoneInfo

import emailer
import exportacoes
import persistencia

FUSO = ZoneInfo("America/Sao_Paulo")
CHAVE_ULTIMO = "backup_semanal_em"
INTERVALO_SEG = 7 * 24 * 3600


def montar_anexos(est: dict) -> list[tuple[str, bytes, str]]:
    agora = datetime.now(FUSO).strftime("%Y-%m-%d")
    meta = exportacoes.csv_meta(persistencia.listar_producao(400), int(est.get("meta_dia") or 0))
    estoque = exportacoes.csv_estoque(est)
    custos = exportacoes.csv_custos(est)
    estado = json.dumps(est, ensure_ascii=False, indent=2)
    return [
        (f"punx-meta-{agora}.csv", meta.encode("utf-8"), "text/csv"),
        (f"punx-estoque-{agora}.csv", estoque.encode("utf-8"), "text/csv"),
        (f"punx-custos-{agora}.csv", custos.encode("utf-8"), "text/csv"),
        (f"punx-estado-{agora}.json", estado.encode("utf-8"), "application/json"),
    ]


def executar_agora(forcar: bool = False) -> tuple[bool, str]:
    if not emailer.smtp_configurado() and not forcar:
        return False, "SMTP não configurado."
    ultimo = float(persistencia.sistema_get(CHAVE_ULTIMO) or "0")
    agora = datetime.now(FUSO).timestamp()
    if not forcar and ultimo and (agora - ultimo) < INTERVALO_SEG:
        return False, "Backup semanal ainda no prazo."
    destinos = persistencia.emails_admin()
    if not destinos:
        destinos = persistencia.emails_alerta()
    if not destinos:
        return False, "Nenhum e-mail de admin/alerta cadastrado."
    est = persistencia.ler_estado()
    anexos = montar_anexos(est)
    ok, msg = emailer.enviar(
        destinos,
        "PUNX FIGHT · backup semanal",
        "Segue o backup automático do painel (CSVs de meta/estoque/custos + estado JSON).\n"
        f"Gerado em {datetime.now(FUSO).strftime('%d/%m/%Y %H:%M')} (America/Sao_Paulo).",
        anexos=anexos,
    )
    if ok:
        persistencia.sistema_set(CHAVE_ULTIMO, str(agora))
    return ok, msg


def talvez_rodar() -> None:
    try:
        executar_agora(forcar=False)
    except Exception:
        pass
