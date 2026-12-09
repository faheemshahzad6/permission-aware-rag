"""Schema, roles and row-level security. The owner loads data; the application role only reads through the policy."""

from __future__ import annotations

import psycopg
from pgvector.psycopg import register_vector
from psycopg import sql

from permission_aware_rag import config

SCHEMA = """
CREATE EXTENSION IF NOT EXISTS vector;
CREATE TABLE documents (
    doc_id text PRIMARY KEY,
    title text NOT NULL,
    folder text NOT NULL
);
CREATE TABLE passages (
    id integer PRIMARY KEY,
    doc_id text NOT NULL REFERENCES documents(doc_id),
    body text NOT NULL,
    acl text[] NOT NULL,
    embedding vector({dim}) NOT NULL,
    tsv tsvector GENERATED ALWAYS AS (to_tsvector('english', body)) STORED
);
CREATE INDEX passages_tsv ON passages USING gin (tsv);
CREATE INDEX passages_acl ON passages USING gin (acl);
CREATE INDEX passages_doc ON passages (doc_id);

-- Visible only when the session's principals (user id and groups) share an entry with the passage's access list.
-- With no principals set, the array is empty and nothing is visible.
ALTER TABLE passages ENABLE ROW LEVEL SECURITY;
ALTER TABLE passages FORCE ROW LEVEL SECURITY;
CREATE POLICY read_allowed ON passages FOR SELECT
    USING (acl && coalesce(string_to_array(nullif(current_setting('app.principals', true), ''), ','), '{{}}'::text[]));
"""


def admin_conn(dbname: str = "postgres") -> psycopg.Connection:
    return psycopg.connect(config.dsn(dbname), autocommit=True)


def recreate(dim: int) -> None:
    with admin_conn() as conn:
        conn.execute(sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(sql.Identifier(config.DB_NAME)))
        conn.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(config.DB_NAME)))
        for role, bypass in ((config.APP_ROLE, False), (config.AUDIT_ROLE, True)):
            exists = conn.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (role,)).fetchone()
            verb = "ALTER" if exists else "CREATE"
            conn.execute(
                sql.SQL(verb + " ROLE {} LOGIN PASSWORD {} NOSUPERUSER " + ("BYPASSRLS" if bypass else "NOBYPASSRLS"))
                .format(sql.Identifier(role), sql.Literal(config.ROLE_PASSWORD))
            )
    with admin_conn(config.DB_NAME) as conn:
        conn.execute(SCHEMA.format(dim=dim))
        for role in (config.APP_ROLE, config.AUDIT_ROLE):
            conn.execute(sql.SQL("GRANT CONNECT ON DATABASE {} TO {}").format(
                sql.Identifier(config.DB_NAME), sql.Identifier(role)))
            conn.execute(sql.SQL("GRANT SELECT ON passages TO {}").format(sql.Identifier(role)))


def connect(role: str) -> psycopg.Connection:
    conn = psycopg.connect(config.dsn(config.DB_NAME, role))
    register_vector(conn)
    return conn


def admin() -> psycopg.Connection:
    conn = psycopg.connect(config.dsn(config.DB_NAME), autocommit=True)
    register_vector(conn)
    return conn
