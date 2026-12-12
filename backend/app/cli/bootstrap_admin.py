import argparse
import os

from app.core.database import SessionLocal
from app.services.auth_service import bootstrap_admin


def main() -> None:
    """Create the initial admin account from CLI args or environment variables."""
    parser = argparse.ArgumentParser(
        description="Controlled bootstrap of an administrative user account."
    )
    parser.add_argument("--name", default=os.getenv("BOOTSTRAP_ADMIN_NAME", "System Admin"))
    parser.add_argument("--email", default=os.getenv("BOOTSTRAP_ADMIN_EMAIL"))
    parser.add_argument("--password", default=os.getenv("BOOTSTRAP_ADMIN_PASSWORD"))
    args = parser.parse_args()

    if not args.email or not args.password:
        raise SystemExit(
            "Both --email (or BOOTSTRAP_ADMIN_EMAIL) and --password "
            "(or BOOTSTRAP_ADMIN_PASSWORD) are required."
        )

    with SessionLocal() as db:
        admin = bootstrap_admin(
            db=db,
            name=args.name,
            email=args.email,
            password=args.password,
        )
        print(f"Admin account ready: {admin.email} (id={admin.id})")


if __name__ == "__main__":
    main()
