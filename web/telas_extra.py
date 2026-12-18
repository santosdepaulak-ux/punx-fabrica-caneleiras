"""Telas extras: simulador, QR, conta, TV helpers."""

from __future__ import annotations

import base64
import calendar
import html as html_mod
import io
from datetime import date

import calculos
import estado as modelo
import formato
import persistencia
import qrcode

# Preenchidos por sitio.bind_telas()
cabecalho_tela = None
campo = cards = e = notas = nota = hoje_local = None
_barra_meta = _estado_vazio = None


def bind(helpers: dict) -> None:
    global cabecalho_tela, campo, cards, e, notas, nota, hoje_local, _barra_meta, _estado_vazio
    cabecalho_tela = helpers["cabecalho_tela"]
    campo = helpers["campo"]
    cards = helpers["cards"]
    e = helpers["e"]
    notas = helpers["notas"]
    nota = helpers["nota"]
    hoje_local = helpers["hoje_local"]
    _barra_meta = helpers["_barra_meta"]
    _estado_vazio = helpers["_estado_vazio"]


def qr_data_url(payload: str) -> str:
    img = qrcode.make(payload, border=1, box_size=6)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    return f"data:image/png;base64,{b64}"


def previsao_mes(meta: int, hoje: date | None = None) -> dict:
    hoje = hoje or hoje_local()
    ano_mes = hoje.strftime("%Y-%m")
    lancamentos = persistencia.producao_do_mes(ano_mes)
    total = sum(int(x["quantidade"]) for x in lancamentos)
    dias_com = len(lancamentos)
    dias_mes = calendar.monthrange(hoje.year, hoje.month)[1]
    dias_restantes = max(0, dias_mes - hoje.day)
    media = (total / dias_com) if dias_com else 0.0
    projetado = int(round(total + media * dias_restantes))
    return {
        "total_ate_hoje": total,
        "media": media,
        "projetado": projetado,
        "dias_mes": dias_mes,
        "dias_restantes": dias_restantes,
        "meta_mes": meta * dias_mes if meta else 0,
    }


def aplicar_baixa_qr(est: dict, codigo: str, quantidade: int = 1) -> str | None:
    codigo = (codigo or "").strip()
    partes = codigo.split("|")
    if len(partes) != 3 or partes[0].upper() != "PUNX":
        return "Código inválido. Use PUNX|tecidos|0 ou PUNX|outros|0."
    tabela, indice_txt = partes[1], partes[2]
    if tabela not in {"tecidos", "outros"}:
        return "Tabela desconhecida no código."
    try:
        indice = int(indice_txt)
        qtd = int(quantidade)
    except (TypeError, ValueError):
        return "Índice ou quantidade inválidos."
    if qtd < 1 or qtd > 10000:
        return "Quantidade fora do limite."
    linhas = est.get(tabela) or []
    if indice < 0 or indice >= len(linhas):
        return "Material não encontrado."
    linha = linhas[indice]
    if tabela == "tecidos":
        area = calculos.area_peca(linha.get("largura"), linha.get("comprimento"))
        if area is None or area <= 0:
            return "Informe largura e comprimento do tecido antes da baixa."
        estoque = linha.get("estoque")
        if estoque is None:
            return "Estoque desse tecido está vazio."
        novo = float(estoque) - area * qtd
        if novo < -0.0001:
            return "Estoque insuficiente para essa baixa."
        linha["estoque"] = round(max(0.0, novo), 6)
    else:
        consumo = linha.get("consumo")
        if consumo is None or float(consumo) <= 0:
            return "Informe o consumo por peça desse material."
        estoque = linha.get("estoque")
        if estoque is None:
            return "Estoque desse material está vazio."
        novo = float(estoque) - float(consumo) * qtd
        if novo < -0.0001:
            return "Estoque insuficiente para essa baixa."
        linha["estoque"] = round(max(0.0, novo), 6)
    return None


def mensagem_baixa_qr(est: dict, codigo: str, quantidade: int = 1) -> tuple[str | None, str]:
    """Retorna (erro, aviso_ok)."""
    codigo = (codigo or "").strip()
    partes = codigo.split("|")
    nome = "material"
    if len(partes) == 3:
        tabela, indice_txt = partes[1], partes[2]
        try:
            indice = int(indice_txt)
            linhas = est.get(tabela) or []
            if 0 <= indice < len(linhas):
                nome = linhas[indice].get("material") or nome
        except (TypeError, ValueError):
            pass
    erro = aplicar_baixa_qr(est, codigo, quantidade)
    if erro:
        return erro, ""
    return None, f"Baixa de {formato.inteiro(int(quantidade))} peç. em {nome}."


def pagina_simulador(est, avisos, user=None) -> str:
    custos = modelo.custos(est)
    custo = custos["total_peca"]
    return (
        cabecalho_tela("Simulador e se…", "Mexe na margem e nas comissões sem gravar no painel.")
        + notas(avisos)
        + nota(
            "Os controles abaixo recalculam na hora no seu navegador. "
            "Para gravar de verdade, ajuste no Painel / Mercado Livre / Shopee."
        )
        + f"<p class='miudo'>Custo atual por caneleira (do servidor): <strong id='sim-custo' data-custo='{e(custo if custo is not None else '')}'>{e(formato.moeda(custo))}</strong></p>"
        + "<div class='dupla'>"
        + "<label class='campo'><span>Margem desejada (%)</span>"
        f"<input id='sim-margem' type='number' min='0' max='99' step='0.1' value='{e(est.get('margem') or 0)}'></label>"
        + "<label class='campo'><span>Comissão Mercado Livre (%)</span>"
        f"<input id='sim-ml' type='number' min='0' max='99' step='0.1' value='{e(est.get('comissao_ml') or 0)}'></label>"
        + "<label class='campo'><span>Comissão Shopee (%)</span>"
        f"<input id='sim-shopee' type='number' min='0' max='99' step='0.1' value='{e(est.get('comissao_shopee') or 0)}'></label>"
        + "<label class='campo'><span>Taxa fixa Shopee (R$)</span>"
        f"<input id='sim-taxa' type='number' min='0' step='0.01' value='{e(est.get('taxa_fixa_shopee') or 0)}'></label>"
        + "</div>"
        + "<div class='grade' id='sim-resultado'>"
        + "<article class='card kpi'><div class='topo'><i data-lucide='store'></i><span>Mercado Livre</span></div><strong id='sim-preco-ml'>—</strong><p id='sim-det-ml'></p></article>"
        + "<article class='card kpi'><div class='topo'><i data-lucide='shopping-bag'></i><span>Shopee</span></div><strong id='sim-preco-sh'>—</strong><p id='sim-det-sh'></p></article>"
        + "<article class='card kpi'><div class='topo'><i data-lucide='hand-coins'></i><span>Venda direta</span></div><strong id='sim-preco-vd'>—</strong><p id='sim-det-vd'></p></article>"
        + "</div>"
        + "<div class='botoes' style='margin-top:14px'>"
        + "<button type='button' class='btn-destaque' id='btn-pdf-precos'><i data-lucide='printer'></i> PDF tabela de preços</button>"
        + "</div>"
    )


def pagina_qr(est, avisos, user=None) -> str:
    blocos = []
    for indice, linha in enumerate(est.get("tecidos") or []):
        nome = linha.get("material") or f"Tecido {indice + 1}"
        codigo = f"PUNX|tecidos|{indice}"
        blocos.append(
            "<article class='qr-card'>"
            f"<img src='{qr_data_url(codigo)}' alt='QR {e(nome)}'>"
            f"<strong>{e(nome)}</strong>"
            f"<code>{e(codigo)}</code>"
            f"<p class='miudo'>Estoque: {e(formato.medida(linha.get('estoque')))}</p>"
            f"<button type='button' class='btn-suave btn-baixa-qr' data-codigo='{e(codigo)}'>"
            "<i data-lucide='scan-barcode'></i> Baixar 1 peç.</button>"
            "</article>"
        )
    for indice, linha in enumerate(est.get("outros") or []):
        nome = linha.get("material") or f"Material {indice + 1}"
        codigo = f"PUNX|outros|{indice}"
        blocos.append(
            "<article class='qr-card'>"
            f"<img src='{qr_data_url(codigo)}' alt='QR {e(nome)}'>"
            f"<strong>{e(nome)}</strong>"
            f"<code>{e(codigo)}</code>"
            f"<p class='miudo'>Estoque: {e(formato.medida(linha.get('estoque')))}</p>"
            f"<button type='button' class='btn-suave btn-baixa-qr' data-codigo='{e(codigo)}'>"
            "<i data-lucide='scan-barcode'></i> Baixar 1 peç.</button>"
            "</article>"
        )
    grade = (
        "".join(blocos)
        if blocos
        else _estado_vazio("qr-code", "Sem materiais", "Cadastre tecidos/outros no Estoque.")
    )
    return (
        cabecalho_tela("Baixa QR", "Escaneie ou toque para descontar 1 caneleira do material.")
        + notas(avisos)
        + nota(
            "Cada QR desconta o consumo de 1 caneleira daquele material. "
            "No celular, use a câmera abaixo ou digite o código."
        )
        + "<div class='painel-duplo'>"
        + "<section class='bloco'>"
        + "<h2>Escanear / digitar</h2>"
        + "<label class='campo'><span>Código</span>"
        + "<input id='qr-codigo' placeholder='PUNX|tecidos|0' autocomplete='off'></label>"
        + "<label class='campo'><span>Quantidade de caneleiras</span>"
        + "<input id='qr-qtd' type='number' min='1' value='1' inputmode='numeric'></label>"
        + "<div class='botoes'>"
        + "<button type='button' class='btn-destaque' id='btn-qr-baixa'><i data-lucide='package-minus'></i> Dar baixa</button>"
        + "<button type='button' id='btn-qr-cam'><i data-lucide='camera'></i> Abrir câmera</button>"
        + "</div>"
        + "<video id='qr-video' playsinline muted style='display:none;width:100%;border-radius:12px;background:#000;margin-top:10px'></video>"
        + "<p class='miudo' id='msg-qr'></p>"
        + "</section>"
        + "<section class='bloco'>"
        + "<h2>Códigos para imprimir</h2>"
        + f"<div class='qr-grade'>{grade}</div></section></div>"
    )


def pagina_conta(est, avisos, user=None) -> str:
    user = user or {}
    prefs = persistencia.preferencias(user.get("login") or "")
    return (
        cabecalho_tela("Minha conta", "Senha, e-mail de alerta e sons.")
        + notas(avisos)
        + "<div class='painel-duplo'>"
        + "<section class='bloco'>"
        + "<h2>Seus dados</h2>"
        + f"<p class='par'><span>Nome</span><strong>{e(user.get('nome'))}</strong></p>"
        + f"<p class='par'><span>Login</span><strong>{e(user.get('login'))}</strong></p>"
        + f"<p class='par'><span>Perfil</span><strong>{e(user.get('perfil'))}</strong></p>"
        + "<label class='campo'><span>E-mail para alertas</span>"
        f"<input id='conta-email' type='email' value='{e(user.get('email') or '')}' placeholder='seu@email.com'></label>"
        + "<label class='campo'><span>WhatsApp (só Admin/Estoque recebem alerta)</span>"
        f"<input id='conta-tel' type='tel' value='{e(user.get('telefone') or '')}' placeholder='5511999999999'></label>"
        + "<div class='botoes'><button type='button' class='btn-destaque' id='btn-salvar-email'>"
        + "<i data-lucide='mail'></i> Salvar contato</button></div>"
        + "<p class='miudo' id='msg-email'></p>"
        + "</section>"
        + "<section class='bloco'>"
        + "<h2>Trocar senha</h2>"
        + "<label class='campo'><span>Senha atual</span><input id='senha-atual' type='password' minlength='3'></label>"
        + "<label class='campo'><span>Nova senha</span><input id='senha-nova' type='password' minlength='3'></label>"
        + "<label class='campo'><span>Confirmar nova senha</span><input id='senha-nova2' type='password' minlength='3'></label>"
        + "<div class='botoes'><button type='button' class='btn-destaque' id='btn-trocar-senha'>"
        + "<i data-lucide='key-round'></i> Atualizar senha</button></div>"
        + "<p class='miudo' id='msg-senha'></p>"
        + "<h2>Sons</h2>"
        + "<label class='chk'><input type='checkbox' id='chk-sons'"
        + (" checked" if prefs.get("sons") else "")
        + "> Tocar som ao salvar e ao bater a meta</label>"
        + "</section></div>"
    )


def html_tv(est: dict, meta: int, prev: dict, alertas: list[str]) -> str:
    custos = modelo.custos(est)
    caps = modelo.capacidades(est)
    menor = None
    nomes: list[str] = []
    if caps:
        menor, nomes = calculos.gargalo([(n, p) for n, p, _ in caps])
    hoje = hoje_local()
    lanc = next((x for x in persistencia.listar_producao(40) if x["dia"] == hoje.isoformat()), None)
    produzido = int(lanc["quantidade"]) if lanc else int(est.get("producao_dia") or 0)
    esc = html_mod.escape
    return f"""<!DOCTYPE html><html lang="pt-BR"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>PUNX · TV</title>
<link rel="manifest" href="/assets/manifest.webmanifest">
<link href="https://fonts.googleapis.com/css2?family=Oswald:wght@500;700&display=swap" rel="stylesheet">
<style>
:root {{ --marca:#C8102E; }}
* {{ box-sizing:border-box; }}
body {{
  margin:0; min-height:100vh; color:#fff; font-family: Oswald, "Segoe UI", sans-serif;
  background:
    radial-gradient(circle at 20% 20%, rgba(200,16,46,.25), transparent 40%),
    radial-gradient(circle at 80% 0%, rgba(255,255,255,.06), transparent 35%),
    #0a0a0a;
  padding:28px;
}}
header {{ display:flex; justify-content:space-between; align-items:end; margin-bottom:28px; gap:12px; flex-wrap:wrap; }}
h1 {{ margin:0; font-size:clamp(2rem,5vw,3.4rem); letter-spacing:.06em; }}
.grade {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(220px,1fr)); gap:18px; }}
.card {{
  background:linear-gradient(160deg,#161616,#0f0f0f); border:1px solid #2a2a2a;
  border-radius:18px; padding:22px; min-height:150px;
  box-shadow:0 20px 40px rgba(0,0,0,.35);
}}
.card span {{ color:#9a9a9a; text-transform:uppercase; letter-spacing:.08em; font-size:.85rem; }}
.card strong {{ display:block; margin-top:10px; font-size:clamp(2rem,4vw,3.2rem); line-height:1; }}
.card p {{ color:#cfcfcf; margin:10px 0 0; font-family:"Segoe UI",sans-serif; font-size:1rem; }}
.alerta {{ margin-top:22px; padding:14px 16px; border-radius:12px; background:rgba(200,16,46,.15); border:1px solid var(--marca); font-family:"Segoe UI",sans-serif; }}
.relogio {{ color:#9a9a9a; font-family:"Segoe UI",sans-serif; }}
.credito-dev {{ text-align:center; margin-top:28px; color:#6b6b6b; font-family:"Segoe UI",sans-serif; font-size:.9rem; }}
</style></head><body>
<header>
  <div><h1>PUNX FIGHT · AO VIVO</h1><p class="relogio" id="relogio"></p></div>
  <p class="relogio">Atualiza a cada 20s</p>
</header>
<div class="grade">
  <article class="card"><span>Produção hoje</span><strong>{esc(formato.inteiro(produzido))}</strong><p>Meta {esc(formato.inteiro(meta) if meta else '—')}</p></article>
  <article class="card"><span>Projeção do mês</span><strong>{esc(formato.inteiro(prev['projetado']))}</strong><p>No ritmo atual · meta mês {esc(formato.inteiro(prev['meta_mes']) if prev['meta_mes'] else '—')}</p></article>
  <article class="card"><span>Custo / caneleira</span><strong>{esc(formato.moeda(custos['total_peca']))}</strong><p>Fixo + materiais</p></article>
  <article class="card"><span>Ainda possíveis</span><strong>{esc(formato.inteiro(menor) if menor is not None else '—')}</strong><p>{esc(', '.join(nomes) if nomes else 'Complete o estoque')}</p></article>
</div>
{''.join(f'<div class="alerta">{esc(a)}</div>' for a in alertas[:4])}
<footer class="credito-dev">Dev - Kaique Santos</footer>
<script>
function tick(){{
  const n=new Date();
  document.getElementById('relogio').textContent=n.toLocaleString('pt-BR',{{timeZone:'America/Sao_Paulo'}});
}}
tick(); setInterval(tick,1000);
setTimeout(()=>location.reload(),20000);
</script>
</body></html>"""
