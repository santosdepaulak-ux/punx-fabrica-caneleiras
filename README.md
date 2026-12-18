# PUNX FIGHT · painel de caneleiras

Painel de estoque, custos, preço, meta e usuários da fábrica. Cada caneleira é uma perna de 50 cm × 45 cm (0,50 m × 0,45 m, 0,225 m²). Um par são duas pernas.

## Site publicado (`web/`)

O painel que roda na nuvem está em **`web/`** (Starlette + uvicorn). Os números ficam no **servidor** (Postgres no publish / SQLite local). Quem abre o mesmo link vê e grava os mesmos valores — entra com login e senha.

### Rodar local

```bash
cd web
pip install -r requirements.txt
uvicorn sitio:app --host 127.0.0.1 --port 8765
```

Abra `http://127.0.0.1:8765`, crie o administrador no primeiro acesso e use o painel.

### Docker / VPS

```bat
copy .env.example .env
docker compose up -d --build
```

Veja também **[HOSTING.md](HOSTING.md)** e **[TUTORIAL_DOMINIO.md](TUTORIAL_DOMINIO.md)**.

### E-mail, WhatsApp e backup (opcional)

Copie `.env.example` e preencha no Railway:

- **SMTP_*** — alertas, “esqueci a senha” e backup semanal (CSV + JSON)
- **PUBLIC_BASE_URL** — URL pública (links de redefinir senha)
- **WHATSAPP_WEBHOOK_URL** ou **WHATSAPP_CALLMEBOT_KEY** — estoque baixo / meta batida só para perfis **Admin** e **Estoque** com telefone
- **FABRICA_CRON_SECRET** — opcional para `GET/POST /cron/backup` com header `X-Cron-Secret`

Na aba **Usuários** → **Permissões Existentes** você marca quais telas cada perfil vê.

## O que o painel faz

- **Meta diária** — lançamento por dia, calendário, sequência, previsão “se continuar nesse ritmo fecha o mês com X”, alarme sonoro/visual ao bater a meta, CSV e PDF semanal.
- **Simulador e se…** — mexe margem/comissão e vê o preço na hora; PDF da tabela de preços por canal.
- **Baixa QR** — QR/código de barras por material para descontar 1 caneleira no celular (câmera ou digitar).
- **Estoque / Custos / ML / Shopee / Painel** — números compartilhados + export CSV.
- **Usuários** — perfis admin, operador, financeiro, estoque e só visualização; e-mail de alerta por conta.
- **Minha conta** — troca de senha, e-mail e ligar/desligar sons.
- **Dashboard TV** — `/tv` em tela grande, atualiza sozinha a cada 20 s.
- **PWA** — “Instalar app” / ícone na tela inicial (manifest + service worker).
- **Onboarding** — 3 passos na primeira vez; tema ringue (lona/couro + tipografia forte).

Login e senha: mínimo **3 caracteres**.

## Perfis

| Perfil | Pode |
|--------|------|
| **Admin** | Tudo, inclusive meta e usuários |
| **Financeiro** | Custos, taxas, simulador, preços |
| **Estoque** | Meta (lançar), estoque e baixa QR |
| **Operador** | Dia a dia (meta, estoque, painel) |
| **Só visualização** | Lê sem gravar |

## No computador da fábrica (opcional)

`streamlit run painel_local.py` — Wi-Fi local com `dados.sqlite` neste PC. O fluxo principal de hospedagem é o site em `web/`.

## Estrutura

```
web/
  sitio.py          app Starlette (UI + rotas)
  persistencia.py   SQLite/Postgres
  telas_extra.py    simulador, QR, conta, TV
  pdfrel.py         PDFs (tela, preços, semanal)
  exportacoes.py    CSV meta/estoque/custos
  emailer.py        SMTP alertas
  perfis.py         permissões
  assets/           logo, PWA, Lucide
  migrations/       schema Postgres
```
