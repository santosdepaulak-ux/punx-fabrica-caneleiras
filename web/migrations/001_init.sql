-- Schema inicial do painel PUNX FIGHT (Postgres no host publicado).
CREATE TABLE IF NOT EXISTS usuarios (
    login TEXT PRIMARY KEY,
    nome TEXT NOT NULL,
    senha_hash TEXT NOT NULL,
    salt TEXT NOT NULL,
    perfil TEXT NOT NULL CHECK (perfil IN ('admin', 'operador')),
    ativo INTEGER NOT NULL DEFAULT 1,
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
