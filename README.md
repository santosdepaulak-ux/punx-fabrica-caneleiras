# PUNX FIGHT · painel de caneleiras

Painel de estoque, custos, preço e vendas. Cada caneleira é uma perna de 50 cm × 45 cm (0,50 m × 0,45 m, 0,225 m²). Um par são duas pernas.

## Hospedar na internet (todos veem os mesmos números)

O site em `web/` grava logins e lançamentos no **servidor** (Postgres no publish / SQLite no Docker). Qualquer pessoa pode abrir o link; só entra no painel com o usuário e a senha que **você** criou (admin uma vez no primeiro acesso). Em cada tela há **Baixar PDF**.

```bat
copy .env.example .env
docker compose up -d --build
```

Abra `http://SEU-IP:8501`, crie o administrador e cadastre o operador.

- Tutorial (domínio grátis + login que fica salvo): **[TUTORIAL_DOMINIO.md](TUTORIAL_DOMINIO.md)**
- Hospedagem / VPS: **[HOSTING.md](HOSTING.md)**

## No computador da fábrica (Wi-Fi local)

`streamlit run painel_local.py` — todos na rede leem e gravam o mesmo `dados.sqlite` neste PC.

## Como abrir no Windows (fábrica)

1. Instale o Python 3 em [python.org](https://www.python.org/downloads/windows/). Na instalação, marque **Add python.exe to PATH**.
2. Copie esta pasta para o computador da fábrica, por exemplo `C:\caneleiras`.
3. Abra o Prompt de Comando nessa pasta. No Explorador de Arquivos, clique na barra de endereço, digite `cmd` e pressione Enter.
4. Instale os pacotes, uma vez:

```bat
pip install -r requirements.txt
```

5. Ligue o painel para o computador e para a rede da empresa:

```bat
streamlit run painel_local.py --server.address 0.0.0.0 --server.port 8501
```

6. No computador da dona, abra [http://localhost:8501](http://localhost:8501).
7. Para os sócios, no mesmo Wi-Fi, descubra o IP da máquina:
   - No Prompt de Comando, digite `ipconfig`.
   - Procure **Adaptador de Rede sem Fio Wi-Fi** e a linha **Endereço IPv4**, algo como `192.168.0.15`.
   - No celular ou no outro computador, abra `http://192.168.0.15:8501` (troque pelo IPv4 que apareceu).
8. Entre com o usuário `admin` e a senha `admin`. Troque essa senha em **Meus dados** no primeiro dia. O aviso não trava o painel.
9. Para fechar, volte ao Prompt de Comando e pressione `Ctrl+C`.

O painel atualiza sozinho cerca de 5 segundos depois que outra pessoa salva, desde que você não esteja no meio de uma edição. Se estiver editando, clique em **Salvar** ou em **Descartar alterações**.

## Abas do site (`web/`)

- **Gestão** — resumo do dia, alertas e atalhos.
- **Meta diária** — lance quantas caneleiras saíram em cada dia, compare com ontem, veja sequência no alvo, últimos 7 dias e o calendário do mês.
- **Custos fixos / Mercado Livre / Shopee / Painel / Estoque** — custos, preços e materiais.
- **Usuários** (só admin) — lista todas as contas e define permissão **admin** ou **operador**.

## O que cada pessoa pode fazer

**Administrador** vê tudo: custos fixos, taxas do Mercado Livre e da Shopee, meta diária, usuários e permissões.

**Operador** lança produção do dia, estoque e números do Painel. Não muda taxa, custo fixo, meta nem usuários.

Para criar alguém: entre como admin, abra a aba **Usuários**, informe nome, login, senha (mínimo 3 caracteres) e a permissão.

## Números de exemplo

Na primeira abertura há valores de exemplo: aluguel, salários, energia, 12 caneleiras produzidas hoje, um produto em cada canal e uma venda. A tela avisa. Em **Configurações**, o botão **Apagar dados de exemplo** zera esses valores e mantém as listas prontas para preencher. Digitar `APAGAR` e clicar em **Limpar lançamentos** zera os lançamentos e mantém os usuários.

Nos campos, use ponto no decimal: `1500.50` aparece nos resultados como R$ 1.500,50. Campo vazio vira —. Número negativo é ignorado, com um aviso.

## Onde ficam os arquivos

- `dados.sqlite` — estoque, custos, vendas e usuários. Não apague se quiser conservar o histórico.
- `dados_backup_AAAA-MM-DD.db` — cópia automática quando o último backup tem mais de 7 dias.
- `relatorios/` — PDFs gerados, no formato `AAAA-MM-DD_tela.pdf`.
- `assets/logo.png` — coloque a logo aqui (PNG ou JPG). Se o arquivo não existir, o painel usa um desenho vermelho e avisa.

Em **Configurações** dá para baixar um ZIP com os CSVs e restaurar um ZIP ou um arquivo `.db`.

## Estrutura

```
app.py                  comando de abertura
requirements.txt
README.md
.streamlit/config.toml  cores e porta 8501
sql/schema.sql          tabelas do arquivo local
assets/fontes/          fontes do PDF, com acento
assets/logo.png         opcional
relatorios/             PDFs
modulos/                contas, cálculos, telas e PDF
```

Tabelas em `dados.sqlite`: `usuarios`, `fixos`, `produtos_ml`, `produtos_shopee`, `producao_diaria`, `materiais_dia`, `estoque_tecidos`, `estoque_outros`, `vendas`, `config`, `alertas_estoque`. Percentuais ficam em decimal (10,50% é 0,105). Reais ficam como número. Quantidade de peças fica inteira.
