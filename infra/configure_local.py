"""Generate ignored local development configuration without printing secrets."""

import argparse
import secrets
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sqlite", action="store_true", help="Use the limited no-Docker fallback")
    args = parser.parse_args()
    target = ROOT / ".env"
    content = (ROOT / ".env.example").read_text(encoding="utf-8")
    content = content.replace(
        "\nDEV_ADMIN_TOKEN=\n", f"\nDEV_ADMIN_TOKEN={secrets.token_urlsafe(32)}\n"
    ).replace("\nN8N_ENCRYPTION_KEY=\n", f"\nN8N_ENCRYPTION_KEY={secrets.token_urlsafe(32)}\n")
    if args.sqlite:
        content = content.replace(
            "DATABASE_URL=postgresql+psycopg://dukaan:local-demo-only@localhost:5432/dukaan",
            "DATABASE_URL=sqlite:///./dukaan.db",
        )
    try:
        with target.open("x", encoding="utf-8", newline="\n") as handle:
            handle.write(content)
    except FileExistsError:
        parser.error(".env already exists; edit it locally rather than overwriting it")
    print("Created ignored root .env with separate random local keys. Secrets were not printed.")
    print("No WhatsApp credentials were configured. Keep this development setup private.")


if __name__ == "__main__":
    main()
