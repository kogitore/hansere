import json
import sys
from pathlib import Path

from fastapi import FastAPI

from app.config import get_settings
from app.main import create_app


def contract_app() -> FastAPI:
    return create_app(get_settings().model_copy(update={"hansere_demo_login": True}))


def main() -> None:
    app = contract_app()
    payload = json.dumps(app.openapi(), indent=2, ensure_ascii=False) + "\n"
    if len(sys.argv) > 1:
        Path(sys.argv[1]).write_text(payload, encoding="utf-8")
    else:
        sys.stdout.write(payload)


if __name__ == "__main__":
    main()
