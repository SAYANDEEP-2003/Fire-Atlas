"""Commands for the terminal. Run ``python -m fireatlas.cli --help`` in the backend folder."""
from __future__ import annotations

import argparse
import json
import logging
import os
import secrets
import socket
import sys
import threading
import webbrowser
from datetime import date
from getpass import getpass
from pathlib import Path

import psycopg
from psycopg.conninfo import conninfo_to_dict
from psycopg.sql import SQL, Identifier, Literal

from fireatlas import accuracy, demo, roles
from fireatlas.areas import AreaError
from fireatlas.config import add_to_env_file, get_settings
from fireatlas.database import StoreMissing, prepare, session
from fireatlas.harmonization.model import read_model
from fireatlas.ingest import importer, world
from fireatlas.ingest.firms import FirmsError
from fireatlas.key import check_key
from fireatlas.security import hide_secrets_in_logs


def say(message: str, _progress: float = 0) -> None:
    print(message, flush=True)


def serve(args) -> None:
    import uvicorn
    if args.set_up:
        set_up(quiet=True)
    address = f"http://localhost:{args.port}"
    print(f"\n  Fire Atlas is at {address}\n  Close this window, or press Ctrl+C, to stop it.\n", flush=True)
    if not args.no_browser:
        threading.Timer(1.5, webbrowser.open, (address,)).start()
    uvicorn.run("fireatlas.main:app", host="127.0.0.1", port=args.port, log_level="warning")


def set_up(quiet: bool = False) -> None:
    """Make the database and its user on this computer. Asks for the password of PostgreSQL's own user, which is not kept."""
    settings = get_settings()
    try:
        with session() as db:
            prepare(db)
        return None if quiet else print("The database is ready.")
    except StoreMissing:
        target = conninfo_to_dict(settings.database_url)
        place = target.get("host", "localhost"), int(target.get("port", 5432))
        try:
            socket.create_connection(place, 5).close()
        except OSError:
            sys.exit("Fire Atlas keeps its data in PostgreSQL, and that is not running on this computer. Install it from "
                     "https://www.postgresql.org/download/ or start it, and then start Fire Atlas again.")
        if not settings.database_password:
            add_to_env_file("DATABASE_PASSWORD", secrets.token_urlsafe(24))
            settings = get_settings()
            print("Fire Atlas made up a password for its own database and wrote it in the .env file, which Git ignores.")
    print("PostgreSQL asks who may make a new database. Type the password that you chose when you installed PostgreSQL.")
    try:
        admin = psycopg.connect(host=place[0], port=place[1], user="postgres", dbname="postgres",
                                password=getpass("Password of the user postgres (it stays invisible): "), autocommit=True, connect_timeout=10)
    except psycopg.OperationalError:
        sys.exit("PostgreSQL did not accept that. Check that it is running and that the password is right, and try again.")
    user, name, word = Identifier(target.get("user", "fireatlas")), target.get("dbname", "fireatlas"), Literal(settings.database_password)
    with admin:
        known = admin.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (target.get("user", "fireatlas"),)).fetchone()
        admin.execute(SQL("ALTER ROLE {} LOGIN PASSWORD {}" if known else "CREATE ROLE {} LOGIN PASSWORD {}").format(user, word))
        if not admin.execute("SELECT 1 FROM pg_database WHERE datname = %s", (name,)).fetchone():
            admin.execute(SQL("CREATE DATABASE {} OWNER {} ENCODING 'UTF8' TEMPLATE template0").format(Identifier(name), user))
    with session() as db:
        prepare(db)
    print("The database is ready.")


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    hide_secrets_in_logs()
    parser = argparse.ArgumentParser(prog="fire-atlas", description="Fire Atlas")
    commands = parser.add_subparsers(dest="command", required=True)
    command = commands.add_parser("serve", help="start the web app")
    command.add_argument("--port", type=int, default=8000)
    command.add_argument("--no-browser", action="store_true")
    command.add_argument("--set-up", action="store_true", help="first make the database if there is none yet")
    commands.add_parser("setup", help="make the database in PostgreSQL, once")
    command = commands.add_parser("server-setup", help="for the public website: make the database with a user that writes and one that only reads")
    command.add_argument("part", choices=["users", "tables"])
    command = commands.add_parser("keep-up", help="import the whole world, newest first, and then keep it up to date (needs FIRMS_API_KEY)")
    command.add_argument("--hours", type=float, default=3, help="how often to look for new data")
    command.add_argument("--once", action="store_true", help="stop after one round")
    command = commands.add_parser("import", help="download a country's history from NASA (no key needed)")
    command.add_argument("country")
    command.add_argument("--from", dest="first", type=int, default=2000)
    command.add_argument("--to", dest="last", type=int, default=date.today().year - 1)
    command.add_argument("--recent", action="store_true", help="also the latest months (needs FIRMS_API_KEY)")
    command.add_argument("--suomi", action="store_true", help="also VIIRS on Suomi NPP from 2012 (needs FIRMS_API_KEY)")
    command = commands.add_parser("import-file", help="import a FIRMS CSV that you downloaded")
    command.add_argument("file", type=Path)
    command.add_argument("country")
    command.add_argument("source", choices=["MODIS", "SNPP", "NOAA20"])
    command.add_argument("first", type=date.fromisoformat, help="first day the file covers")
    command.add_argument("last", type=date.fromisoformat, help="last day the file covers")
    command.add_argument("--near-real-time", action="store_true")
    commands.add_parser("demo", help="fill an empty store with made-up data")
    commands.add_parser("key", help="check whether NASA accepts your map key, without showing it")
    command = commands.add_parser("accuracy", help="measure how accurate the common scale is, on NASA's own data")
    command.add_argument("country", nargs="?", help="import this country's 2018 to 2022 first, if they are not stored (no key needed)")
    command.add_argument("--write", type=Path, metavar="FILE", help="also save the result, for example to ../docs/accuracy.md")
    commands.add_parser("check", help="show how accurate the harmonisation is")
    args = parser.parse_args()
    if args.command == "serve":
        return serve(args)
    if args.command == "setup":
        return set_up()
    if args.command == "key":
        return print(check_key()["message"])
    if args.command == "server-setup":
        if args.part == "users":
            roles.make_users(os.environ["ADMIN_DATABASE_URL"], os.environ.get("IMPORT_PASSWORD"), os.environ.get("WEB_PASSWORD"))
        else:
            roles.make_tables(os.environ["IMPORT_DATABASE_URL"])
        return print(f"Ready: {args.part}")
    try:
        with session() as db:
            prepare(db)
            if args.command == "import":
                importer.import_history(db, args.country, args.first, args.last, say)
                if args.recent or args.suomi:
                    importer.import_with_key(db, args.country, say, args.recent, args.suomi)
                importer.rebuild(db, say)
            elif args.command == "import-file":
                kept = importer.import_file(db, args.file, args.country, args.source, args.first, args.last,
                                            "near-real-time" if args.near_real_time else "standard")
                importer.rebuild(db, say)
                print(f"{kept:,} detections stored.")
            elif args.command == "keep-up":
                print(world.WorldImport(db).run()) if args.once else world.keep_up(db, args.hours)
            elif args.command == "demo":
                demo.fill(db)
                print("Made-up demo data is ready. It is not NASA data.")
            elif args.command == "accuracy":
                if args.country:
                    importer.import_history(db, args.country, accuracy.FIRST_YEAR, accuracy.LAST_YEAR, say)
                    importer.rebuild(db, say)
                print("\n" + accuracy.accuracy_page(db))
                if args.write:
                    accuracy.write_page(db, args.write)
                    print(f"Saved in {args.write}")
            elif args.command == "check":
                model = read_model(db)
                for facts in (model or {}).get("sources", {}).values():
                    (facts["validation"] or {}).pop("months", None)
                    facts.pop("scorecard", None)
                print(json.dumps(model, indent=2) if model else "Nothing is imported yet.")
    except (AreaError, FirmsError, StoreMissing, ValueError, OSError) as error:
        sys.exit(str(error))


if __name__ == "__main__":
    main()
