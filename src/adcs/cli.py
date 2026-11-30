"""
ADCS Admin Bootstrap CLI
=========================
Usage:
    python -m adcs.cli create-admin

Interactive only. Never accepts passwords as CLI arguments.
Never logs credentials.
"""

import sys
import os
import getpass
import argparse
import json
import sqlite3
import subprocess
import stat
from pathlib import Path
from urllib.parse import quote
import pyotp
try:
    import qrcode
except ImportError:
    qrcode = None


def _load_env():
    """Load .env file from project root if present."""
    env_path = os.path.join(os.path.dirname(__file__), "..", "..", "..", ".env")
    env_path = os.path.abspath(env_path)
    if os.path.exists(env_path):
        with open(env_path) as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    key, _, val = line.partition("=")
                    os.environ.setdefault(key.strip(), val.strip())


def _require_secret_key():
    key = os.environ.get("ADCS_SECRET_KEY", "")
    if not key:
        print("[ERROR] ADCS_SECRET_KEY environment variable is not set.")
        print("  Set it in your .env file or export it before running this command.")
        sys.exit(1)
    return key


def _require_explicit_database_path() -> Path:
    configured_path = os.environ.get("ADCS_DB_PATH", "").strip()
    if not configured_path:
        print("[ERROR] ADCS_DB_PATH must be set explicitly before creating an administrator.")
        print("  The CLI refuses the default data/adcs.db path to prevent accidental project-database changes.")
        sys.exit(2)

    database_path = Path(configured_path).expanduser().resolve()
    if database_path.name.casefold() == "adcs_backup.db":
        print("[ERROR] Refusing to modify the preserved adcs_backup.db database.")
        sys.exit(2)
    return database_path


def cmd_create_admin():
    _load_env()
    _require_explicit_database_path()
    _require_secret_key()

    from adcs.api.auth import (
        get_user_by_username,
        create_user_with_credentials,
        provision_credentials,
        encrypt_totp_secret,
        audit,
    )
    import sqlite3
    from pathlib import Path

    print()
    print("===========================================")
    print("   ADCS — Admin Account Bootstrap")
    print("===========================================")
    print("This creates or provisions an ADMIN account.")
    print("Password is NEVER logged or stored in plaintext.")
    print()

    username = input("Admin username: ").strip()
    if not username:
        print("[ERROR] Username cannot be empty.")
        sys.exit(1)

    existing = get_user_by_username(username)

    if existing and existing.get("account_status") == "ACTIVE":
        print(f"[WARN] User '{username}' already exists and is ACTIVE.")
        confirm = input("Re-provision credentials? (yes/no): ").strip().lower()
        if confirm != "yes":
            print("Aborted.")
            sys.exit(0)
    elif not existing:
        # Create new user row
        department = input("Department [Security]: ").strip() or "Security"
        device = input("Device [admin-console]: ").strip() or "admin-console"
        location = input("Location [HQ]: ").strip() or "HQ"

    password = getpass.getpass("Set password: ")
    password2 = getpass.getpass("Confirm password: ")
    if password != password2:
        print("[ERROR] Passwords do not match.")
        sys.exit(1)
    if len(password) < 12 or not any(c.islower() for c in password) or not any(c.isupper() for c in password) or not any(c.isdigit() for c in password):
        print("[ERROR] Password must be at least 12 characters and include upper-case, lower-case, and numeric characters.")
        sys.exit(1)

    enable_mfa = input("Enable TOTP MFA? (yes/no) [yes]: ").strip().lower()
    enable_mfa = enable_mfa != "no"
    if not enable_mfa:
        print("[ERROR] Administrator accounts must enroll TOTP MFA.")
        sys.exit(1)

    totp_secret = None
    if enable_mfa:
        totp_secret = pyotp.random_base32()
        totp = pyotp.TOTP(totp_secret)
        uri = totp.provisioning_uri(name=username, issuer_name="ADCS")
        print()
        print("===========================================")
        print("   TOTP Enrollment")
        print("===========================================")
        print(f"  Secret (save this securely): {totp_secret}")
        print(f"  OTP URI: {uri}")
        print()
        print("  Scan the QR code with your authenticator app,")
        print("  OR manually enter the secret above.")
        # Try to display QR in terminal
        try:
            if qrcode is None:
                raise ImportError("qrcode is not installed")
            qr = qrcode.QRCode()
            qr.add_data(uri)
            qr.make()
            qr.print_ascii(invert=True)
        except Exception:
            print("  (Install qrcode package to display QR code in terminal)")
        print()
        verification = input("Enter a TOTP code from your app to verify enrollment: ").strip()
        totp_check = pyotp.TOTP(totp_secret)
        if not totp_check.verify(verification, valid_window=1):
            print("[ERROR] TOTP verification failed. Enrollment aborted.")
            sys.exit(1)
        print("[OK] TOTP verified.")

    # Persist
    if existing:
        provision_credentials(username, password, totp_secret)
        # Ensure role is ADMIN
        from adcs.api.auth import _get_conn
        conn = _get_conn()
        conn.execute("UPDATE users SET role = 'ADMIN' WHERE username = ?", (username,))
        conn.commit()
        conn.close()
    else:
        create_user_with_credentials(
            username=username,
            role="ADMIN",
            department=department,
            device=device,
            location=location,
            password_plain=password,
        )
        if totp_secret:
            provision_credentials(username, password, totp_secret)
        # Ensure ADMIN role
        from adcs.api.auth import _get_conn
        conn = _get_conn()
        conn.execute("UPDATE users SET role = 'ADMIN' WHERE username = ?", (username,))
        conn.commit()
        conn.close()

    audit("CLI", "ADMIN_BOOTSTRAP", username, "Admin account created/provisioned", "OK")
    print()
    print(f"[SUCCESS] Admin account '{username}' provisioned.")
    print("  MFA enabled:", "YES" if totp_secret else "NO")
    print("  You can now log in at the ADCS frontend.")
    print()


def cmd_adopt_audit_chain_copy(arguments=None):
    """Copy a SQLite DB and adopt its legacy audit log in the copy only."""
    _load_env()
    secret = _require_secret_key()
    parser = argparse.ArgumentParser(
        prog="python -m adcs.cli adopt-audit-chain-copy",
        description="Create a separate database copy and explicitly adopt its legacy audit chain.",
    )
    parser.add_argument("--source", required=True, type=Path, help="Existing SQLite source; never modified.")
    parser.add_argument("--output", required=True, type=Path, help="New destination path; must not already exist.")
    args = parser.parse_args(arguments)
    source = args.source.expanduser().resolve()
    output = args.output.expanduser().resolve()
    if source == output:
        parser.error("--output must be a different path; the source is never modified.")
    if not source.is_file():
        parser.error("--source must name an existing SQLite file.")
    if output.exists() or output.is_symlink():
        parser.error("--output already exists; choose a new path so no database is overwritten.")
    if output.name.casefold() == "adcs_backup.db":
        parser.error("Refusing to create or overwrite the preserved adcs_backup.db path.")
    output.parent.mkdir(parents=True, exist_ok=True)

    source_uri = f"file:{quote(source.as_posix(), safe='/:')}?mode=ro"
    with sqlite3.connect(source_uri, uri=True) as source_connection:
        with sqlite3.connect(str(output)) as output_connection:
            source_connection.backup(output_connection)

    child_env = os.environ.copy()
    child_env.update({
        "ADCS_DB_PATH": str(output),
        "ADCS_AUDIT_ALLOW_UNANCHORED_MIGRATION": "true",
    })
    source_root = Path(__file__).resolve().parents[2]
    configured_pythonpath = child_env.get("PYTHONPATH", "")
    child_env["PYTHONPATH"] = os.pathsep.join(
        part for part in (str(source_root), configured_pythonpath) if part
    )
    verification = subprocess.run(
        [
            sys.executable,
            "-c",
            "import json; from adcs.api.auth import verify_audit_chain; print(json.dumps(verify_audit_chain()))",
        ],
        cwd=source_root,
        env=child_env,
        capture_output=True,
        text=True,
        check=False,
    )
    if verification.returncode != 0:
        print("[ERROR] Audit-chain adoption failed in the new copy; the source was not modified.")
        print(f"[ERROR] The copy was retained for inspection: {output}")
        if verification.stderr:
            print(verification.stderr.rstrip())
        sys.exit(1)
    try:
        result = json.loads(verification.stdout.strip().splitlines()[-1])
    except (IndexError, json.JSONDecodeError):
        print("[ERROR] The copied database was created, but verification returned no valid result.")
        print(f"[ERROR] The source remains unchanged; inspect the copy: {output}")
        sys.exit(1)
    if not result.get("valid"):
        print("[ERROR] The copied database failed audit verification; the source was not modified.")
        print(f"[ERROR] The copy was retained for inspection: {output}")
        print(json.dumps(result))
        sys.exit(1)

    print(json.dumps({
        "source": str(source),
        "adopted_copy": str(output),
        "audit_integrity": result,
        "next_step": "Review the copy, then set ADCS_DB_PATH to this output; do not leave the one-time migration flag enabled.",
    }, indent=2))


def _copy_database_to_new_path(source_path: str | Path, output_path: str | Path) -> Path:
    """Create and integrity-check a new SQLite copy without modifying its source."""
    source = Path(source_path).expanduser().resolve()
    output_candidate = Path(output_path).expanduser()
    if output_candidate.is_symlink():
        raise ValueError("Destination must not be a symbolic link.")
    if not source.is_file():
        raise FileNotFoundError(f"Source database does not exist: {source}")
    if output_candidate.name.casefold() == "adcs_backup.db":
        raise ValueError("Refusing to create or overwrite the preserved adcs_backup.db path.")

    output_candidate.parent.mkdir(parents=True, exist_ok=True)
    output = output_candidate.parent.resolve() / output_candidate.name
    if source == output:
        raise ValueError("Destination must differ from the source database.")
    if output.exists() or output.is_symlink():
        raise FileExistsError(f"Destination already exists; refusing to overwrite it: {output}")

    # Reserve the destination exclusively before SQLite opens it, preventing
    # accidental overwrite if another process creates the path concurrently.
    descriptor = os.open(output, os.O_CREAT | os.O_EXCL | os.O_WRONLY, stat.S_IRUSR | stat.S_IWUSR)
    os.close(descriptor)
    source_uri = f"file:{quote(source.as_posix(), safe='/:')}?mode=ro"
    try:
        with sqlite3.connect(source_uri, uri=True) as source_connection:
            source_integrity = source_connection.execute("PRAGMA integrity_check").fetchone()
            if not source_integrity or source_integrity[0] != "ok":
                raise sqlite3.DatabaseError("Source database failed SQLite integrity_check.")
            with sqlite3.connect(str(output)) as destination_connection:
                source_connection.backup(destination_connection)
                destination_integrity = destination_connection.execute("PRAGMA integrity_check").fetchone()
                if not destination_integrity or destination_integrity[0] != "ok":
                    raise sqlite3.DatabaseError("Copied database failed SQLite integrity_check.")
        return output
    except Exception:
        output.unlink(missing_ok=True)
        raise


def _cmd_database_copy(arguments, *, operation: str):
    parser = argparse.ArgumentParser(
        prog=f"python -m adcs.cli {operation}",
        description="Create a verified SQLite copy at a new path; the source is never modified.",
    )
    parser.add_argument("--source", required=True, type=Path, help="Existing SQLite database; opened read-only.")
    parser.add_argument("--output", required=True, type=Path, help="New destination path; must not exist.")
    args = parser.parse_args(arguments)
    try:
        output = _copy_database_to_new_path(args.source, args.output)
    except (FileNotFoundError, FileExistsError, ValueError, sqlite3.Error, OSError) as error:
        parser.error(str(error))
    print(json.dumps({
        "operation": operation,
        "source_read_only": str(Path(args.source).expanduser().resolve()),
        "verified_copy": str(output),
        "integrity_check": "ok",
        "next_step": "Keep the source and key preserved; review the copy before setting ADCS_DB_PATH to it.",
    }, indent=2))


def main():
    if len(sys.argv) < 2:
        print("Usage: python -m adcs.cli <command>")
        print("Commands:")
        print("  create-admin   Provision an ADMIN account interactively")
        print("  backup-database --source DB --output NEW_DB   Create a verified copy without modifying the source")
        print("  restore-database --source BACKUP --output NEW_DB   Restore by creating a new verified copy")
        print("  adopt-audit-chain-copy --source DB --output NEW_DB   Copy then explicitly adopt legacy audit history")
        sys.exit(1)

    command = sys.argv[1]
    if command == "create-admin":
        cmd_create_admin()
    elif command == "adopt-audit-chain-copy":
        cmd_adopt_audit_chain_copy(sys.argv[2:])
    elif command in {"backup-database", "restore-database"}:
        _cmd_database_copy(sys.argv[2:], operation=command)
    else:
        print(f"Unknown command: {command}")
        sys.exit(1)


if __name__ == "__main__":
    main()
