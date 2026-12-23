"""Ephemeral pytest sandbox verifier and Python code extractor."""

from __future__ import annotations

import ast
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Tuple

from fixtures import BenchTask


_FENCE_RE = re.compile(r"```(?:python|py)?\s*\n(.*?)```", re.DOTALL | re.IGNORECASE)


def extract_python_code(text: str) -> str:
    m = _FENCE_RE.search(text or "")
    if m:
        return m.group(1).strip() + "\n"
    return (text or "").strip() + "\n"


def is_ast_valid(code: str) -> bool:
    try:
        ast.parse(code)
        return True
    except SyntaxError:
        return False


def run_sandbox_pytest(task: BenchTask, candidate_code: str, timeout_s: float = 8.0) -> Tuple[bool, str]:
    """Write repo files + candidate_code into an isolated temp dir and run pytest."""
    if not candidate_code.strip() or not is_ast_valid(candidate_code):
        return False, "SyntaxError: invalid Python AST"

    with tempfile.TemporaryDirectory(prefix="om_market_") as tmpdir:
        root = Path(tmpdir)
        for rel_path, content in task.repo_files.items():
            p = root / rel_path
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(content, encoding="utf-8")
        target = root / task.target_file
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(candidate_code, encoding="utf-8")

        env = os.environ.copy()
        env["PYTHONPATH"] = str(root)
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        try:
            proc = subprocess.run(
                [sys.executable, "-m", "pytest", "-q", "--tb=short", task.test_file],
                cwd=str(root),
                env=env,
                capture_output=True,
                text=True,
                timeout=timeout_s,
            )
            out = (proc.stdout + "\n" + proc.stderr).strip()
            return proc.returncode == 0, out[-1200:]
        except subprocess.TimeoutExpired:
            return False, "TimeoutExpired: pytest exceeded timeout"
