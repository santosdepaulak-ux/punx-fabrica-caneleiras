# Tutorial: colocar o painel PUNX FIGHT no ar (domínio gratuito + login seu)

Objetivo: **qualquer pessoa abre o link**, mas **só entra no painel** quem tiver usuário e senha que **você** criou. Os números e os logins ficam **salvos** no servidor.

---

## O que você precisa entender (1 minuto)

1. O **site** é público (o endereço abre no navegador de todo mundo).
2. O **login do painel** (admin / operador) é separado: sem usuário e senha certos, ninguém vê custos nem estoque.
3. Os dados precisam de **disco permanente** (banco Postgres ou pasta Docker). Se o servidor apagar o disco a cada reinício, o admin some e parece que “tem que criar conta de novo”.

Neste projeto isso já está preparado:

- Login com senha (mínimo 3 caracteres)
- Botão **Baixar PDF** em cada tela
- Banco **Postgres** no publish do Grok Build (`web/cursor-app.json`)
- Docker com volume em `dados_hospedagem/` para VPS

---

## Opção A — Mais simples: Grok Build (link `*.apps.grok.bot`)

1. Abra o app no Grok Build: [https://precos-caneleiras-721c.apps.grok.bot](https://precos-caneleiras-721c.apps.grok.bot)
2. Em **Publish Settings**, deixe o app **Public** se quiser que qualquer pessoa abra o link (ainda precisará do **seu** usuário/senha do painel).
3. Na **primeira abertura** depois do banco novo, crie **uma vez** o administrador.
4. Com o admin, na lateral, cadastre o **operador**.
5. Nas próximas visitas: só **Entrar** — não crie de novo.

> Domínio grátis aqui: o próprio `precos-caneleiras-721c.apps.grok.bot`. Para um domínio tipo `minhafabrica.com`, use a Opção B ou C.

---

## Opção B — Grátis com subdomínio próprio: Railway ou Render + Docker

### B1. Railway (recomendado para iniciantes)

1. Crie conta: [https://railway.app](https://railway.app)
2. **New Project** → **Deploy from GitHub** (conecte o repositório deste painel).
3. Root directory / Dockerfile: use o `Dockerfile` da raiz do projeto.
4. Variáveis:

   - `FABRICA_SECRET` = texto longo aleatório  
   - `FABRICA_HTTPS` = `1`  
   - `PORT` = `8501` (ou a que a Railway indicar)

5. **Volume**: monte um volume em `/data` e defina `FABRICA_DATA=/data`.
6. Gere o domínio: **Settings → Networking → Generate Domain** (algo como `punx-caneleiras.up.railway.app`) — isso já é um “domínio grátis”.
7. Abra o link → crie o admin **uma vez** → pronto.

Documentação: [https://docs.railway.app](https://docs.railway.app)

### B2. Render

1. Conta: [https://render.com](https://render.com)
2. **New → Web Service** a partir do GitHub, runtime **Docker**.
3. Disco persistente (Persistent Disk) montado em `/data`.
4. Mesmas variáveis `FABRICA_SECRET`, `FABRICA_HTTPS=1`, `FABRICA_DATA=/data`.
5. Use o subdomínio grátis `*.onrender.com`.

Docs: [https://render.com/docs](https://render.com/docs)

---

## Opção C — Domínio “bonito” grátis apontando para o site

Domínios `.tk` / Freenom praticamente acabaram. Caminhos reais e grátis:

| O que usar | Link | Resultado |
| --- | --- | --- |
| Subdomínio Railway | railway.app | `seuapp.up.railway.app` |
| Subdomínio Render | render.com | `seuapp.onrender.com` |
| Subdomínio Grok | Grok Build | `….apps.grok.bot` |
| DNS grátis (apontar nome) | [https://www.duckdns.org](https://www.duckdns.org) | `seunome.duckdns.org` → IP do VPS |
| DNS grátis | [https://freedns.afraid.org](https://freedns.afraid.org) | subdomínio em vários sufixos |

### Se comprar um domínio barato depois (`.com.br` / `.com`)

1. Compre na [Registro.br](https://registro.br) ou na Hostinger.
2. No painel DNS, crie um registro **CNAME** do seu domínio para o endereço que a Railway/Render/Grok te deu.
3. Ative HTTPS (quase sempre automático nesses provedores).

Cloudflare (DNS + HTTPS): [https://dash.cloudflare.com](https://dash.cloudflare.com)

---

## Opção D — VPS Contabo (recomendado se você já assinou)

Siga o passo a passo completo em **[TUTORIAL_CONTABO.md](TUTORIAL_CONTABO.md)**:

1. Instale Ubuntu no painel Contabo.
2. Entre por SSH (`ssh root@IP`).
3. Rode `bash deploy/contabo/instalar.sh`.
4. Abra `http://IP` ou, com domínio, `https://seu-dominio`.

O Caddy na frente do painel cuida do HTTPS. Os dados ficam no volume Docker `punx_punx_dados`.

Hostinger ou outro VPS: mesmo compose em `deploy/contabo/`. Guia geral: [HOSTING.md](HOSTING.md)

---

## Passo a passo do primeiro login (qualquer opção)

1. Abra o endereço do site.
2. Se aparecer **Criar administrador**, preencha nome, usuário e senha (mín. 3 caracteres) **só nesta primeira vez**.
3. Entre no painel.
4. Na lateral (**Usuários**), crie o operador da produção.
5. Teste em outro celular: abra o mesmo link → **Entrar** com o usuário que você criou → altere um número → no outro aparelho atualize e confira se o número é o mesmo.
6. Em qualquer tela, clique em **Baixar PDF**.

Se pedir para criar administrador de novo, o disco do servidor foi apagado: falta volume/`FABRICA_DATA` ou o Postgres do publish. Refaça a Opção B/C/D com disco permanente, ou publique de novo no Grok com o banco Postgres ligado.

---

## Checklist final

- [ ] Site abre sem erro
- [ ] Admin criado **uma** vez
- [ ] Operador criado
- [ ] Dois aparelhos veem o mesmo número
- [ ] PDF baixa com acentos
- [ ] Backup: baixe a cópia JSON de vez em quando (botão **Baixar cópia**) ou copie `dados_hospedagem/` / dump do Postgres
