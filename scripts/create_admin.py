"""CLI helper to create an HR Admin account."""

import argparse
import getpass
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.database.connection import SessionLocal, init_db
from backend.database.models import User, UserRole
from backend.services.auth_service import hash_password


def main() -> None:
    parser = argparse.ArgumentParser(description="Create an HR Nexus AI admin user.")
    parser.add_argument("--username", required=True, help="Admin username")
    args = parser.parse_args()

    password = getpass.getpass("Enter admin password (min 8 chars): ")
    if len(password) < 8:
        print("Error: password must be at least 8 characters.", file=sys.stderr)
        sys.exit(1)

    init_db()
    db = SessionLocal()
    try:
        if db.query(User).filter(User.username == args.username).first():
            print(f"Error: user '{args.username}' already exists.", file=sys.stderr)
            sys.exit(1)

        admin = User(
            username=args.username,
            password_hash=hash_password(password),
            role=UserRole.HR_ADMIN.value,
            is_active=True,
        )
        db.add(admin)
        db.commit()
        print(f"Created HR Admin user '{args.username}'.")
    finally:
        db.close()


if __name__ == "__main__":
    main()
