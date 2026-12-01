"""organism_common — Python twin of lib/common.sh (same names, snake_case). Stdlib only.
Import from a toolkit script:  sys.path.insert(0, str(Path(__file__).resolve().parents[N] / "lib"))
"""
from __future__ import annotations
import json, os, re, sys, time
from datetime import datetime, timezone
from pathlib import Path

KIT = Path(__file__).resolve().parents[1]
RESERVED_IDS = {"root", "owner", "kit", "organism", "walls", "patches", "surprises", "archive", "logs", "stewards",
                "sub-roots", "templates", "all", "none"}


def log(msg: str) -> None:
    print(f"[organism] {msg}", file=sys.stderr)


def die(msg: str, code: int = 1) -> None:
    print(f"[organism] error: {msg}", file=sys.stderr)
    sys.exit(code)


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def utc_stamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H-%M-%SZ")


def org_root() -> Path:
    env = os.environ.get("ORGANISM_ROOT")
    if env:
        p = Path(env)
        if not (p / ".organism" / "organism.json").is_file():
            die(f"ORGANISM_ROOT={env} is not an organism (no .organism/organism.json)")
        return p
    d = Path.cwd().resolve()
    for cand in [d, *d.parents]:
        if (cand / ".organism" / "organism.json").is_file():
            os.environ["ORGANISM_ROOT"] = str(cand)
            return cand
    die("not inside an organism (run 'organism init <dir>' or set ORGANISM_ROOT)")
    raise SystemExit(1)


def registry_path() -> Path:
    return org_root() / ".organism" / "registry.json"


_ENV_LINE = re.compile(r"^\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)=(.*)$")


def load_env() -> None:
    """Export KEY=VALUE from ORGANISM_ROOT/.env into os.environ (existing vars win). Never prints values."""
    f = org_root() / ".env"
    if not f.is_file():
        return
    # Same rule as lib/common.sh: environment wins; else the LAST non-empty .env line wins; empty = unset.
    found: dict[str, str] = {}
    for line in f.read_text().splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        m = _ENV_LINE.match(line)
        if not m:
            continue
        key, val = m.group(1), m.group(2).strip()
        if len(val) >= 2 and val[0] == val[-1] and val[0] in "\"'":
            val = val[1:-1]
        if val:
            found[key] = val
    for key, val in found.items():
        if not os.environ.get(key):
            os.environ[key] = val


def json_get(path: Path, dotted: str, default=None):
    try:
        obj = json.loads(Path(path).read_text())
    except (OSError, ValueError):
        return default
    for part in [p for p in dotted.strip(".").split(".") if p]:
        if isinstance(obj, dict) and part in obj:
            obj = obj[part]
        else:
            return default
    return obj


def atomic_write(path: Path, text: str) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f"{path.name}.tmp.{os.getpid()}")
    tmp.write_text(text)
    os.replace(tmp, path)


def slug_ok(s: str) -> bool:
    return bool(re.fullmatch(r"[a-z][a-z0-9-]{1,23}", s)) and not s.endswith("-") and "--" not in s \
        and s not in RESERVED_IDS


def require_cmd(*cmds: str) -> None:
    import shutil
    missing = [c for c in cmds if shutil.which(c) is None]
    if missing:
        die(f"missing command(s): {' '.join(missing)}")
