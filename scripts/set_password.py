"""
Change a staff account.   Usage:  python -m scripts.set_password administration
                                  python -m scripts.set_password reception
Writes the username and the password HASH to .env. Restart the server afterwards.
"""
import getpass
import secrets
import sys

from app.auth import ENV_FILE, PREFIXES, ROLES, hash_password


def main() -> None:
    if len(sys.argv) != 2 or sys.argv[1] not in ROLES:
        sys.exit(f"Usage: python -m scripts.set_password {'|'.join(ROLES)}")
    prefix = PREFIXES[sys.argv[1]]
    username = input("New username: ").strip()
    password = getpass.getpass("New password (10 characters or more, typing is hidden): ")
    if not username or not 10 <= len(password) <= 200:
        sys.exit("Nothing changed: a username and a password of 10 to 200 characters are required.")
    if password != getpass.getpass("Repeat the password: "):
        sys.exit("Nothing changed: the passwords do not match.")
    changes = {f"{prefix}_USERNAME": username, f"{prefix}_PASSWORD_HASH": hash_password(password)}
    lines = ENV_FILE.read_text(encoding="utf-8-sig").splitlines() if ENV_FILE.is_file() else []
    lines = [line for line in lines if line.partition("=")[0].strip() not in changes]
    if not any(line.startswith("CINEBOOK_SESSION_SECRET=") for line in lines):
        lines.append(f"CINEBOOK_SESSION_SECRET={secrets.token_hex(32)}")
    lines += [f"{key}={value}" for key, value in changes.items()]
    ENV_FILE.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("Saved. Restart the server.")


if __name__ == "__main__":
    main()
