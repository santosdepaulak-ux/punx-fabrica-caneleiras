-- Esquema local da fábrica. Tudo fica em dados.sqlite, na pasta do projeto.
-- Percentuais são gravados como decimal: 10,50% vira 0.105.
-- Valores em reais são REAL. Quantidades de peças são inteiras.

CREATE TABLE IF NOT EXISTS usuarios (
    login TEXT PRIMARY KEY,
    nome TEXT NOT NULL,
    senha_hash TEXT NOT NULL,
    salt TEXT NOT NULL,
    perfil TEXT NOT NULL CHECK (perfil IN ('admin', 'operador')),
    ativo INTEGER NOT NULL DEFAULT 1,
    criado_em TEXT NOT NULL,
    ultimo_login TEXT,
    senha_inicial INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS fixos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ordem INTEGER NOT NULL,
    descricao TEXT,
    valor REAL
);

CREATE TABLE IF NOT EXISTS produtos_ml (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ordem INTEGER NOT NULL,
    nome TEXT,
    quantidade INTEGER,
    preco REAL
);

CREATE TABLE IF NOT EXISTS produtos_shopee (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ordem INTEGER NOT NULL,
    nome TEXT,
    quantidade INTEGER,
    preco REAL
);

CREATE TABLE IF NOT EXISTS producao_diaria (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    data TEXT NOT NULL UNIQUE,
    quantidade INTEGER NOT NULL,
    usuario TEXT,
    criado_em TEXT NOT NULL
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
    estoque_m2 REAL,
    minimo REAL
);

CREATE TABLE IF NOT EXISTS estoque_outros (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ordem INTEGER NOT NULL,
    material TEXT,
    consumo REAL,
    estoque REAL,
    unidade TEXT,
    minimo REAL
);

CREATE TABLE IF NOT EXISTS vendas (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    data TEXT NOT NULL,
    canal TEXT NOT NULL,
    produto TEXT,
    quantidade INTEGER,
    preco REAL,
    comissao REAL,
    lucro REAL,
    usuario TEXT,
    criado_em TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS config (
    chave TEXT PRIMARY KEY,
    valor TEXT
);

CREATE TABLE IF NOT EXISTS alertas_estoque (
    material TEXT PRIMARY KEY,
    tipo TEXT NOT NULL,
    minimo REAL
);
