"""pil.py — shared helpers for the four pillars (walls, patches, surprises, archive). Stdlib only."""
from __future__ import annotations

import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
KIT = HERE.parents[1]
sys.path[:0] = [str(KIT / "lib"), str(KIT / "core" / "registry")]
import organism_common as oc  # noqa: E402

ENDPOINTS_EXTRA = {"owner", "all"}          # valid wall endpoints that are not registry members
TYPE_RX = re.compile(r"^[A-Z][A-Z0-9_]{1,47}$")
DESC_RX = re.compile(r"^[a-z0-9][a-z0-9_-]{0,47}$")
REQUEST_RX = re.compile(r"^req-(\d{4}-\d{2}-\d{2}T\d{2}-\d{2}-\d{2}Z)(-\d+)?$")
RULE_ID_RX = re.compile(r"\b(?:F-CT-\d+|F-DRIFT-\d+|SA-\d+b?|SW-\d+)\b")

WALL_FLOW = {
    "PENDING": {"ACCEPTED", "IN_PROGRESS", "COMPLETED", "FAILED", "ESCALATED"},
    "ACCEPTED": {"IN_PROGRESS", "COMPLETED", "FAILED"},
    "IN_PROGRESS": {"COMPLETED", "FAILED"},
    "FAILED": {"RETRY", "ESCALATED"},
    "RETRY": {"ACCEPTED", "IN_PROGRESS", "COMPLETED", "FAILED"},
    "ESCALATED": {"COMPLETED"},
    "COMPLETED": set(),
}
MAX_RETRY = 3
SURPRISE_FLOW = {"REPORTED": {"ACKNOWLEDGED", "INTEGRATED", "DEFERRED"},
                 "ACKNOWLEDGED": {"INTEGRATED", "DEFERRED"},
                 "DEFERRED": {"ACKNOWLEDGED", "INTEGRATED"},
                 "INTEGRATED": set()}
URGENCY = ("routine", "elevated", "critical")


def parse_ts(s: str | None) -> datetime | None:
    if not s:
        return None
    for fmt in ("%Y-%m-%dT%H:%M:%SZ", "%Y-%m-%dT%H-%M-%SZ"):
        try:
            return datetime.strptime(s, fmt).replace(tzinfo=timezone.utc)
        except ValueError:
            pass
    return None


def age_hours(s: str | None) -> float | None:
    t = parse_ts(s)
    return None if t is None else round((datetime.now(timezone.utc) - t).total_seconds() / 3600, 1)


def read_json(p: Path):
    try:
        return json.loads(Path(p).read_text())
    except (OSError, ValueError):
        return None


def write_json(p: Path, obj) -> None:
    oc.atomic_write(Path(p), json.dumps(obj, indent=2, ensure_ascii=False) + "\n")


def unique_path(d: Path, stem: str, suffix: str = ".json") -> Path:
    d.mkdir(parents=True, exist_ok=True)
    p, n = d / f"{stem}{suffix}", 2
    while p.exists():
        p, n = d / f"{stem}-{n}{suffix}", n + 1
    return p


def endpoints(root: Path) -> set[str]:
    reg = read_json(root / ".organism" / "registry.json") or {}
    return {m["id"] for m in reg.get("members", [])} | ENDPOINTS_EXTRA


def anti_binder_ok(ab) -> bool:
    return isinstance(ab, dict) and all(isinstance(ab.get(k), str) and ab.get(k).strip()
                                        for k in ("statement", "why_rejected", "resurrection_condition"))


def wall_problems(w) -> list[str]:
    if not isinstance(w, dict):
        return ["not a JSON object"]
    probs = [f"missing '{k}'" for k in ("id", "source", "target", "type", "status", "created_at", "payload") if k not in w]
    if not anti_binder_ok(w.get("anti_binder")):
        probs.append("anti_binder must have statement, why_rejected, resurrection_condition (F-DRIFT-5)")
    if not w.get("citations"):
        probs.append("citations empty (F-DRIFT-3)")
    if w.get("status") not in WALL_FLOW:
        probs.append(f"unknown status {w.get('status')!r}")
    if w.get("request") is not None and not REQUEST_RX.match(str(w["request"])):
        probs.append(f"request {w['request']!r} is not a request id (organism request list)")
    return probs


def iter_walls(root: Path, pruned: bool = False):
    """(channel dir name, path, parsed or None) for every wall file in live channels (pruned: and in walls/.pruned)."""
    dirs = sorted((root / "walls").glob("*-to-*"))
    if pruned:
        dirs += sorted((root / "walls" / ".pruned").glob("*/*-to-*"))
    for d in dirs:
        if not d.is_dir():
            continue
        for f in sorted(d.glob("*.json")):
            yield d.name, f, read_json(f)


# --- requests: a request is the wall walls/owner-to-root/<stamp>_REQUEST[-n].json; its id is req-<stamp>[-n] ---

def find_wall(root: Path, ref: str) -> Path | None:
    """The wall file for a path, a wall id or a request id; finished walls are found after `organism prune` too."""
    m = REQUEST_RX.match(ref)
    if m:
        ref = f"owner-to-root_{m[1]}_REQUEST{m[2] or ''}"
    for p in (Path(ref), root / ref):
        if p.is_file():
            return p
    ch, _, stem = ref.partition("_")
    if "-to-" not in ch or not stem or "/" in ref:
        return None
    homes = [root / "walls", *sorted((root / "walls" / ".pruned").glob("*"))]
    return next((h / ch / f"{stem}.json" for h in homes if (h / ch / f"{stem}.json").is_file()), None)


def pick_request(root: Path, given: str | None = None) -> str | None:
    """The request new work belongs to: the id given ('none' = no request), else the one this session was started
    for ($ORGANISM_REQUEST, set by `organism water`). An unknown id is an error when given, ignored when inherited."""
    rid = given or os.environ.get("ORGANISM_REQUEST")
    if not rid or rid == "none":
        return None
    p = find_wall(root, rid) if REQUEST_RX.match(rid) else None
    if p and (read_json(p) or {}).get("request") == rid:
        return rid
    if given:
        oc.die(f"unknown request '{rid}' (organism request list --all)")
    oc.log(f"ignoring ORGANISM_REQUEST={rid}: no such request here")
    return None
