"""Persistência em SQLite.

No computador da fábrica, um arquivo dados.sqlite. No painel publicado,
um arquivo por conta confirmada. Sem conta, nenhuma leitura e nenhuma gravação.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pandas as pd

import acesso
from calculos import FAIXA_SHOPEE_PADRAO
from formato import para_nao_negativo, para_texto, vazio

DB_PATH = Path(__file__).resolve().parent / "dados.sqlite"

SCHEMA = """
CREATE TABLE IF NOT EXISTS parametros (
    chave TEXT PRIMARY KEY,
    valor TEXT
);

CREATE TABLE IF NOT EXISTS custos_fixos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ordem INTEGER NOT NULL,
    descricao TEXT,
    valor REAL
);

CREATE TABLE IF NOT EXISTS produtos_ml (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ordem INTEGER NOT NULL,
    nome TEXT,
    quantidade REAL,
    preco REAL
);

CREATE TABLE IF NOT EXISTS produtos_shopee (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ordem INTEGER NOT NULL,
    nome TEXT,
    quantidade REAL,
    preco REAL
);

CREATE TABLE IF NOT EXISTS materiais_dia (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ordem INTEGER NOT NULL,
    material TEXT,
    consumo REAL,
    unidade TEXT,
    custo_unitario REAL
);

CREATE TABLE IF NOT EXISTS estoque_tecidos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ordem INTEGER NOT NULL,
    material TEXT,
    largura REAL,
    comprimento REAL,
    estoque_m2 REAL
);

CREATE TABLE IF NOT EXISTS estoque_outros (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ordem INTEGER NOT NULL,
    material TEXT,
    consumo REAL,
    estoque REAL
);
"""


def usar_arquivo_local() -> bool:
    return acesso.arquivo_local_pedido()


def _id_sessao() -> str | None:
    try:
        from streamlit.runtime.scriptrunner import get_script_run_ctx

        ctx = get_script_run_ctx()
        if ctx is not None and getattr(ctx, "session_id", None):
            return str(ctx.session_id)
    except Exception:
        return None
    return None


def liberar_acesso() -> bool:
    """Define qual arquivo esta visita pode usar. False: não abrir nada."""
    import streamlit as st

    if acesso.publicado():
        sub = acesso.sub_confirmado()
        caminho = acesso.decidir_caminho(True, sub, DB_PATH)
    elif acesso.arquivo_local_pedido():
        caminho = acesso.decidir_caminho(
            False, None, DB_PATH, local_explicito=True
        )
    else:
        sessao = _id_sessao() or st.session_state.get("_sessao_dados")
        if not isinstance(sessao, str) or not sessao:
            import uuid

            sessao = uuid.uuid4().hex
            st.session_state["_sessao_dados"] = sessao
        caminho = acesso.decidir_caminho(False, None, DB_PATH, sessao=sessao)
    if caminho is None or (not acesso.arquivo_local_pedido() and caminho == DB_PATH):
        st.session_state.pop("_caminho_db", None)
        return False
    if caminho != DB_PATH:
        acesso.preparar_pasta(caminho.parent)
    st.session_state["_caminho_db"] = str(caminho)
    return True


def _destino_permitido(caminho: Path) -> bool:
    destino = caminho.resolve()
    if acesso.arquivo_local_pedido() and destino == DB_PATH.resolve():
        return True
    try:
        destino.relative_to(acesso.PASTA_CONTAS.resolve())
    except ValueError:
        return False
    return destino != DB_PATH.resolve()


def _conectar():
    import streamlit as st

    bruto = st.session_state.get("_caminho_db")
    if not bruto:
        raise RuntimeError("acesso")
    destino = Path(bruto)
    if not _destino_permitido(destino):
        raise RuntimeError("acesso")
    if destino.parent == acesso.PASTA_CONTAS:
        acesso.preparar_pasta(destino.parent)
    con = sqlite3.connect(destino)
    acesso.proteger_arquivo(destino)
    return con


def inicializar() -> None:
    with _conectar() as con:
        con.executescript(SCHEMA)
        existe = con.execute(
            "SELECT valor FROM parametros WHERE chave = ?",
            ("seed_v1",),
        ).fetchone()
        if existe is None:
            _semear(con)


def _semear(con: sqlite3.Connection) -> None:
    parametros = {
        "dias_mes": "30",
        "comissao_ml": "10.50",
        "comissao_shopee": "14.00",
        "taxa_fixa_shopee": "20.00",
        "faixa_shopee": FAIXA_SHOPEE_PADRAO,
        "producao_dia": "0",
        "margem": "30.00",
        "seed_v1": "1",
    }
    con.executemany(
        "INSERT INTO parametros (chave, valor) VALUES (?, ?)",
        list(parametros.items()),
    )

    custos = [
        "Aluguel",
        "Salários e mão de obra",
        "Energia elétrica",
        "Água",
        "Internet/telefone",
        "Material de limpeza",
        "Manutenção",
        "Marketing/divulgação",
        "Embalagens e insumos fixos",
        "Contador/encargos fixos",
        "Outro 1",
        "Outro 2",
    ]
    con.executemany(
        "INSERT INTO custos_fixos (ordem, descricao, valor) VALUES (?, ?, ?)",
        [(i + 1, nome, None) for i, nome in enumerate(custos)],
    )

    materiais = [
        ("Courvin", "m"),
        ("Espuma D33 (20 mm)", "m"),
        ("EVA 5 mm", "m"),
        ("Tecido acoplado", "m"),
        ("Viés", "m"),
        ("Velcro macho", "m"),
        ("Velcro fêmea", "m"),
        ("Cola de contato", "g"),
    ]
    con.executemany(
        "INSERT INTO materiais_dia (ordem, material, consumo, unidade, custo_unitario) VALUES (?, ?, ?, ?, ?)",
        [(i + 1, nome, None, unidade, None) for i, (nome, unidade) in enumerate(materiais)],
    )

    # Comprimento = consumo linear de referência por perna. Largura fica em branco
    # até informar a largura do rolo (área = largura × comprimento).
    tecidos = [
        ("Courvin", 0.189),
        ("Espuma D33 (20 mm)", 0.132),
        ("EVA 5 mm", 0.183),
        ("Tecido acoplado", 0.189),
    ]
    con.executemany(
        "INSERT INTO estoque_tecidos (ordem, material, largura, comprimento, estoque_m2) VALUES (?, ?, ?, ?, ?)",
        [(i + 1, nome, None, comp, None) for i, (nome, comp) in enumerate(tecidos)],
    )

    outros = [
        ("Viés (m)", 2.052),
        ("Velcro macho (m)", 0.36),
        ("Velcro fêmea (m)", 0.36),
        ("Cola de contato (g)", 112.5),
        ("Linha", None),
        ("Embalagem", None),
    ]
    con.executemany(
        "INSERT INTO estoque_outros (ordem, material, consumo, estoque) VALUES (?, ?, ?, ?)",
        [(i + 1, nome, consumo, None) for i, (nome, consumo) in enumerate(outros)],
    )


def get_param(chave: str, padrao=None):
    with _conectar() as con:
        row = con.execute(
            "SELECT valor FROM parametros WHERE chave = ?",
            (chave,),
        ).fetchone()
    if row is None or row[0] is None or str(row[0]).strip() == "":
        return padrao
    return row[0]


def set_param(chave: str, valor) -> None:
    with _conectar() as con:
        con.execute(
            """
            INSERT INTO parametros (chave, valor) VALUES (?, ?)
            ON CONFLICT(chave) DO UPDATE SET valor = excluded.valor
            """,
            (chave, "" if valor is None else str(valor)),
        )


def get_float(chave: str, padrao: float) -> float:
    bruto = get_param(chave, None)
    if bruto is None:
        return float(padrao)
    try:
        return float(bruto)
    except (TypeError, ValueError):
        return float(padrao)


def get_int(chave: str, padrao: int) -> int:
    return int(round(get_float(chave, padrao)))


def _ler(sql: str) -> pd.DataFrame:
    with _conectar() as con:
        return pd.read_sql_query(sql, con)


def _gravar(tabela: str, colunas_db: list[str], linhas: list[tuple]) -> None:
    placeholders = ", ".join(["?"] * len(colunas_db))
    nomes = ", ".join(colunas_db)
    with _conectar() as con:
        con.execute(f"DELETE FROM {tabela}")
        if linhas:
            con.executemany(
                f"INSERT INTO {tabela} ({nomes}) VALUES ({placeholders})",
                linhas,
            )


def _numero_banco(valor):
    numero, _ = para_nao_negativo(valor)
    return numero


def carregar_custos_fixos() -> pd.DataFrame:
    df = _ler("SELECT descricao, valor FROM custos_fixos ORDER BY ordem, id")
    if df.empty:
        return pd.DataFrame({"Descrição": [], "Valor mensal (R$)": []})
    return pd.DataFrame(
        {
            "Descrição": df["descricao"].fillna(""),
            "Valor mensal (R$)": df["valor"],
        }
    )


def salvar_custos_fixos(df: pd.DataFrame) -> None:
    linhas = []
    for i, row in df.reset_index(drop=True).iterrows():
        linhas.append((i + 1, para_texto(row["Descrição"]), _numero_banco(row["Valor mensal (R$)"])))
    _gravar("custos_fixos", ["ordem", "descricao", "valor"], linhas)


def _carregar_produtos(tabela: str) -> pd.DataFrame:
    df = _ler(f"SELECT nome, quantidade, preco FROM {tabela} ORDER BY ordem, id")
    if df.empty:
        return pd.DataFrame(
            {"Nome do produto": [], "Quantidade vendida": [], "Preço de venda (R$)": []}
        )
    return pd.DataFrame(
        {
            "Nome do produto": df["nome"].fillna(""),
            "Quantidade vendida": df["quantidade"],
            "Preço de venda (R$)": df["preco"],
        }
    )


def _salvar_produtos(tabela: str, df: pd.DataFrame) -> None:
    linhas = []
    for i, row in df.reset_index(drop=True).iterrows():
        linhas.append(
            (
                i + 1,
                para_texto(row["Nome do produto"]),
                _numero_banco(row["Quantidade vendida"]),
                _numero_banco(row["Preço de venda (R$)"]),
            )
        )
    _gravar(tabela, ["ordem", "nome", "quantidade", "preco"], linhas)


def carregar_produtos_ml() -> pd.DataFrame:
    return _carregar_produtos("produtos_ml")


def salvar_produtos_ml(df: pd.DataFrame) -> None:
    _salvar_produtos("produtos_ml", df)


def carregar_produtos_shopee() -> pd.DataFrame:
    return _carregar_produtos("produtos_shopee")


def salvar_produtos_shopee(df: pd.DataFrame) -> None:
    _salvar_produtos("produtos_shopee", df)


def carregar_materiais_dia() -> pd.DataFrame:
    df = _ler(
        "SELECT material, consumo, unidade, custo_unitario FROM materiais_dia ORDER BY ordem, id"
    )
    colunas = ["Material", "Consumo no dia", "Unidade", "Custo unitário (R$)"]
    if df.empty:
        return pd.DataFrame({c: [] for c in colunas})
    return pd.DataFrame(
        {
            "Material": df["material"].fillna(""),
            "Consumo no dia": df["consumo"],
            "Unidade": df["unidade"].fillna(""),
            "Custo unitário (R$)": df["custo_unitario"],
        }
    )


def salvar_materiais_dia(df: pd.DataFrame) -> None:
    linhas = []
    for i, row in df.reset_index(drop=True).iterrows():
        linhas.append(
            (
                i + 1,
                para_texto(row["Material"]),
                _numero_banco(row["Consumo no dia"]),
                para_texto(row["Unidade"]),
                _numero_banco(row["Custo unitário (R$)"]),
            )
        )
    _gravar(
        "materiais_dia",
        ["ordem", "material", "consumo", "unidade", "custo_unitario"],
        linhas,
    )


def carregar_tecidos() -> pd.DataFrame:
    df = _ler(
        "SELECT material, largura, comprimento, estoque_m2 FROM estoque_tecidos ORDER BY ordem, id"
    )
    colunas = [
        "Material",
        "Largura por peça (m)",
        "Comprimento por peça (m)",
        "Estoque disponível (m²)",
    ]
    if df.empty:
        return pd.DataFrame({c: [] for c in colunas})
    return pd.DataFrame(
        {
            "Material": df["material"].fillna(""),
            "Largura por peça (m)": df["largura"],
            "Comprimento por peça (m)": df["comprimento"],
            "Estoque disponível (m²)": df["estoque_m2"],
        }
    )


def salvar_tecidos(df: pd.DataFrame) -> None:
    linhas = []
    for i, row in df.reset_index(drop=True).iterrows():
        linhas.append(
            (
                i + 1,
                para_texto(row["Material"]),
                _numero_banco(row["Largura por peça (m)"]),
                _numero_banco(row["Comprimento por peça (m)"]),
                _numero_banco(row["Estoque disponível (m²)"]),
            )
        )
    _gravar(
        "estoque_tecidos",
        ["ordem", "material", "largura", "comprimento", "estoque_m2"],
        linhas,
    )


def carregar_outros() -> pd.DataFrame:
    df = _ler("SELECT material, consumo, estoque FROM estoque_outros ORDER BY ordem, id")
    colunas = ["Material", "Consumo por peça", "Estoque disponível"]
    if df.empty:
        return pd.DataFrame({c: [] for c in colunas})
    return pd.DataFrame(
        {
            "Material": df["material"].fillna(""),
            "Consumo por peça": df["consumo"],
            "Estoque disponível": df["estoque"],
        }
    )


def salvar_outros(df: pd.DataFrame) -> None:
    linhas = []
    for i, row in df.reset_index(drop=True).iterrows():
        linhas.append(
            (
                i + 1,
                para_texto(row["Material"]),
                _numero_banco(row["Consumo por peça"]),
                _numero_banco(row["Estoque disponível"]),
            )
        )
    _gravar("estoque_outros", ["ordem", "material", "consumo", "estoque"], linhas)


def celula_vazia(valor) -> bool:
    return vazio(valor)
