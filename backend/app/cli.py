import argparse
import getpass
import warnings

from pydantic import ValidationError
from sqlalchemy import select

from app import repositories as repo
from app.core.config import Settings
from app.core.errors import Problem
from app.db.database import engine_for, migrate, session_factory
from app.models import User
from app.schemas import AccountInput
from app.seed import seed_demo, seed_drafts
from app.services.accounts import stage_account


def read_account(args) -> AccountInput:
    username = args.username or input("Admin username: ")
    name = args.display_name or input("Display name: ")
    with warnings.catch_warnings():
        warnings.simplefilter("error", getpass.GetPassWarning)
        password = getpass.getpass("Password (12–128 characters): ")
        if password != getpass.getpass("Repeat password: "):
            raise Problem(422, "Passwords must match.")
    try:
        return AccountInput(username=username, display_name=name, password=password)
    except ValidationError as error:
        message = ", ".join(str(issue["loc"][0]).replace("_", " ") for issue in error.errors())
        raise Problem(422, f"Check the following fields. {message}.") from None


def main() -> None:
    parser = argparse.ArgumentParser(description="Manage the local VibeHub catalog.")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("migrate")
    commands.add_parser("seed-demo")
    create = commands.add_parser("create-admin")
    create.add_argument("--username")
    create.add_argument("--display-name")
    args = parser.parse_args()

    try:
        settings = Settings()
        if args.command == "seed-demo" and settings.profile != "demo":
            raise Problem(400, "Run make seed-demo to select the isolated demo database.")
        if args.command == "create-admin":
            account = read_account(args)
        migrate(settings)
        if args.command == "migrate":
            print(f"Database is up to date ({settings.profile}).")
            return

        engine = engine_for(settings)
        try:
            with session_factory(engine)() as db:
                if args.command == "seed-demo":
                    print(f"Isolated demo catalog ready. Added {seed_demo(db)} fictional listings.")
                    return
                first_admin = db.scalar(select(User.id).where(User.role == "admin").limit(1)) is None
                owner = stage_account(db, account, "admin")
                if first_admin and settings.profile == "local":
                    seed_drafts(db, owner)
                repo.commit(db)
                print(f"Created admin '{owner.username}' in the {settings.profile} catalog.")
        finally:
            engine.dispose()
    except (Problem, getpass.GetPassWarning, EOFError) as error:
        message = error.detail if isinstance(error, Problem) else "Run this command in an interactive terminal."
        parser.exit(1, f"{message}\n")


if __name__ == "__main__":
    main()
