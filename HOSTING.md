# Hospedar o painel PUNX FIGHT

O site grava **usuários e números no servidor** (arquivo SQLite). Quem abrir o mesmo endereço vê os mesmos valores.

## O que sobe

- Pasta `web/` (código do site)
- `Dockerfile` + `docker-compose.yml`
- Volume `dados_hospedagem/` (criado na primeira subida; faça backup deste pasta)

## Subir no seu computador (teste)

1. Instale [Docker Desktop](https://www.docker.com/products/docker-desktop/).
2. Na pasta do projeto:

```bat
copy .env.example .env
```

3. Abra o `.env` e troque `FABRICA_SECRET` por um texto longo aleatório.
4. Suba:

```bat
docker compose up -d --build
```

5. Abra [http://localhost:8501](http://localhost:8501).
6. No **primeiro acesso**, crie o administrador (usuário + senha).
7. Com o admin, cadastre o operador na lateral.

Para parar: `docker compose down` (os dados ficam em `dados_hospedagem/`).

## Sem Docker (VPS Linux)

```bash
cd web
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
export FABRICA_SECRET='seu-segredo-longo'
export FABRICA_DATA=/var/lib/punx
mkdir -p "$FABRICA_DATA"
python -m uvicorn app:app --host 0.0.0.0 --port 8501
```

Coloque um proxy (Nginx/Caddy) na frente com HTTPS e defina `FABRICA_HTTPS=1`.

## Hospedagens baratas (recomendadas)

| Opção | Faixa de preço | Por quê |
| --- | --- | --- |
| **Oracle Cloud Free Tier** | Grátis (sempre) | VPS ARM com IP fixo. Ideal se você topa configurar Linux + Docker. |
| **Render** | Grátis limitado / pago barato | Sobe a partir do Docker. No plano grátis o disco pode apagar ao dormir — use plano pago pequeno se precisar guardar os números. |
| **Railway** | Crédito mensal + barato | Docker fácil. Anexe um volume para `/data`. |
| **Fly.io** | Grátis generoso / barato | Bom para app pequeno com volume. |
| **Hostinger VPS** ou **Contabo** | ~R$ 20–40/mês | VPS simples no Brasil/Europa: você instala Docker e cola o `docker compose up`. |
| **PythonAnywhere** | Grátis limitado | Só se adaptar o WSGI; para este projeto o caminho mais fácil é VPS + Docker. |

### Melhor custo-benefício na prática

1. **Querer grátis e não se importar em aprender Linux:** Oracle Cloud Free Tier + Docker.
2. **Querer o mais simples e pagar pouco:** Hostinger VPS ou Contabo + Docker Compose (este repositório).
3. **Querer clicar e publicar:** Railway ou Render com o `Dockerfile` desta pasta e um **volume** montado em `/data`.

## Checklist depois de hospedar

- [ ] `FABRICA_SECRET` definido e guardado
- [ ] HTTPS ligado (`FABRICA_HTTPS=1` atrás do certificado)
- [ ] Volume `/data` com backup (copie `fabrica.sqlite`)
- [ ] Admin criado no primeiro acesso
- [ ] Operador criado pelo admin
- [ ] Teste: no PC digite um número; no celular (outro login) o mesmo número aparece após atualizar

## Painel completo da fábrica (Streamlit no PC ou VPS)

Se quiser PDF, vendas e Wi-Fi local no computador da fábrica:

```bat
pip install -r requirements.txt
streamlit run painel_local.py --server.address 0.0.0.0 --server.port 8501
```

Os dados ficam em `dados.sqlite` na pasta do projeto.
