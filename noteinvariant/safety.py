"""Portable path and bounded file primitives. Not a hostile-process sandbox."""
from __future__ import annotations

import json
import os
import re
import stat
import unicodedata
from pathlib import Path
from typing import Any

class VaultError(ValueError):
    """Invalid or unsafe input."""

HARD_FILES = 20000
HARD_BYTES = 128 * 1024 * 1024
CONFIG_BYTES = 8 * 1024 * 1024
HARD_STEPS = 10000
HARD_DIRS = 30000
BAD = re.compile(r'[<>:"\\|?*\x00-\x1f\x7f]')
RESERVED = {"CON", "PRN", "AUX", "NUL", "CLOCK$", "CONIN$", "CONOUT$", *{f"COM{i}" for i in "123456789¹²³"}, *{f"LPT{i}" for i in "123456789¹²³"}}

def relative(value: Any) -> str:
    if not isinstance(value, str) or not value or len(value.encode("utf-8", errors="surrogatepass")) > 512:
        raise VaultError("path must be a nonempty portable relative string (max 512 characters)")
    parts = value.split("/")
    if len(parts) > 32:
        raise VaultError("path nesting exceeds 32")
    for part in parts:
        if (not part or part in (".", "..") or len(part.encode("utf-8", errors="surrogatepass")) > 200
            or BAD.search(part) or part.endswith((" ", "."))
            or part.split(".")[0].rstrip(" ").upper() in RESERVED
            or unicodedata.normalize("NFC", part) != part
            or any(unicodedata.category(c) in ("Cs", "Cf") for c in part)):
            raise VaultError(f"unsafe/nonportable path component: {part!r}")
    return value

def plain_int(value: Any, label: str, minimum: int, maximum: int) -> int:
    if type(value) is not int or not minimum <= value <= maximum:
        raise VaultError(f"{label} must be an integer in [{minimum}, {maximum}]")
    return value

def path_guard(path: Path, *, missing: bool = False) -> Path:
    # Reject lexical parent components and links/reparse points anywhere in the absolute path.
    raw = Path(path)
    if ".." in raw.parts:
        raise VaultError("parent components are not permitted")
    path = raw.absolute()
    for item in reversed([path, *path.parents]):
        try:
            info = item.lstat()
        except FileNotFoundError:
            if missing:
                continue
            raise VaultError(f"not found: {item.name}") from None
        if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & 0x400:
            raise VaultError(f"link/reparse point not allowed: {item.name}")
        if item != path and not stat.S_ISDIR(info.st_mode):
            raise VaultError("path parent is not a directory")
    return path

def checked_regular(path: Path) -> os.stat_result:
    item = path.lstat()
    if (not stat.S_ISREG(item.st_mode) or item.st_nlink != 1
        or getattr(item, "st_file_attributes", 0) & 0x400):
        raise VaultError("links, hardlinks and nonregular files are forbidden")
    return item

def read_bytes(path: Path, budget: int) -> bytes:
    before = checked_regular(path)
    if before.st_size > budget:
        raise VaultError("read exceeds byte limit")
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_BINARY", 0)
    fd = os.open(path, flags)
    with os.fdopen(fd, "rb") as f:
        info = os.fstat(f.fileno())
        if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1
            or (info.st_dev, info.st_ino) != (before.st_dev, before.st_ino)
            or info.st_size > budget):
            raise VaultError("file changed during validation")
        raw = f.read(info.st_size + 1)
        after = os.fstat(f.fileno())
    if len(raw) != info.st_size or len(raw) > budget or (after.st_size, after.st_mtime_ns) != (info.st_size, info.st_mtime_ns):
        raise VaultError("file changed or exceeded byte limit during read")
    return raw

def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result = {}
    for key, value in pairs:
        if key in result:
            raise VaultError(f"duplicate JSON key: {key!r}")
        result[key] = value
    return result

def _bad_constant(value: str):
    raise VaultError(f"invalid JSON constant: {value}")

def read_json(path: Path, budget: int = CONFIG_BYTES) -> Any:
    try:
        return json.loads(read_bytes(path_guard(path), budget).decode("utf-8"),
                          object_pairs_hook=_unique_object, parse_constant=_bad_constant)
    except (UnicodeDecodeError, ValueError, RecursionError) as e:
        raise VaultError(f"invalid JSON: {e}") from None

def write_new(path: Path, data: bytes) -> None:
    path = path_guard(path, missing=True)
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_BINARY", 0)
    fd = os.open(path, flags, 0o600)
    with os.fdopen(fd, "wb") as f:
        f.write(data)

def encoded(text: Any) -> bytes:
    if not isinstance(text, str):
        raise VaultError("content must be text")
    try:
        return text.encode("utf-8")
    except UnicodeEncodeError:
        raise VaultError("invalid Unicode content") from None
