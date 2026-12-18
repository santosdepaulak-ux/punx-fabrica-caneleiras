"""Envio de alertas por e-mail (SMTP via variáveis de ambiente)."""

from __future__ import annotations

import os
import smtplib
import ssl
from email.message import EmailMessage


def smtp_configurado() -> bool:
    return bool((os.environ.get("SMTP_HOST") or "").strip())


def enviar(
    destinos: list[str],
    assunto: str,
    corpo: str,
    anexos: list[tuple[str, bytes, str]] | None = None,
) -> tuple[bool, str]:
    destinos = [d.strip() for d in destinos if d and "@" in d]
    if not destinos:
        return False, "Nenhum e-mail de destino cadastrado."
    host = (os.environ.get("SMTP_HOST") or "").strip()
    if not host:
        return False, (
            "E-mail ainda não configurado no servidor. "
            "Defina SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASS e SMTP_FROM."
        )
    porta = int(os.environ.get("SMTP_PORT") or "587")
    usuario = (os.environ.get("SMTP_USER") or "").strip()
    senha = os.environ.get("SMTP_PASS") or ""
    remetente = (os.environ.get("SMTP_FROM") or usuario or "noreply@punx.local").strip()
    msg = EmailMessage()
    msg["Subject"] = assunto
    msg["From"] = remetente
    msg["To"] = ", ".join(destinos)
    msg.set_content(corpo)
    for nome, conteudo, mime in anexos or []:
        maintype, _, subtype = (mime or "application/octet-stream").partition("/")
        msg.add_attachment(
            conteudo,
            maintype=maintype or "application",
            subtype=subtype or "octet-stream",
            filename=nome,
        )
    try:
        if porta == 465:
            contexto = ssl.create_default_context()
            with smtplib.SMTP_SSL(host, porta, context=contexto, timeout=30) as smtp:
                if usuario:
                    smtp.login(usuario, senha)
                smtp.send_message(msg)
        else:
            with smtplib.SMTP(host, porta, timeout=30) as smtp:
                smtp.ehlo()
                try:
                    smtp.starttls(context=ssl.create_default_context())
                    smtp.ehlo()
                except smtplib.SMTPException:
                    pass
                if usuario:
                    smtp.login(usuario, senha)
                smtp.send_message(msg)
    except Exception as exc:
        return False, f"Falha ao enviar e-mail: {exc}"
    return True, f"E-mail enviado para {len(destinos)} destinatário(s)."
