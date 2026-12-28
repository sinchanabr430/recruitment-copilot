"""Create (or reset) an administrator account.

    python scripts/create_admin.py                       # asks for name, email and password
    python scripts/create_admin.py --name "Jane Doe" --email jane@company.com --password "S3cure!pass"

Administrators cannot sign up from the public page; this script is the only way to create one.
"""
import argparse
import getpass
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.auth.service import AuthError, create_admin_user  # noqa: E402
from src.storage import db  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description="Create an administrator account")
    ap.add_argument("--name")
    ap.add_argument("--email")
    ap.add_argument("--password")
    args = ap.parse_args()

    name = args.name or input("Admin name: ").strip()
    email = args.email or input("Admin email: ").strip()
    password = args.password or getpass.getpass("Password (min 8 characters): ")
    db.init_db()
    try:
        user = create_admin_user(name, email, password)
    except AuthError as exc:
        print(f"[FAIL] {exc}")
        return 1
    print(f"[ OK ] Administrator created: {user.name} <{user.email}>")
    return 0


if __name__ == "__main__":
    sys.exit(main())
