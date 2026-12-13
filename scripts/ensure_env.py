import secrets
import shutil
import sys
from pathlib import Path
from urllib.parse import urlparse

_PASSWORD_KEYS = (
    "SEED_CORE_PASSWORD",
    "SEED_SATELLITE_A_PASSWORD",
    "SEED_SATELLITE_B_PASSWORD",
)
_MESSAGE = "Demo passwords are in backend/.env (SEED_*_PASSWORD)"


def main() -> None:
    env_path, example_path, names_only = _paths(sys.argv[1:])
    if not env_path.exists():
        shutil.copyfile(example_path, env_path)
    if names_only:
        _print_names(env_path)
        return
    _fill_passwords(env_path)
    print(_MESSAGE)


def _paths(argv: list[str]) -> tuple[Path, Path, bool]:
    names_only = "--names" in argv
    positional = [arg for arg in argv if arg != "--names"]
    root = Path(__file__).resolve().parent.parent
    if positional:
        env_path = Path(positional[0])
        example_path = env_path.with_name(".env.example")
    else:
        env_path = root / "backend" / ".env"
        example_path = root / "backend" / ".env.example"
    return env_path, example_path, names_only


def _fill_passwords(env_path: Path) -> None:
    original = env_path.read_text(encoding="utf-8")
    lines = original.splitlines()
    seen: set[str] = set()
    changed = False
    for index, line in enumerate(lines):
        key, separator, value = line.partition("=")
        if not separator or key not in _PASSWORD_KEYS:
            continue
        seen.add(key)
        if value == "":
            lines[index] = f"{key}={secrets.token_urlsafe(12)}"
            changed = True
    for key in _PASSWORD_KEYS:
        if key not in seen:
            lines.append(f"{key}={secrets.token_urlsafe(12)}")
            changed = True
    if not changed:
        return
    rendered = "\n".join(lines)
    if rendered:
        rendered += "\n"
    env_path.write_text(rendered, encoding="utf-8")


def _print_names(env_path: Path) -> None:
    values = _assignments(env_path)
    database_name = _database_name(values.get("DATABASE_URL", ""))
    test_database_name = _database_name(values.get("TEST_DATABASE_URL", ""))
    if database_name == "":
        _fail("DATABASE_URL is missing a database name")
    if test_database_name == "":
        _fail("TEST_DATABASE_URL is missing a database name")
    if not test_database_name.endswith("_test"):
        _fail(f"TEST_DATABASE_URL database {test_database_name} must end with _test")
    print(database_name)
    print(test_database_name)


def _assignments(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        key, separator, value = line.partition("=")
        if separator and key:
            values[key] = value
    return values


def _database_name(url: str) -> str:
    return urlparse(url).path.lstrip("/").split("/", 1)[0]


def _fail(message: str) -> None:
    print(message, file=sys.stderr)
    raise SystemExit(1)


if __name__ == "__main__":
    main()
