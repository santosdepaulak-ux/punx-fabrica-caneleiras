-- Schema inicial do painel PUNX FIGHT (Postgres no host publicado).
CREATE TABLE IF NOT EXISTS usuarios (
    login TEXT PRIMARY KEY,
    nome TEXT NOT NULL,
    senha_hash TEXT NOT NULL,
    salt TEXT NOT NULL,
    perfil TEXT NOT NULL,
    ativo INTEGER NOT NULL DEFAULT 1,
    email TEXT NOT NULL DEFAULT '',
    telefone TEXT NOT NULL DEFAULT '',
    criado_em DOUBLE PRECISION NOT NULL
);

CREATE TABLE IF NOT EXISTS sessoes (
    token TEXT PRIMARY KEY,
    login TEXT NOT NULL REFERENCES usuarios(login),
    expira DOUBLE PRECISION NOT NULL
);

CREATE TABLE IF NOT EXISTS painel (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    estado_json TEXT NOT NULL,
    atualizado_em DOUBLE PRECISION NOT NULL
);

CREATE TABLE IF NOT EXISTS producao_diaria (
    dia TEXT PRIMARY KEY,
    quantidade INTEGER NOT NULL,
    observacao TEXT NOT NULL DEFAULT '',
    login TEXT NOT NULL,
    atualizado_em DOUBLE PRECISION NOT NULL
);

CREATE TABLE IF NOT EXISTS preferencias (
    login TEXT PRIMARY KEY,
    sons INTEGER NOT NULL DEFAULT 1,
    onboarding_ok INTEGER NOT NULL DEFAULT 0,
    atualizado_em DOUBLE PRECISION NOT NULL
);

CREATE TABLE IF NOT EXISTS alertas_estoque (
    chave TEXT PRIMARY KEY,
    material TEXT NOT NULL,
    enviado_em DOUBLE PRECISION NOT NULL,
    detalhe TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS reset_senha (
    token TEXT PRIMARY KEY,
    login TEXT NOT NULL,
    expira DOUBLE PRECISION NOT NULL
);

CREATE TABLE IF NOT EXISTS perfil_paginas (
    perfil TEXT NOT NULL,
    pagina TEXT NOT NULL,
    visivel INTEGER NOT NULL DEFAULT 1,
    PRIMARY KEY (perfil, pagina)
);

CREATE TABLE IF NOT EXISTS sistema (
    chave TEXT PRIMARY KEY,
    valor TEXT NOT NULL,
    atualizado_em DOUBLE PRECISION NOT NULL
);
