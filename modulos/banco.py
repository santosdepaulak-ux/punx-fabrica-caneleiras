"""SQLite local. Um arquivo só, lido e gravado por quem estiver na rede da fábrica."""

from __future__ import annotations

import csv
import io
import json
import shutil
import sqlite3
import zipfile
from datetime import date, datetime, timedelta

from modulos import calculos
from modulos.caminhos import BANCO, RAIZ, SCHEMA
from modulos.formato import inteiro_positivo, nao_negativo, texto

TABELAS_CSV = (
    "usuarios",
    "fixos",
    "produtos_ml",
    "produtos_shopee",
    "producao_diaria",
    "materiais_dia",
    "estoque_tecidos",
    "estoque_outros",
    "vendas",
    "config",
    "alertas_estoque",
)

FIXOS_BASE = (
    "Aluguel do ponto/espaço",
    "Salários e mão de obra",
    "Energia elétrica",
    "Água",
    "Internet/telefone",
    "Material de limpeza e consumo",
    "Manutenção e reparos",
    "Marketing/divulgação",
    "Embalagens e insumos fixos",
    "Contador/encargos fixos",
    "Outro 1",
    "Outro 2",
)

MATERIAIS_BASE = (
    ("Courvin", "m"),
    ("Espuma D33 (20 mm)", "m"),
    ("EVA 5 mm", "m"),
    ("Tecido acoplado", "m"),
    ("Viés", "m"),
    ("Velcro macho", "m"),
    ("Velcro fêmea", "m"),
    ("Cola de contato", "g"),
)

TECIDOS_BASE = (
    ("Courvin", 0.189),
    ("Espuma D33 (20 mm)", 0.132),
    ("EVA 5 mm", 0.183),
    ("Tecido acoplado", 0.189),
)

OUTROS_BASE = (
    ("Viés", 2.052, "m"),
    ("Velcro macho", 0.36, "m"),
    ("Velcro fêmea", 0.36, "m"),
    ("Cola de contato", 112.5, "g"),
    ("Linha", None, "un"),
    ("Embalagem", None, "un"),
)


def agora() -> str:
    return datetime.now().isoformat(timespec="seconds")


def conectar() -> sqlite3.Connection:
    con = sqlite3.connect(BANCO, timeout=20)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA journal_mode=WAL")
    con.execute("PRAGMA busy_timeout=8000")
    con.execute("PRAGMA foreign_keys=ON")
    return con


def apos_gravar() -> None:
    try:
        import streamlit as st

        st.cache_data.clear()
    except Exception:
        return


def _subir_revisao(con: sqlite3.Connection) -> None:
    atual = con.execute("SELECT valor FROM config WHERE chave = ?", ("revisao",)).fetchone()
    numero = 1 if atual is None or atual["valor"] is None else int(float(atual["valor"])) + 1
    con.execute(
        "INSERT INTO config (chave, valor) VALUES (?, ?) ON CONFLICT(chave) DO UPDATE SET valor = excluded.valor",
        ("revisao", str(numero)),
    )


def iniciar() -> None:
    BANCO.parent.mkdir(parents=True, exist_ok=True)
    (RAIZ / "relatorios").mkdir(parents=True, exist_ok=True)
    novo = not BANCO.exists()
    with conectar() as con:
        con.executescript(SCHEMA.read_text(encoding="utf-8"))
        if con.execute("SELECT 1 FROM usuarios LIMIT 1").fetchone() is None:
            _semear(con)
        con.commit()
    if not novo:
        _backup_se_preciso()


def _backup_se_preciso() -> None:
    if not BANCO.exists():
        return
    backups = sorted(RAIZ.glob("dados_backup_*.db"))
    if backups:
        try:
            ultima = datetime.strptime(backups[-1].stem.replace("dados_backup_", ""), "%Y-%m-%d")
        except ValueError:
            ultima = datetime.min
        if datetime.now() - ultima < timedelta(days=7):
            return
    elif datetime.now() - datetime.fromtimestamp(BANCO.stat().st_mtime) < timedelta(days=7):
        return
    destino = RAIZ / f"dados_backup_{date.today().isoformat()}.db"
    if not destino.exists():
        shutil.copy2(BANCO, destino)


def _config_padrao() -> dict:
    return {
        "empresa": "Fábrica de caneleiras",
        "dias_mes": "30",
        "margem": "0.30",
        "comissao_ml": "0.105",
        "comissao_shopee": "0.14",
        "taxa_shopee": "20",
        "faixa_shopee": "2",
        "faixas_shopee": json.dumps(calculos.FAIXAS_PADRAO, ensure_ascii=False),
        "limiar_estoque": "0",
        "logo": "assets/logo.png",
        "exemplo": "1",
        "revisao": "1",
    }


def _semear(con: sqlite3.Connection) -> None:
    from modulos.auth import hash_senha

    salt, digest = hash_senha("admin")
    con.execute(
        """
        INSERT INTO usuarios (login, nome, senha_hash, salt, perfil, ativo, criado_em, senha_inicial)
        VALUES (?, ?, ?, ?, 'admin', 1, ?, 1)
        """,
        ("admin", "Administradora", digest, salt, agora()),
    )
    for chave, valor in _config_padrao().items():
        con.execute("INSERT INTO config (chave, valor) VALUES (?, ?)", (chave, valor))
    # Valores marcados como exemplo. Dá para apagar na tela Configurações.
    exemplos_fixos = {"Aluguel do ponto/espaço": 1800.0, "Salários e mão de obra": 3200.0, "Energia elétrica": 280.0}
    for ordem, nome in enumerate(FIXOS_BASE, start=1):
        con.execute(
            "INSERT INTO fixos (ordem, descricao, valor) VALUES (?, ?, ?)",
            (ordem, nome, exemplos_fixos.get(nome)),
        )
    for ordem, (nome, unidade) in enumerate(MATERIAIS_BASE, start=1):
        con.execute(
            "INSERT INTO materiais_dia (ordem, material, consumo, unidade, custo_unitario) VALUES (?, ?, ?, ?, ?)",
            (ordem, nome, None, unidade, None),
        )
    for ordem, (nome, comprimento) in enumerate(TECIDOS_BASE, start=1):
        con.execute(
            "INSERT INTO estoque_tecidos (ordem, material, largura, comprimento, estoque_m2, minimo) VALUES (?, ?, ?, ?, ?, ?)",
            (ordem, nome, None, comprimento, 5.0 if nome == "Courvin" else None, 1.0),
        )
    for ordem, (nome, consumo, unidade) in enumerate(OUTROS_BASE, start=1):
        con.execute(
            "INSERT INTO estoque_outros (ordem, material, consumo, estoque, unidade, minimo) VALUES (?, ?, ?, ?, ?, ?)",
            (ordem, nome, consumo, 20.0 if nome == "Viés" else None, unidade, None),
        )
    con.execute(
        "INSERT INTO producao_diaria (data, quantidade, usuario, criado_em) VALUES (?, ?, ?, ?)",
        (date.today().isoformat(), 12, "exemplo", agora()),
    )
    con.execute(
        "INSERT INTO produtos_ml (ordem, nome, quantidade, preco) VALUES (1, ?, 4, 49.9)",
        ("Caneleira acolchoada (exemplo)",),
    )
    con.execute(
        "INSERT INTO produtos_shopee (ordem, nome, quantidade, preco) VALUES (1, ?, 3, 45.0)",
        ("Caneleira acolchoada (exemplo)",),
    )
    con.execute(
        """
        INSERT INTO vendas (data, canal, produto, quantidade, preco, comissao, lucro, usuario, criado_em)
        VALUES (?, 'Direta', ?, 2, 40, 0, NULL, 'exemplo', ?)
        """,
        (date.today().isoformat(), "Caneleira acolchoada (exemplo)", agora()),
    )
    _sincronizar_alertas(con)


def config_get(chave: str, padrao: str = "") -> str:
    with conectar() as con:
        row = con.execute("SELECT valor FROM config WHERE chave = ?", (chave,)).fetchone()
    if row is None or row["valor"] is None:
        return padrao
    return str(row["valor"])


def config_float(chave: str, padrao: float) -> float:
    try:
        return float(config_get(chave, str(padrao)))
    except ValueError:
        return padrao


def config_int(chave: str, padrao: int) -> int:
    return int(round(config_float(chave, padrao)))


def config_set(pares: dict) -> None:
    with conectar() as con:
        for chave, valor in pares.items():
            con.execute(
                """
                INSERT INTO config (chave, valor) VALUES (?, ?)
                ON CONFLICT(chave) DO UPDATE SET valor = excluded.valor
                """,
                (chave, "" if valor is None else str(valor)),
            )
        _subir_revisao(con)
        con.commit()
    apos_gravar()


def faixas() -> list[dict]:
    try:
        bruto = json.loads(config_get("faixas_shopee", "[]"))
    except json.JSONDecodeError:
        bruto = []
    if not isinstance(bruto, list) or len(bruto) != 4:
        return [dict(item) for item in calculos.FAIXAS_PADRAO]
    saida = []
    for item, padrao in zip(bruto, calculos.FAIXAS_PADRAO):
        if not isinstance(item, dict):
            saida.append(dict(padrao))
            continue
        comissao, _ = nao_negativo(item.get("comissao"))
        taxa, _ = nao_negativo(item.get("taxa"))
        ate, _ = nao_negativo(item.get("ate")) if item.get("ate") is not None else (None, None)
        saida.append(
            {
                "rotulo": texto(item.get("rotulo")) or padrao["rotulo"],
                "ate": ate,
                "comissao": padrao["comissao"] if comissao is None else min(comissao, 0.99),
                "taxa": padrao["taxa"] if taxa is None else taxa,
            }
        )
    return saida


def faixa_atual() -> dict:
    lista = faixas()
    indice = config_int("faixa_shopee", 2)
    if indice < 0 or indice >= len(lista):
        indice = 2
    return lista[indice]


def _linhas(sql: str, parametros=()):
    with conectar() as con:
        return [dict(row) for row in con.execute(sql, parametros).fetchall()]


def listar_fixos():
    return _linhas("SELECT descricao, valor FROM fixos ORDER BY ordem, id")


def listar_produtos(tabela: str):
    if tabela not in {"produtos_ml", "produtos_shopee"}:
        raise ValueError("tabela")
    return _linhas(f"SELECT nome, quantidade, preco FROM {tabela} ORDER BY ordem, id")


def listar_materiais():
    return _linhas("SELECT material, consumo, unidade, custo_unitario FROM materiais_dia ORDER BY ordem, id")


def listar_tecidos():
    return _linhas(
        "SELECT material, largura, comprimento, estoque_m2, minimo FROM estoque_tecidos ORDER BY ordem, id"
    )


def listar_outros():
    return _linhas(
        "SELECT material, consumo, estoque, unidade, minimo FROM estoque_outros ORDER BY ordem, id"
    )


def producao_de(dia: str):
    with conectar() as con:
        row = con.execute("SELECT quantidade FROM producao_diaria WHERE data = ?", (dia,)).fetchone()
    return None if row is None else int(row["quantidade"])


def producao_periodo(dias: int = 14):
    fim = date.today()
    inicio = fim - timedelta(days=dias - 1)
    with conectar() as con:
        rows = con.execute(
            "SELECT data, quantidade FROM producao_diaria WHERE data >= ? AND data <= ? ORDER BY data",
            (inicio.isoformat(), fim.isoformat()),
        ).fetchall()
    mapa = {row["data"]: int(row["quantidade"]) for row in rows}
    saida = []
    cursor = inicio
    while cursor <= fim:
        saida.append({"data": cursor.isoformat(), "quantidade": mapa.get(cursor.isoformat(), 0)})
        cursor += timedelta(days=1)
    return saida


def listar_vendas():
    return _linhas("SELECT * FROM vendas ORDER BY data DESC, id DESC")


def salvar_fixos(linhas: list[dict]) -> list[str]:
    avisos = []
    gravar = []
    for item in linhas[:80]:
        valor, aviso = nao_negativo(item.get("valor"))
        if aviso:
            avisos.append(aviso)
        gravar.append((texto(item.get("descricao")), valor))
    _trocar("fixos", ["ordem", "descricao", "valor"], [(i + 1, *linha) for i, linha in enumerate(gravar)])
    return avisos


def salvar_produtos(tabela: str, linhas: list[dict]) -> list[str]:
    if tabela not in {"produtos_ml", "produtos_shopee"}:
        raise ValueError("tabela")
    avisos = []
    gravar = []
    for item in linhas[:20]:
        qtd, aviso_q = inteiro_positivo(item.get("quantidade"))
        preco, aviso_p = nao_negativo(item.get("preco"))
        avisos.extend(a for a in (aviso_q, aviso_p) if a)
        gravar.append((texto(item.get("nome")), qtd, preco))
    _trocar(tabela, ["ordem", "nome", "quantidade", "preco"], [(i + 1, *linha) for i, linha in enumerate(gravar)])
    return avisos


def salvar_materiais(linhas: list[dict]) -> list[str]:
    avisos = []
    gravar = []
    for item in linhas[:10]:
        consumo, a1 = nao_negativo(item.get("consumo"))
        custo, a2 = nao_negativo(item.get("custo_unitario"))
        avisos.extend(a for a in (a1, a2) if a)
        gravar.append((texto(item.get("material")), consumo, texto(item.get("unidade"), 20), custo))
    _trocar(
        "materiais_dia",
        ["ordem", "material", "consumo", "unidade", "custo_unitario"],
        [(i + 1, *linha) for i, linha in enumerate(gravar)],
    )
    return avisos


def salvar_tecidos(linhas: list[dict]) -> list[str]:
    avisos = []
    gravar = []
    for item in linhas[:40]:
        largura, a1 = nao_negativo(item.get("largura"))
        comprimento, a2 = nao_negativo(item.get("comprimento"))
        estoque, a3 = nao_negativo(item.get("estoque_m2"))
        minimo, a4 = nao_negativo(item.get("minimo"))
        avisos.extend(a for a in (a1, a2, a3, a4) if a)
        gravar.append((texto(item.get("material")), largura, comprimento, estoque, minimo))
    with conectar() as con:
        _trocar_con(
            con,
            "estoque_tecidos",
            ["ordem", "material", "largura", "comprimento", "estoque_m2", "minimo"],
            [(i + 1, *linha) for i, linha in enumerate(gravar)],
        )
        _sincronizar_alertas(con)
        _subir_revisao(con)
        con.commit()
    apos_gravar()
    return avisos


def salvar_outros(linhas: list[dict]) -> list[str]:
    avisos = []
    gravar = []
    for item in linhas[:40]:
        consumo, a1 = nao_negativo(item.get("consumo"))
        estoque, a2 = nao_negativo(item.get("estoque"))
        minimo, a3 = nao_negativo(item.get("minimo"))
        avisos.extend(a for a in (a1, a2, a3) if a)
        gravar.append((texto(item.get("material")), consumo, estoque, texto(item.get("unidade"), 20), minimo))
    with conectar() as con:
        _trocar_con(
            con,
            "estoque_outros",
            ["ordem", "material", "consumo", "estoque", "unidade", "minimo"],
            [(i + 1, *linha) for i, linha in enumerate(gravar)],
        )
        _sincronizar_alertas(con)
        _subir_revisao(con)
        con.commit()
    apos_gravar()
    return avisos


def salvar_producao(dia: str, quantidade: int, usuario: str) -> None:
    with conectar() as con:
        con.execute(
            """
            INSERT INTO producao_diaria (data, quantidade, usuario, criado_em)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(data) DO UPDATE SET quantidade = excluded.quantidade, usuario = excluded.usuario, criado_em = excluded.criado_em
            """,
            (dia, int(quantidade), usuario, agora()),
        )
        _subir_revisao(con)
        con.commit()
    apos_gravar()


def inserir_venda(registro: dict) -> None:
    with conectar() as con:
        con.execute(
            """
            INSERT INTO vendas (data, canal, produto, quantidade, preco, comissao, lucro, usuario, criado_em)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                registro["data"],
                registro["canal"],
                texto(registro.get("produto")),
                registro["quantidade"],
                registro["preco"],
                registro["comissao"],
                registro["lucro"],
                texto(registro.get("usuario"), 80),
                agora(),
            ),
        )
        _subir_revisao(con)
        con.commit()
    apos_gravar()


def _sincronizar_alertas(con: sqlite3.Connection) -> None:
    con.execute("DELETE FROM alertas_estoque")
    for row in con.execute("SELECT material, minimo FROM estoque_tecidos"):
        if row["material"] and row["minimo"] is not None:
            con.execute(
                "INSERT OR REPLACE INTO alertas_estoque (material, tipo, minimo) VALUES (?, 'tecido', ?)",
                (row["material"], row["minimo"]),
            )
    for row in con.execute("SELECT material, minimo FROM estoque_outros"):
        if row["material"] and row["minimo"] is not None:
            con.execute(
                "INSERT OR REPLACE INTO alertas_estoque (material, tipo, minimo) VALUES (?, 'outro', ?)",
                (row["material"], row["minimo"]),
            )


def _trocar(tabela: str, colunas: list[str], linhas: list[tuple]) -> None:
    with conectar() as con:
        _trocar_con(con, tabela, colunas, linhas)
        _subir_revisao(con)
        con.commit()
    apos_gravar()


def _trocar_con(con, tabela: str, colunas: list[str], linhas: list[tuple]) -> None:
    marcas = ", ".join("?" for _ in colunas)
    nomes = ", ".join(colunas)
    con.execute(f"DELETE FROM {tabela}")
    if linhas:
        con.executemany(f"INSERT INTO {tabela} ({nomes}) VALUES ({marcas})", linhas)


def apagar_exemplo() -> None:
    with conectar() as con:
        con.execute("UPDATE fixos SET valor = NULL")
        con.execute("UPDATE materiais_dia SET consumo = NULL, custo_unitario = NULL")
        con.execute("UPDATE estoque_tecidos SET estoque_m2 = NULL")
        con.execute("UPDATE estoque_outros SET estoque = NULL")
        con.execute("DELETE FROM produtos_ml")
        con.execute("DELETE FROM produtos_shopee")
        con.execute("DELETE FROM producao_diaria")
        con.execute("DELETE FROM vendas")
        con.execute(
            "INSERT INTO config (chave, valor) VALUES ('exemplo', '0') ON CONFLICT(chave) DO UPDATE SET valor = '0'"
        )
        _subir_revisao(con)
        con.commit()
    apos_gravar()


def limpar_lancamentos() -> None:
    with conectar() as con:
        for tabela in (
            "fixos",
            "produtos_ml",
            "produtos_shopee",
            "producao_diaria",
            "materiais_dia",
            "estoque_tecidos",
            "estoque_outros",
            "vendas",
            "alertas_estoque",
        ):
            con.execute(f"DELETE FROM {tabela}")
        for ordem, nome in enumerate(FIXOS_BASE, start=1):
            con.execute("INSERT INTO fixos (ordem, descricao, valor) VALUES (?, ?, NULL)", (ordem, nome))
        for ordem, (nome, unidade) in enumerate(MATERIAIS_BASE, start=1):
            con.execute(
                "INSERT INTO materiais_dia (ordem, material, unidade) VALUES (?, ?, ?)",
                (ordem, nome, unidade),
            )
        for ordem, (nome, comprimento) in enumerate(TECIDOS_BASE, start=1):
            con.execute(
                "INSERT INTO estoque_tecidos (ordem, material, comprimento) VALUES (?, ?, ?)",
                (ordem, nome, comprimento),
            )
        for ordem, (nome, consumo, unidade) in enumerate(OUTROS_BASE, start=1):
            con.execute(
                "INSERT INTO estoque_outros (ordem, material, consumo, unidade) VALUES (?, ?, ?, ?)",
                (ordem, nome, consumo, unidade),
            )
        con.execute(
            "INSERT INTO config (chave, valor) VALUES ('exemplo', '0') ON CONFLICT(chave) DO UPDATE SET valor = '0'"
        )
        _subir_revisao(con)
        con.commit()
    apos_gravar()


def exportar_zip() -> bytes:
    memoria = io.BytesIO()
    with conectar() as con, zipfile.ZipFile(memoria, "w", zipfile.ZIP_DEFLATED) as pacote:
        for tabela in TABELAS_CSV:
            if tabela == "usuarios":
                continue
            rows = con.execute(f"SELECT * FROM {tabela}").fetchall()
            buffer = io.StringIO()
            if rows:
                colunas = rows[0].keys()
                escritor = csv.DictWriter(buffer, fieldnames=colunas, delimiter=";", lineterminator="\n")
                escritor.writeheader()
                for row in rows:
                    escritor.writerow({chave: row[chave] for chave in colunas})
            pacote.writestr(f"{tabela}.csv", "\ufeff" + buffer.getvalue())
    return memoria.getvalue()


def restaurar_zip(conteudo: bytes) -> None:
    with zipfile.ZipFile(io.BytesIO(conteudo)) as pacote:
        nomes = [nome for nome in pacote.namelist() if "/" not in nome and nome.endswith(".csv")]
        with conectar() as con:
            for nome in nomes:
                tabela = nome[:-4]
                if tabela not in TABELAS_CSV or tabela == "usuarios":
                    continue
                bruto = pacote.read(nome).decode("utf-8-sig")
                leitor = csv.DictReader(io.StringIO(bruto), delimiter=";")
                colunas = [c for c in (leitor.fieldnames or []) if c and c.replace("_", "").isalnum()]
                if not colunas:
                    continue
                linhas = []
                for item in leitor:
                    linhas.append(tuple(item.get(coluna) or None for coluna in colunas))
                _trocar_con(con, tabela, colunas, linhas)
            _subir_revisao(con)
            con.commit()
    apos_gravar()


def custo_materiais_dia() -> float:
    total = 0.0
    for linha in listar_materiais():
        if linha["consumo"] is not None and linha["custo_unitario"] is not None:
            total += float(linha["consumo"]) * float(linha["custo_unitario"])
    return total


def fixo_mes() -> float:
    return calculos.somar(linha["valor"] for linha in listar_fixos())


def custos_atuais():
    return calculos.custo_producao(
        fixo_mes(),
        config_int("dias_mes", 30),
        custo_materiais_dia(),
        producao_de(date.today().isoformat()) or 0,
    )

