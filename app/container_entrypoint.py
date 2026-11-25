"""Compõe a conexão sem concatenar senhas em uma URL e executa o comando."""

import os
import sys

from sqlalchemy import URL


def main():
    if "DATABASE_URL" not in os.environ:
        url = URL.create(
            "postgresql+psycopg",
            username=os.environ["POSTGRES_USER"],
            password=os.environ["POSTGRES_PASSWORD"],
            host="db",
            port=5432,
            database=os.environ["POSTGRES_DB"],
        )
        os.environ["DATABASE_URL"] = url.render_as_string(hide_password=False)
    command = sys.argv[1:] or [
        "uvicorn",
        "app.main:create_app",
        "--factory",
        "--host",
        "0.0.0.0",
        "--port",
        "8000",
        "--no-access-log",
    ]
    os.execvp(command[0], command)


if __name__ == "__main__":
    main()
