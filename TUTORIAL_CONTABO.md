# Tutorial: Contabo + painel PUNX FIGHT

Este guia leva o painel da fábrica para o **VPS que você assinou na Contabo**, com HTTPS, login e dados que não somem quando o servidor reinicia.

O painel **não é um site estático**. Ele precisa de um computador Linux ligado 24h (o VPS), Docker e disco permanente. A Contabo entrega exatamente isso.

---

## O que a Contabo é (e o que não é)

| Na Contabo | No painel PUNX |
| --- | --- |
| **Customer Panel** (`my.contabo.com`) — conta, fatura, VPS | Não entra aqui o login da fábrica |
| **VPS** — servidor Linux com IP público | Onde o site fica no ar |
| **SSH** — você entra no servidor pelo terminal | Onde você instala o Docker |
| Firewall da Contabo | Libera as portas 22, 80 e 443 |

Você **não** “sobe um HTML” na Contabo. Você liga o VPS, instala o painel e abre o IP (ou o domínio) no navegador.

Eu **não consigo entrar no seu VPS daqui**: a Contabo não me deu IP nem senha. Os comandos abaixo são para **você** colar no servidor, depois que o VPS estiver instalado.

---

## Parte 1 — Usar a Contabo (primeira vez)

### 1. Entre no painel da conta

1. Abra [https://my.contabo.com](https://my.contabo.com).
2. Entre com o e-mail e a senha que a Contabo mandou (e-mail de login do **painel da conta**, separado da senha do servidor).
3. No primeiro acesso do painel novo, a Contabo pode pedir para **definir uma senha nova**. Anote essa senha.
4. Ative **MFA / 2FA** se a tela oferecer. Guarde os códigos de recuperação.

Documentação: [Como acessar o Customer Control Panel](https://contabo.com/blog/kb/103000268754-what-is-the-customer-control-panel-and-how-do-i-access-it/) · [Primeiro login no painel novo](https://help.contabo.com/en/support/solutions/articles/103000419642-migrating-to-the-new-customer-panel)

### 2. Instale o sistema no VPS

Se o servidor ainda não tiver sistema:

1. No painel, abra **Compute → VPS/VDS** (no painel antigo: **VPS control**).
2. Clique em **Install Instance** (ou **Reinstall**, se for reinstalar).
3. Escolha **Standard Image → Ubuntu 24.04** (ou 22.04).
4. Defina uma **senha de root** forte **ou** cole uma chave SSH. A senha pode ter sido pedida no pedido ou nesta instalação. A Contabo **não manda essa senha por e-mail**. Guarde-a.
5. Espere a instalação terminar (alguns minutos).

Guia oficial: [How do I install my Contabo server for the first time?](https://contabo.com/blog/kb/103000271913-how-do-i-install-my-contabo-server-for-the-first-time/)

### 3. Anote o IP e o usuário

No e-mail **“Your login data!”** (ou na lista do VPS) estão:

- **IP** do servidor, algo como `173.x.x.x`
- **usuário**: `root`

A **senha** é a que você definiu na instalação. Se perdeu: no VPS → **More → Reset credentials**. O servidor reinicia e a senha nova vale em 2–3 minutos.

[Onde achar os dados de login](https://help.contabo.com/en/support/solutions/articles/103000253457-where-can-i-find-my-server-login-details-) · [Primeiro acesso SSH](https://help.contabo.com/en/support/solutions/articles/103000271271-how-do-i-connect-to-my-contabo-server-for-the-first-time-)

### 4. Entre no servidor (SSH)

No **Windows**, abra o PowerShell e rode (troque o IP):

```powershell
ssh root@173.x.x.x
```

Na primeira vez digite `yes`. A senha **não aparece** enquanto você digita — é normal.

Se o SSH falhar, use o **VNC** do painel Contabo (console de emergência).

### 5. Firewall da Contabo

A senha **root** é a do servidor. O firewall fica no **painel da conta**, e são duas coisas separadas.

A Contabo deixa todas as portas abertas enquanto **nenhum** firewall estiver associado ao VPS. Se a tela de criar firewall travar, pule esta etapa e siga para o SSH. O instalador do painel PUNX liga o firewall do próprio Ubuntu (`ufw`) e libera 22, 80 e 443.

O firewall da Contabo só entra em ação **depois** que o VPS é associado a ele. A partir daí, tudo que não tiver regra é bloqueado. Por isso as regras vêm **antes** de associar o servidor.

Documentação: [Firewall Contabo](https://help.contabo.com/en/support/solutions/articles/103000390430-firewall-what-is-it-and-how-does-it-protect-my-vps-vds-) · [Portas liberadas por padrão](https://help.contabo.com/en/support/solutions/articles/103000406861-managing-port-access-and-os-level-firewall-on-your-server)

#### 5.1 Abra a página certa

1. Entre em [https://new.contabo.com](https://new.contabo.com) ou [https://my.contabo.com](https://my.contabo.com). Use a senha do **painel**, a mesma do login da conta. A senha root do servidor não abre esta tela.
2. No menu da esquerda, abra **Network Services**.
3. Clique em **Firewall** (em alguns textos da Contabo o item aparece como **Firewalling**).
4. O botão grande **Create** do topo do painel abre a loja para comprar outro servidor. Para o firewall, use o botão da própria página de Firewall.

Se o menu estiver em outro idioma, troque o idioma na barra de cima e procure de novo **Network Services → Firewall**.

#### 5.2 Crie o firewall (ainda sem regras)

Nesta primeira tela você só dá um nome. As portas vêm no passo seguinte.

1. Clique em **Create firewall** / **Create a new firewall**.
2. Em **Name**, digite: `punx-fabrica`
3. Em **Description**, pode deixar vazio ou escrever `Painel PUNX`.
4. Clique em **Create firewall**.
5. Volte à lista. O nome `punx-fabrica` precisa aparecer. **Clique no nome** para abrir os detalhes.

Se o botão não gravar:

- Confira se o campo **Name** está preenchido.
- Use só letras, números e hífen: `punx-fabrica`.
- Atualize a página (`F5`) e tente de novo.
- Troque de navegador ou abra uma janela anônima.
- Confirme que você está logado como dono da conta. Um usuário convidado pode não ter permissão.

#### 5.3 Crie as 3 regras de entrada

Abra o firewall clicando no nome. Na área **Inbound Rules**:

1. Clique em **Add rule to firewall**.
2. Preencha a primeira regra assim:

| Campo | O que escolher |
| --- | --- |
| Type of Traffic | **SSH** (ou Custom) |
| Protocol | **TCP** |
| Port(s) | `22` |
| Source(s) | **Any** |

3. Clique em **Add Rule**.
4. Repita **Add rule to firewall** mais duas vezes:

| Para | Type of Traffic | Protocol | Port(s) | Source(s) |
| --- | --- | --- | --- | --- |
| Site sem cadeado | **HTTP** ou Custom | **TCP** | `80` | **Any** |
| Site com cadeado | **HTTPS** | **TCP** | `443` | **Any** |

A Contabo também aceita as três portas numa regra só, no campo Port(s): `22,80,443`, protocolo **TCP**, origem **Any**. Três regras separadas ficam mais fáceis de conferir.

A regra permanente **DROP** que já aparece na lista é da própria Contabo. Ela fica. As regras novas são as de liberação (**Accept**).

#### 5.4 Só então associe o VPS

1. Dentro do firewall `punx-fabrica`, abra a aba **Active VPS/VDS**.
2. Adicione o seu servidor.
3. Clique em **Save** / salvar.
4. Confira se o VPS aparece nessa aba.

Faça isso **depois** das regras 22, 80 e 443. Se o VPS for associado antes, o SSH e o site param na hora. Nesse caso: tire o VPS dessa aba, ou na lista de firewalls use o ícone **X** em **Quick Action** para desativar o firewall. O console **VNC** do painel continua funcionando mesmo com o firewall ligado.

#### 5.5 Se preferir pular o firewall da Contabo

Pode seguir direto para o SSH. Sem firewall associado, a Contabo não bloqueia as portas. Depois da instalação, o Ubuntu fica com `ufw` liberando só 22, 80 e 443.

### 6. O que mais o painel Contabo faz

- **Start / Stop / Restart** do VPS
- **Snapshot** — foto do disco antes de uma mudança grande
- **Reset credentials** — nova senha root
- **Reinstall** — apaga o sistema e reinstala (apaga o site se você não tiver backup)
- **Auto Backup** — extra pago; vale a pena para a fábrica
- Faturas e renovação — em **Billing**

Não use **Reinstall** depois que o painel PUNX estiver no ar, a menos que você tenha backup do volume.

---

## Parte 2 — Colocar o painel PUNX no VPS

Com o SSH aberto (`root@IP`):

### Caminho rápido (recomendado)

```bash
apt-get update && apt-get install -y git
git clone https://github.com/santosdepaulak-ux/punx-fabrica-caneleiras.git /opt/punx
cd /opt/punx
bash deploy/contabo/instalar.sh
```

O script:

1. Instala Docker
2. Libera 22, 80 e 443 no firewall do Ubuntu (`ufw`)
3. Cria `.env` com `FABRICA_SECRET` aleatório
4. Sobe o painel + Caddy (HTTP no IP; HTTPS quando houver domínio)

### Sem domínio (primeiro teste)

O instalador deixa `FABRICA_HTTPS=0` e `DOMINIO=:80`. Abra no navegador:

```text
http://SEU-IP-CONTABO
```

Na primeira vez aparece **Criar administrador**. Crie **uma vez** e depois só **Entrar**.

### Com domínio e cadeado HTTPS

1. No DNS do domínio (Registro.br, Cloudflare, DuckDNS…), crie um registro **A**:
   - nome: `painel` (ou `@`)
   - valor: o **IP do VPS Contabo**
2. No servidor:

```bash
nano /opt/punx/.env
```

Ajuste:

```env
DOMINIO=painel.seudominio.com.br
PUBLIC_BASE_URL=https://painel.seudominio.com.br
FABRICA_HTTPS=1
```

3. Suba de novo:

```bash
cd /opt/punx
docker compose -f deploy/contabo/docker-compose.yml --env-file .env up -d --build
```

O Caddy pede o certificado sozinho. Abra `https://painel.seudominio.com.br`.

Domínio grátis temporário: [DuckDNS](https://www.duckdns.org) apontando para o IP.

### E-mail, WhatsApp e backup (opcional)

No mesmo `.env`:

```env
SMTP_HOST=smtp.seuprovedor.com
SMTP_PORT=587
SMTP_USER=...
SMTP_PASS=...
SMTP_FROM=noreply@seudominio.com.br
WHATSAPP_CALLMEBOT_KEY=
```

Reinicie: `docker compose -f deploy/contabo/docker-compose.yml --env-file .env up -d`

---

## Parte 3 — Dia a dia no servidor

```bash
cd /opt/punx

# ver se está no ar
docker compose -f deploy/contabo/docker-compose.yml --env-file .env ps

# logs
docker compose -f deploy/contabo/docker-compose.yml --env-file .env logs -f --tail=100

# atualizar o código (depois de um push no GitHub)
git pull
docker compose -f deploy/contabo/docker-compose.yml --env-file .env up -d --build

# backup do banco SQLite (volume Docker punx_punx_dados)
docker volume ls
docker run --rm -v punx_punx_dados:/data -v "$PWD":/backup ubuntu \
  tar czf /backup/punx-dados-$(date +%F).tgz -C /data .
```

Confira o nome real com `docker volume ls` (procure `punx_dados`). Se o volume se chamar `punx_punx_dados`, use esse nome no comando de backup.

---

## Checklist

- [ ] Entrei em `my.contabo.com` e o VPS está **Running**
- [ ] Ubuntu instalado, senha root guardada
- [ ] SSH funciona (`ssh root@IP`)
- [ ] Se criou o firewall da Contabo: regras 22, 80 e 443 existem **antes** de associar o VPS. Se não conseguiu criar, o firewall da Contabo ficou sem associação e o SSH segue liberado
- [ ] `instalar.sh` terminou sem erro
- [ ] `http://IP` (ou `https://dominio`) abre o login PUNX
- [ ] Admin criado **uma** vez
- [ ] Outro celular vê o mesmo número depois de salvar
- [ ] Snapshot ou Auto Backup ligado na Contabo

---

## Problemas comuns

| Sintoma | O que fazer |
| --- | --- |
| Não consigo criar o firewall | Name preenchido (`punx-fabrica`); página **Network Services → Firewall**; ou pule esta etapa e siga no SSH |
| SSH parou depois do firewall | VPS associado sem a regra 22. Tire o VPS da aba **Active VPS/VDS** ou desative o firewall no **X** |
| Site não abre | Firewall Contabo associado sem 80/443; ou Docker parado (`docker ps`) |
| Abre só com `:8501` | Você subiu o `docker-compose.yml` antigo. Use `deploy/contabo/docker-compose.yml` |
| Pede para criar admin de novo | Volume apagado (reinstall do VPS). Restaure o backup |
| HTTPS não sai | DNS A ainda não aponta para o IP; espere alguns minutos e veja os logs do Caddy |
| `Permission denied` no SSH | Usuário `root`; senha da **instalação**, não a do painel Contabo |

Quando o VPS estiver instalado e você tiver o IP, posso te guiar comando a comando. Não envie a senha root neste chat.
