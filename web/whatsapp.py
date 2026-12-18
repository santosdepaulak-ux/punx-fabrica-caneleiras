"""Notificações WhatsApp (webhook ou CallMeBot)."""

from __future__ import annotations

import os
import urllib.error
import urllib.parse
import urllib.request


def configurado() -> bool:
    return bool(
        (os.environ.get("WHATSAPP_WEBHOOK_URL") or "").strip()
        or (os.environ.get("WHATSAPP_CALLMEBOT_KEY") or "").strip()
    )


def _telefone_e164(telefone: str) -> str:
    digitos = "".join(ch for ch in (telefone or "") if ch.isdigit())
    if digitos.startswith("0"):
        digitos = digitos.lstrip("0")
    if digitos and not digitos.startswith("55") and len(digitos) <= 11:
        digitos = "55" + digitos
    return digitos


def enviar(telefone: str, texto: str) -> tuple[bool, str]:
    destino = _telefone_e164(telefone)
    if len(destino) < 10:
        return False, "Telefone inválido."
    corpo = (texto or "").strip()
    if not corpo:
        return False, "Mensagem vazia."
    webhook = (os.environ.get("WHATSAPP_WEBHOOK_URL") or "").strip()
    if webhook:
        import json

        payload = json.dumps({"to": destino, "telefone": destino, "text": corpo, "mensagem": corpo}).encode("utf-8")
        req = urllib.request.Request(
            webhook,
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                if 200 <= getattr(resp, "status", 200) < 300:
                    return True, "WhatsApp enviado via webhook."
                return False, f"Webhook respondeu {getattr(resp, 'status', '?')}."
        except Exception as exc:
            return False, f"Falha no webhook WhatsApp: {exc}"

    chave = (os.environ.get("WHATSAPP_CALLMEBOT_KEY") or "").strip()
    if chave:
        qs = urllib.parse.urlencode({"phone": destino, "text": corpo, "apikey": chave})
        url = f"https://api.callmebot.com/whatsapp.php?{qs}"
        try:
            with urllib.request.urlopen(url, timeout=15) as resp:
                raw = resp.read().decode("utf-8", errors="ignore")
                if getattr(resp, "status", 200) < 300:
                    return True, "WhatsApp enviado via CallMeBot."
                return False, raw[:200] or "CallMeBot recusou."
        except urllib.error.HTTPError as exc:
            return False, f"CallMeBot HTTP {exc.code}"
        except Exception as exc:
            return False, f"Falha CallMeBot: {exc}"

    return False, (
        "WhatsApp não configurado. Defina WHATSAPP_WEBHOOK_URL "
        "ou WHATSAPP_CALLMEBOT_KEY no Railway."
    )


def enviar_varios(telefones: list[str], texto: str) -> tuple[int, str]:
    ok_n = 0
    erros = []
    vistos = set()
    for tel in telefones:
        chave = _telefone_e164(tel)
        if not chave or chave in vistos:
            continue
        vistos.add(chave)
        ok, msg = enviar(tel, texto)
        if ok:
            ok_n += 1
        else:
            erros.append(msg)
    if ok_n:
        return ok_n, f"WhatsApp enviado para {ok_n} número(s)."
    return 0, (erros[0] if erros else "Nenhum telefone de alerta.")
