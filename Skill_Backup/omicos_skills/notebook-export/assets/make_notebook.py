"""Convert an OmicOS trajectory `.jsonl` into a Jupyter `.ipynb`.

Walks the trajectory line by line and emits a self-contained notebook:

- `assistant` text + `reasoning_content`     → markdown cells
- `run_python_code` tool call                 → code cell, with the
                                                matching tool_result as
                                                its `outputs[]`
- `shell` tool call                           → code cell prefixed with
                                                `%%bash` (Jupyter magic),
                                                JSON envelope stripped
- `file_manager__write`                       → markdown cell announcing
                                                the file path + preview
- figures the kernel auto-captured            → base64-embedded
                                                `display_data` outputs
- every `outputs/<run>/figures/*.png`         → final "Figures gallery"
                                                section, also base64
                                                inlined so the notebook
                                                is fully portable.

Skipped (deliberate, they're agent bookkeeping not analysis):
`plan_*`, `task_*`, `registry_lookup`, `skill`, `skill_lookup`,
`skill_resource`, `file_manager__list`, `file_manager__read`.

The output `.ipynb` is `nbformat: 4`, self-contained (no external
asset deps), and rerunnable in Jupyter: restart kernel + Run All
reproduces the run end-to-end barring time-stamped paths.

Public entry point: `make_notebook(traj_path, out_path) -> stats`.
CLI: `python make_notebook.py <traj.jsonl> <out.ipynb>`.
"""

from __future__ import annotations

import base64
import json
import os
import re
import sys
from pathlib import Path


# ----------------------------------------------------------------------
# Cell construction helpers
# ----------------------------------------------------------------------

def _md_cell(text: str) -> dict:
    return {
        "cell_type": "markdown",
        "metadata": {},
        "source": text.splitlines(keepends=True) if text else [""],
    }


def _code_cell(source: str, outputs: list[dict] | None = None, exec_count: int | None = None) -> dict:
    return {
        "cell_type": "code",
        "execution_count": exec_count,
        "metadata": {},
        "outputs": outputs or [],
        "source": source.splitlines(keepends=True) if source else [""],
    }


def _stream_output(text: str, name: str = "stdout") -> dict:
    return {
        "output_type": "stream",
        "name": name,
        "text": text.splitlines(keepends=True) if text else [""],
    }


_IMAGE_MIME = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".gif": "image/gif",
    ".webp": "image/webp",
    ".svg": "image/svg+xml",
}


def _image_display(path: Path) -> dict | None:
    """Embed PNG/JPG/SVG as base64 `display_data` so the notebook is
    self-contained when scp'd elsewhere. Returns None when the file is
    missing / unreadable / not an image."""
    if not path.is_file():
        return None
    mime = _IMAGE_MIME.get(path.suffix.lower())
    if mime is None:
        return None
    try:
        raw = path.read_bytes()
    except OSError:
        return None
    if mime == "image/svg+xml":
        data = {mime: raw.decode("utf-8", errors="replace")}
    else:
        data = {mime: base64.b64encode(raw).decode("ascii")}
    return {"output_type": "display_data", "data": data, "metadata": {}}


# ----------------------------------------------------------------------
# Trajectory parsing
# ----------------------------------------------------------------------

# Tools we render as cells. Everything else (plan / task / registry /
# skill / file_manager__read / file_manager__list) is silently skipped
# — they're bookkeeping, not the analysis the user wants to audit.
_RENDER_TOOLS = {"run_python_code", "shell", "file_manager__write"}

# ANSI escape stripper — `ov.*` summary boxes print colourful frames
# that survive as garbage `\x1b[34m…` if you don't strip them.
_ANSI_RE = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")


def _strip_ansi(s: str) -> str:
    return _ANSI_RE.sub("", s)


def _extract_text_from_tool_result(tr_msg: dict, tool_name: str) -> tuple[list[dict], list[str]]:
    """Return (outputs, figure_paths) for a tool_result.

    Tools shape their results differently:
    - `shell` returns a JSON envelope `{exit_code, shell, stdout, stderr,
      success}`. We unwrap to stdout + stderr.
    - `run_python_code` may return either a plain text string OR an
      envelope `{success, stdout, stderr, error, figures, ...}`. Try
      JSON first, fall back to plain text.
    - everything else: plain text.
    """
    content = tr_msg.get("content", "")
    if isinstance(content, list):
        content = "".join(c.get("text", "") for c in content if isinstance(c, dict))
    if not isinstance(content, str):
        content = json.dumps(content, ensure_ascii=False)

    outputs: list[dict] = []
    figures: list[str] = []

    looks_like_envelope = content.lstrip().startswith("{")
    parsed_envelope: dict | None = None
    if looks_like_envelope and tool_name in ("shell", "run_python_code"):
        try:
            parsed_envelope = json.loads(content)
        except json.JSONDecodeError:
            parsed_envelope = None

    if parsed_envelope is not None:
        stdout = _strip_ansi(str(parsed_envelope.get("stdout") or ""))
        stderr = _strip_ansi(str(parsed_envelope.get("stderr") or ""))
        err = parsed_envelope.get("error")
        if stdout.strip():
            outputs.append(_stream_output(stdout))
        if stderr.strip():
            outputs.append(_stream_output(stderr, name="stderr"))
        if err and isinstance(err, str) and err.strip() and not stderr.strip():
            outputs.append(_stream_output(_strip_ansi(err), name="stderr"))
        # shell-specific: surface non-zero exits when there was no other output
        if tool_name == "shell":
            exit_code = parsed_envelope.get("exit_code")
            if exit_code not in (0, None) and not stdout.strip() and not stderr.strip():
                outputs.append(_stream_output(f"[shell exit code {exit_code}]\n", name="stderr"))
        # figures: only run_python_code's envelope carries this — it's the
        # worker's auto-captured plt.show() output, not explicit savefig().
        for f in parsed_envelope.get("figures") or []:
            if isinstance(f, str) and f:
                figures.append(f)
    else:
        clean = _strip_ansi(content)
        if clean.strip():
            outputs.append(_stream_output(clean))

    # Top-level figures field, if present alongside content
    for f in tr_msg.get("figures") or []:
        if isinstance(f, str) and f and f not in figures:
            figures.append(f)

    return outputs, figures


# ----------------------------------------------------------------------
# Main entry point
# ----------------------------------------------------------------------

def make_notebook(traj_path: str | os.PathLike, out_path: str | os.PathLike) -> dict:
    """Convert *traj_path* (`.jsonl`) into a Jupyter notebook at *out_path*.

    Returns a stats dict (cell counts, figure count, skipped tool count)
    useful for both logging and the agent's REPORT.md summary line.

    Raises FileNotFoundError if *traj_path* doesn't exist.
    """
    traj_path = Path(traj_path)
    out_path = Path(out_path)
    if not traj_path.is_file():
        raise FileNotFoundError(f"trajectory not found: {traj_path}")

    events: list[dict] = []
    workspace_root: Path | None = None
    with open(traj_path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                ev = json.loads(line)
            except json.JSONDecodeError:
                continue
            events.append(ev)
            if workspace_root is None:
                cwd = (ev.get("env") or {}).get("cwd")
                if cwd:
                    workspace_root = Path(cwd)
    if workspace_root is None:
        workspace_root = traj_path.parent

    cells: list[dict] = []
    exec_count = 0
    stats = {
        "events_total": len(events),
        "code_cells": 0,
        "markdown_cells": 0,
        "shell_cells": 0,
        "files_written": 0,
        "figures": 0,
        "skipped_tools": 0,
    }

    # Title cell
    first_assistant_agent = next(
        (e.get("agent_name") for e in events if e.get("type") == "assistant" and e.get("agent_name")),
        "unknown",
    )
    session_id = (events[0].get("session_id") if events else "") or traj_path.stem
    first_ts = events[0].get("iso_timestamp", "") if events else ""
    last_ts = events[-1].get("iso_timestamp", "") if events else ""

    cells.append(_md_cell(
        f"# OmicOS trajectory — `{session_id}`\n\n"
        f"**Agent**: {first_assistant_agent}  \n"
        f"**Started**: {first_ts}  \n"
        f"**Last event**: {last_ts}  \n"
        f"**Source trajectory**: `{traj_path.name}`\n\n"
        f"_Auto-generated from the OmicOS trajectory log. Code cells are the_\n"
        f"_actual `run_python_code` / `shell` invocations the agent issued, in_\n"
        f"_execution order. Restart kernel + Run All to reproduce._\n"
    ))
    stats["markdown_cells"] += 1

    last_user_text = ""

    for ev in events:
        t = ev.get("type")
        msg = ev.get("message", {}) or {}

        if t == "user":
            content = msg.get("content", "")
            if isinstance(content, list):
                content = "".join(c.get("text", "") for c in content if isinstance(c, dict))
            if isinstance(content, str) and content.strip() and content != last_user_text:
                blockquoted = content.replace("\n", "\n> ")
                cells.append(_md_cell(f"### 👤 User\n\n> {blockquoted}"))
                stats["markdown_cells"] += 1
                last_user_text = content
            continue

        if t == "system":
            continue

        if t != "assistant":
            continue

        # Agent reasoning + visible text → markdown
        reasoning = msg.get("reasoning_content")
        text = msg.get("content")
        if isinstance(text, list):
            text = "".join(c.get("text", "") for c in text if isinstance(c, dict))
        narration_parts: list[str] = []
        if reasoning and isinstance(reasoning, str) and reasoning.strip():
            narration_parts.append(f"💭 _{reasoning.strip()}_")
        if text and isinstance(text, str) and text.strip():
            narration_parts.append(text.strip())
        if narration_parts:
            cells.append(_md_cell("\n\n".join(narration_parts)))
            stats["markdown_cells"] += 1

        for tc in msg.get("tool_calls", []) or []:
            tool_name = (tc.get("function") or {}).get("name", "")
            args_raw = (tc.get("function") or {}).get("arguments", "{}")
            try:
                args = json.loads(args_raw) if isinstance(args_raw, str) else (args_raw or {})
            except json.JSONDecodeError:
                args = {"_raw": args_raw}

            if tool_name not in _RENDER_TOOLS:
                stats["skipped_tools"] += 1
                continue

            tc_id = tc.get("id")
            tr_msg: dict = {}
            for child_ev in events:
                if child_ev.get("type") == "tool_result" and child_ev.get("message", {}).get("tool_call_id") == tc_id:
                    tr_msg = child_ev.get("message", {}) or {}
                    break

            if tool_name == "run_python_code":
                code = args.get("code", "")
                outputs, figures = _extract_text_from_tool_result(tr_msg, tool_name)
                # Inline any auto-captured figures the kernel emitted
                # (these come from plt.show() / plt.close(), not explicit
                # savefig — those get caught by the gallery sweep).
                for fpath in figures:
                    full = Path(fpath)
                    if not full.is_absolute():
                        full = workspace_root / fpath
                    img = _image_display(full)
                    if img is not None:
                        outputs.append(img)
                        stats["figures"] += 1
                exec_count += 1
                cells.append(_code_cell(code, outputs=outputs, exec_count=exec_count))
                stats["code_cells"] += 1

            elif tool_name == "shell":
                cmd = args.get("command") or args.get("cmd") or ""
                if not cmd:
                    continue
                outputs, _ = _extract_text_from_tool_result(tr_msg, tool_name)
                exec_count += 1
                cells.append(_code_cell(f"%%bash\n{cmd}", outputs=outputs, exec_count=exec_count))
                stats["shell_cells"] += 1

            elif tool_name == "file_manager__write":
                path = args.get("path") or args.get("filename") or args.get("target") or "<unknown>"
                content = args.get("content", "") or ""
                preview = content[:400] + ("…" if len(content) > 400 else "")
                cells.append(_md_cell(
                    f"📝 **Wrote** `{path}` ({len(content)} chars)\n\n"
                    "```\n" + preview + "\n```"
                ))
                stats["files_written"] += 1
                stats["markdown_cells"] += 1

    # ── Final figures gallery ──────────────────────────────────────────
    # Many agents save figures via f-string interpolation or via
    # shell-Python (which doesn't trigger the kernel's auto-capture).
    # Walk the output dir's `figures/` on disk so every PNG ends up in
    # the notebook regardless of how it was saved. This is what makes
    # the .ipynb genuinely self-contained when scp'd to a colleague.
    figures_dir = out_path.parent / "figures"
    if figures_dir.is_dir():
        gallery_imgs = (
            sorted(figures_dir.glob("*.png"))
            + sorted(figures_dir.glob("*.jpg"))
            + sorted(figures_dir.glob("*.svg"))
        )
        if gallery_imgs:
            cells.append(_md_cell(
                "---\n\n## Figures gallery\n\n"
                f"All `{figures_dir.name}/` files written during this run, "
                f"inlined so the notebook is self-contained.\n"
            ))
            stats["markdown_cells"] += 1
            for img_path in gallery_imgs:
                rel = img_path.relative_to(out_path.parent)
                exec_count += 1
                img = _image_display(img_path)
                outs = [img] if img else []
                cells.append(_code_cell(f"# {rel}", outputs=outs, exec_count=exec_count))
                stats["code_cells"] += 1
                if img:
                    stats["figures"] += 1

    nb = {
        "cells": cells,
        "metadata": {
            "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
            "language_info": {"name": "python"},
            "omicos_trajectory": {
                "session_id": session_id,
                "agent": first_assistant_agent,
                "first_ts": first_ts,
                "last_ts": last_ts,
                "stats": stats,
            },
        },
        "nbformat": 4,
        "nbformat_minor": 5,
    }

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(nb, indent=1, ensure_ascii=False), encoding="utf-8")
    return stats


def latest_trajectory_for(workspace_root: str | os.PathLike) -> Path | None:
    """Return the most-recently-modified trajectory `.jsonl` under
    `<workspace_root>/.omicos/trajectories/`, or None if none exist.

    Agents call this at end-of-run to find their own trajectory
    without having to track the session id themselves.
    """
    root = Path(workspace_root) / ".omicos" / "trajectories"
    if not root.is_dir():
        return None
    candidates = sorted(root.glob("*.jsonl"), key=lambda p: p.stat().st_mtime, reverse=True)
    return candidates[0] if candidates else None


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print(__doc__)
        sys.exit(2)
    stats = make_notebook(sys.argv[1], sys.argv[2])
    print(f"wrote {sys.argv[2]}")
    print(f"  {stats}")
