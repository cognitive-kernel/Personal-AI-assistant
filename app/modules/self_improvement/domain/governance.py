"""Portable, deterministic validation of reviewable unified-diff patches."""
from __future__ import annotations

import hashlib
import re
from typing import Any

_MAX_PATCH_BYTES = 256 * 1024
_MAX_FILES = 20
_ALLOWED_PATH = re.compile(r"^(?:app/.+\.py|tests/.+\.py|docs/.+\.md)$")
_DIFF_HEADER = re.compile(r"^diff --git a/([^\s]+) b/([^\s]+)$")


class GovernanceError(ValueError):
    """A patch violates the portable reviewability contract."""


def _hash_patch(patch: str) -> str:
    return hashlib.sha256(patch.encode("utf-8")).hexdigest()


def validate_patch_format(patch: str) -> dict[str, Any]:
    if not isinstance(patch, str) or not patch.strip():
        raise GovernanceError("patch must be non-empty unified diff text.")
    try:
        encoded = patch.encode("utf-8")
    except UnicodeEncodeError as exc:
        raise GovernanceError("patch must be valid UTF-8 text.") from exc
    if len(encoded) > _MAX_PATCH_BYTES or "\x00" in patch:
        raise GovernanceError("patch exceeds the 256 KiB limit or contains NUL characters.")
    if "GIT binary patch" in patch or "Binary files " in patch:
        raise GovernanceError("Binary patches are not allowed.")
    forbidden = (
        "rename from ", "rename to ", "deleted file mode ", "old mode ",
        "new mode ", "new file mode 120000", "new file mode 160000",
    )
    if any(token in patch for token in forbidden):
        raise GovernanceError("Renames, deletions, symlinks, and submodules are not allowed.")
    if re.search(r"^index [0-9a-f]+\.\.0{6,}(?:\s|$)", patch, re.MULTILINE):
        raise GovernanceError("Deletion patches are not allowed.")

    paths: list[str] = []
    current_path: str | None = None
    has_hunk = False
    for line in patch.splitlines():
        if line.startswith("diff --git "):
            match = _DIFF_HEADER.fullmatch(line)
            if not match:
                raise GovernanceError("Patch contains an unsupported or ambiguous diff path.")
            old_path, new_path = match.groups()
            if old_path != new_path:
                raise GovernanceError("Each patch file must keep the same path; renames are not allowed.")
            path = old_path
            if path.startswith("/") or "\\" in path or any(part in {"", ".", ".."} for part in path.split("/")):
                raise GovernanceError("Patch paths must be relative and cannot traverse directories.")
            if not _ALLOWED_PATH.fullmatch(path):
                raise GovernanceError("Only Python files under app/ or tests/ and Markdown under docs/ are allowed.")
            if path.startswith("docs/") and path.endswith(".md") is False:
                raise GovernanceError("Only Markdown documentation files are allowed.")
            paths.append(path)
            current_path = path
        elif line.startswith("--- "):
            old = line[4:].split("\t", 1)[0]
            if old != "/dev/null" and (not current_path or old != "a/" + current_path):
                raise GovernanceError("Patch old-file header does not match the reviewed path.")
            if old == "/dev/null" and not current_path:
                raise GovernanceError("New-file patch is missing its diff header.")
        elif line.startswith("+++ "):
            new = line[4:].split("\t", 1)[0]
            if new != "b/" + current_path if current_path else True:
                raise GovernanceError("Patch new-file header does not match the reviewed path.")
        elif line.startswith("@@ "):
            if current_path is None:
                raise GovernanceError("Patch hunk appears before a file header.")
            has_hunk = True
    if not paths or len(paths) > _MAX_FILES or len(set(paths)) != len(paths):
        raise GovernanceError("Patch must touch between 1 and 20 unique allow-listed files.")
    if not has_hunk:
        raise GovernanceError("Patch must contain at least one unified diff hunk.")
    return {"files": paths, "file_count": len(paths), "sha256": _hash_patch(patch), "bytes": len(encoded)}
