"""Standardized CLI JSON Return Envelope (v3 Contract, Section 8).

Every v3 CLI subcommand emits deterministic JSON on stdout containing:
  ok, project_id, revision, artifacts, changes, warnings, requires_input
On error, adds:
  error_code, reason, suggested_fixes
and exits with a non-zero status code.
"""

from __future__ import annotations

import json
import sys
from typing import Any


def make_envelope(
    *,
    ok: bool = True,
    project_id: str = "",
    revision: int | None = None,
    artifacts: list[Any] | None = None,
    changes: list[Any] | None = None,
    warnings: list[Any] | None = None,
    requires_input: list[Any] | None = None,
    **extra: Any,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "ok": bool(ok),
        "project_id": str(project_id or ""),
        "revision": revision,
        "artifacts": list(artifacts or []),
        "changes": list(changes or []),
        "warnings": list(warnings or []),
        "requires_input": list(requires_input or []),
    }
    payload.update(extra)
    return payload


def make_error_envelope(
    *,
    error_code: str,
    reason: str,
    suggested_fixes: list[str] | None = None,
    project_id: str = "",
    revision: int | None = None,
    warnings: list[Any] | None = None,
    **extra: Any,
) -> dict[str, Any]:
    return make_envelope(
        ok=False,
        project_id=project_id,
        revision=revision,
        warnings=warnings,
        error_code=error_code,
        reason=reason,
        suggested_fixes=list(suggested_fixes or []),
        **extra,
    )


def emit_and_exit(envelope: dict[str, Any], exit_code: int | None = None) -> None:
    print(json.dumps(envelope, ensure_ascii=False, indent=2))
    if exit_code is None:
        exit_code = 0 if envelope.get("ok") else 1
    if exit_code != 0:
        raise SystemExit(exit_code)
