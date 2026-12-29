"""Make the database of the public website, with a user for each job. Run once by the server's set-up.

``fireatlas_import`` owns the tables and may write. ``fireatlas_web`` may only read,
gives up on a question after 15 seconds, and cannot open many connections. Neither
may make users or databases. An administrator's password is used here and kept nowhere.
"""
from __future__ import annotations

import psycopg
from psycopg.sql import SQL, Identifier, Literal

from fireatlas.database import connect, prepare

IMPORTER, WEBSITE, NAME = "fireatlas_import", "fireatlas_web", "fireatlas"
PLAIN = SQL("LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS CONNECTION LIMIT {} PASSWORD {}")


def _user(admin: psycopg.Connection, name: str, password: str | None, connections: int) -> None:
    known = admin.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (name,)).fetchone()
    if known and not password:
        return
    if known:       # a second run of the set-up brings new passwords
        admin.execute(SQL("ALTER ROLE {} PASSWORD {}").format(Identifier(name), Literal(password)))
        return
    what = PLAIN.format(Literal(connections), Literal(password))
    if not admin.execute("SELECT rolsuper FROM pg_roles WHERE rolname = current_user").fetchone()[0]:
        # Only a superuser may name these, and a user who is not one cannot give them away in any case.
        what = SQL("LOGIN NOCREATEDB NOCREATEROLE CONNECTION LIMIT {} PASSWORD {}").format(Literal(connections), Literal(password))
    admin.execute(SQL("CREATE ROLE {} ").format(Identifier(name)) + what)


def make_users(admin_url: str, import_password: str | None = None, web_password: str | None = None) -> None:
    """``admin_url`` is the administrator's address of the server's own database.

    Without passwords, the users can enter only where the server knows them by the name of the service that asks.
    """
    with psycopg.connect(admin_url, autocommit=True, connect_timeout=20) as admin:
        _user(admin, IMPORTER, import_password, 10)
        _user(admin, WEBSITE, web_password, 12)
        importer, website, name = Identifier(IMPORTER), Identifier(WEBSITE), Identifier(NAME)
        if not admin.execute("SELECT 1 FROM pg_database WHERE datname = %s", (NAME,)).fetchone():
            admin.execute(SQL("GRANT {} TO CURRENT_USER WITH SET TRUE").format(importer))
            admin.execute(SQL("CREATE DATABASE {} OWNER {} ENCODING 'UTF8' TEMPLATE template0").format(name, importer))
        admin.execute(SQL("REVOKE ALL ON DATABASE {} FROM PUBLIC").format(name))
        admin.execute(SQL("GRANT CONNECT ON DATABASE {} TO {}").format(name, website))
        for setting, value in (("default_transaction_read_only", "on"), ("statement_timeout", "15s"), ("idle_in_transaction_session_timeout", "60s")):
            admin.execute(SQL("ALTER ROLE {} SET {} = {}").format(website, Identifier(setting), Literal(value)))


def make_tables(import_url: str) -> None:
    """The tables, as the importer. The website's user may read them and the ones that come later."""
    with connect(import_url) as db:
        prepare(db)
        website = Identifier(WEBSITE)
        db.execute("REVOKE CREATE ON SCHEMA public FROM PUBLIC")
        db.execute(SQL("GRANT USAGE ON SCHEMA public TO {}").format(website))
        db.execute(SQL("GRANT SELECT ON ALL TABLES IN SCHEMA public TO {}").format(website))
        db.execute(SQL("ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT ON TABLES TO {}").format(website))
