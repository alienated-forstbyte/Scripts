"""Load gitignored static config from Development/.local/."""

from __future__ import annotations

import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOCAL_DIR = ROOT / ".local"


def local_path(*parts: str) -> Path:
    return LOCAL_DIR.joinpath(*parts)


def require_local(*parts: str) -> Path:
    path = local_path(*parts)
    if not path.is_file():
        example = ROOT / ".local.example" / f"{parts[-1]}.example"
        hint = f" Copy from {example}" if example.exists() else ""
        raise FileNotFoundError(
            f"Missing local config: {path}.{hint} "
            f"(create under .local/ — this directory is gitignored)"
        )
    return path


def load_json(*parts: str):
    path = require_local(*parts)
    return json.loads(path.read_text())


def load_lines(*parts: str) -> list[str]:
    path = require_local(*parts)
    return [
        line.strip()
        for line in path.read_text().splitlines()
        if line.strip() and not line.strip().startswith("#")
    ]


def load_dotenv(*parts: str) -> dict[str, str]:
    """Parse KEY=VALUE file into dict; also export into os.environ."""
    path = require_local(*parts)
    out: dict[str, str] = {}
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, val = line.partition("=")
        key, val = key.strip(), val.strip().strip('"').strip("'")
        out[key] = val
        os.environ.setdefault(key, val)
    return out


def env_or_local(key: str, *dotenv_parts: str, default: str = "") -> str:
    if key in os.environ and os.environ[key]:
        return os.environ[key]
    if dotenv_parts:
        data = load_dotenv(*dotenv_parts)
        return data.get(key, default)
    return default
