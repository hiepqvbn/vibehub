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
from app.services.accounts import check_new_password, reset_password, stage_account


def read_password(minimum_length: int) -> str:
    with warnings.catch_warnings():
        warnings.simplefilter("error", getpass.GetPassWarning)
        password = getpass.getpass(f"Password ({minimum_length}–128 characters): ")
        check_new_password(password, minimum_length)
        if password != getpass.getpass("Repeat password: "):
            raise Problem(422, "Passwords must match.")
    return password


def read_account(args, minimum_length: int) -> AccountInput:
    username = args.username or input("Username: ")
    name = args.display_name or input("Display name: ")
    password = read_password(minimum_length)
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
    for command in ("create-admin", "create-user"):
        create = commands.add_parser(command)
        create.add_argument("--username")
        create.add_argument("--display-name")
    commands.add_parser("reset-password").add_argument("--username")
    args = parser.parse_args()

    try:
        settings = Settings()
        if args.command == "seed-demo" and settings.profile != "demo":
            raise Problem(400, "Run make seed-demo to select the isolated demo database.")
        if args.command in {"create-admin", "create-user"}:
            account = read_account(args, settings.password_min_length)
        if args.command == "reset-password":
            username = (args.username or input("Username: ")).strip().lower()
            password = read_password(settings.password_min_length)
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
                if args.command == "reset-password":
                    reset_password(db, username, password, settings.password_min_length)
                    print(f"Password reset for '{username}' in the {settings.profile} catalog.")
                    return
                role = "admin" if args.command == "create-admin" else "user"
                first_admin = role == "admin" and db.scalar(
                    select(User.id).where(User.role == "admin").limit(1),
                ) is None
                owner = stage_account(db, account, role, settings.password_min_length)
                if first_admin and settings.profile == "local":
                    seed_drafts(db, owner)
                repo.commit(db)
                print(f"Created {role} '{owner.username}' in the {settings.profile} catalog.")
        finally:
            engine.dispose()
    except (Problem, getpass.GetPassWarning, EOFError) as error:
        message = error.detail if isinstance(error, Problem) else "Run this command in an interactive terminal."
        parser.exit(1, f"{message}\n")


if __name__ == "__main__":
    main()
