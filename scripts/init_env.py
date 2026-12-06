"""Generate private database credentials without overwriting existing configuration."""

import secrets
from pathlib import Path


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    text = (root / ".env.example").read_text(encoding="utf-8")
    text = text.replace("CHANGE_ME", secrets.token_urlsafe(32))
    try:
        with (root / ".env").open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(text)
        (root / ".env").chmod(0o600)
    except FileExistsError:
        print(".env already exists; no changes made.")
        return
    print("Created private .env with a random database password.")


if __name__ == "__main__":
    main()
