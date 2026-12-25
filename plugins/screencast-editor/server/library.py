"""Reusable animations: ones shipped with the plugin, plus ones saved by agents on this machine."""

from __future__ import annotations

import json
import os
import re
from pathlib import Path

SHIPPED = Path(__file__).parent / "library"


def _user_dir() -> Path:
    return Path(os.environ.get("SCREENCAST_LIBRARY") or Path.home() / ".screencast-editor" / "library")


def _all() -> dict[str, Path]:
    found = {p.stem: p for p in sorted(SHIPPED.glob("*.json"))}
    found.update({p.stem: p for p in sorted(_user_dir().glob("*.json"))})
    return found


def index() -> list[str]:
    return [f"{name}: {json.loads(path.read_text())['description']}" for name, path in sorted(_all().items())]


def load(name: str) -> dict:
    path = _all().get(name)
    if not path:
        raise ValueError(f"No animation called {name!r}; see list_animations")
    return {**json.loads(path.read_text()), "code": path.with_suffix(".html").read_text()}


def check_code(code: str) -> None:
    if "https://" in code or "http://" in code.replace("http://www.w3.org", ""):
        raise ValueError("Animation code may not load anything from the network; draw it with HTML, CSS and SVG")


def store(name: str, meta: dict, code: str) -> str:
    if not re.fullmatch(r"[a-z][a-z0-9-]{2,40}", name):
        raise ValueError("name: lower-case words joined with '-'")
    check_code(code)
    folder = _user_dir()
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{name}.html").write_text(code)
    (folder / f"{name}.json").write_text(json.dumps(meta, indent=1))
    return str(folder / f"{name}.html")
