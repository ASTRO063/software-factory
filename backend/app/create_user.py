"""Add a teammate or reset their password: uv run python -m app.create_user you@example.com"""

import asyncio
import sys
from getpass import getpass

from app.auth import set_password
from app.db import engine, init_db


async def _save(email: str, password: str) -> bool:
    await init_db()
    try:
        return await set_password(email, password)
    finally:
        await engine.dispose()


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    password = getpass("Password: ")
    if password != getpass("Repeat password: "):
        sys.exit("Passwords do not match")
    try:
        created = asyncio.run(_save(sys.argv[1], password))
    except ValueError as e:
        sys.exit(str(e))
    print("User created" if created else "Password reset; existing sessions were logged out")


if __name__ == "__main__":
    main()
