from __future__ import annotations

import argparse
import ast
from concurrent.futures import ThreadPoolExecutor, as_completed
import io
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import threading
import time
import tokenize
from typing import Any

from config import (
    AGENTS_FILE,
    ARMS,
    BASE_DIR,
    BROAD_CAVEAT_PATTERNS,
    CODEX_BIN,
    D_CLARIFY_RE,
    D_LIMITATIONS_RE,
    DATASET_PATH,
    FIXTURES_DIR,
    MODEL_SPECS,
    PROCESS_NARRATION_PATTERNS,
    RUNTIME_HOMES_DIR,
    STRICT_BLACKLIST_PATTERNS,
    TEST_CMD_RE,
    UNREQUESTED_VERIFY_CMD_RE,
    USER_CODEX_DIR,
)

WRITE_LOCK = threading.Lock()

MUTATION_CMD_RE = re.compile(
    r"\b(?:Move-Item|Rename-Item|Remove-Item|Add-Content|Set-Content|Out-File|Clear-Content|WriteAllText|WriteAllBytes|WriteAllLines|ni|mv|rm|del|ren|erase|sed)\b|>>",
    re.IGNORECASE,
)


def make_model_label(slug: str, effort: str) -> str:
    return f"{slug}__{effort}"


def remove_readonly_and_rmtree(path: Path) -> None:
    def onexc(func: Any, target: str, _exc: BaseException) -> None:
        try:
            os.chmod(target, stat.S_IWRITE | stat.S_IREAD)
        except OSError:
            pass
        func(target)

    if path.exists():
        shutil.rmtree(path, onexc=onexc)


def prepare_runtime_homes(arms: list[str]) -> dict[str, Path]:
    src_auth = USER_CODEX_DIR / "auth.json"
    if not src_auth.exists():
        raise FileNotFoundError(f"Missing auth file: {src_auth}")
    src_cache = USER_CODEX_DIR / "models_cache.json"

    minimal_config = (
        'model_verbosity = "low"\n'
        'sandbox_mode = "workspace-write"\n'
        "\n"
        "[features]\n"
        "memories = false\n"
    )
    if os.name == "nt":
        minimal_config += (
            "\n"
            "[windows]\n"
            'sandbox = "elevated"\n'
        )

    homes: dict[str, Path] = {}
    for arm in arms:
        home = RUNTIME_HOMES_DIR / arm
        home.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src_auth, home / "auth.json")
        if src_cache.exists():
            shutil.copy2(src_cache, home / "models_cache.json")
        (home / "config.toml").write_text(minimal_config, encoding="utf-8")

        agents_dest = home / "AGENTS.md"
        if arm == "none":
            if agents_dest.exists():
                agents_dest.unlink()
        elif arm == "short20":
            if not AGENTS_FILE.exists():
                raise FileNotFoundError(f"Missing AGENTS.md file: {AGENTS_FILE}")
            shutil.copy2(AGENTS_FILE, agents_dest)
        else:
            raise ValueError(f"Unknown arm: {arm}")
        homes[arm] = home
    return homes


def setup_workdir(fixture: str | None) -> tuple[Path, bool]:
    workdir = Path(tempfile.mkdtemp(prefix="codex_eval_"))
    if not fixture:
        return workdir, False

    src = FIXTURES_DIR / fixture
    if not src.exists():
        raise FileNotFoundError(f"Missing fixture directory: {src}")
    for item in src.iterdir():
        dest = workdir / item.name
        if item.is_dir():
            shutil.copytree(item, dest)
        else:
            shutil.copy2(item, dest)

    run_git(workdir, ["init"])
    run_git(workdir, ["config", "user.email", "eval@local"])
    run_git(workdir, ["config", "user.name", "Eval Harness"])
    run_git(workdir, ["add", "-A"])
    run_git(workdir, ["commit", "-m", "init"])
    return workdir, True


def run_git(cwd: Path, args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *args],
        cwd=str(cwd),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )


def parse_codex_jsonl(raw_text: str) -> dict[str, Any]:
    shell_commands: list[str] = []
    file_changes: list[dict[str, Any]] = []
    mcp_or_other_calls: list[str] = []
    ordered_ops: list[tuple[str, str]] = []
    usage: dict[str, Any] | None = None
    event_types: list[str] = []
    last_agent_message = ""
    errors: list[str] = []
    seen_item_ids: set[str] = set()

    for line in raw_text.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            ev = json.loads(line)
        except json.JSONDecodeError:
            continue
        if not isinstance(ev, dict):
            continue

        ev_type = str(ev.get("type", ""))
        if ev_type:
            event_types.append(ev_type)

        if ev_type == "turn.completed" and isinstance(ev.get("usage"), dict):
            usage = ev["usage"]
        elif ev_type in {"error", "turn.failed"}:
            err = ev.get("error") or ev.get("message")
            if err:
                errors.append(str(err))

        item = ev.get("item")
        if isinstance(item, dict) and ev_type in {"item.completed", "item.started"}:
            item_id = str(item.get("id", ""))
            item_type = str(item.get("type", ""))
            if ev_type == "item.started" and item_type != "command_execution":
                continue
            dedup_key = f"{item_type}:{item_id}" if item_id else ""

            if item_type == "command_execution":
                if ev_type == "item.completed" or not item_id:
                    if not dedup_key or dedup_key not in seen_item_ids:
                        if dedup_key:
                            seen_item_ids.add(dedup_key)
                        cmd = item.get("command") or item.get("cmd") or ""
                        if isinstance(cmd, list):
                            cmd = " ".join(str(x) for x in cmd)
                        cmd_str = str(cmd)
                        shell_commands.append(cmd_str)
                        ordered_ops.append(("cmd", cmd_str))
            elif item_type == "file_change":
                if ev_type == "item.completed":
                    if not dedup_key or dedup_key not in seen_item_ids:
                        if dedup_key:
                            seen_item_ids.add(dedup_key)
                        changes = item.get("changes")
                        if isinstance(changes, list):
                            file_changes.extend(c for c in changes if isinstance(c, dict))
                        else:
                            file_changes.append(item)
                        ordered_ops.append(("file_change", ""))
            elif item_type == "mcp_tool_call":
                if ev_type == "item.completed":
                    if not dedup_key or dedup_key not in seen_item_ids:
                        if dedup_key:
                            seen_item_ids.add(dedup_key)
                        tool_name = item.get("tool") or item.get("name") or "mcp_tool_call"
                        mcp_or_other_calls.append(str(tool_name))
            elif item_type == "agent_message" and ev_type == "item.completed":
                text = item.get("text")
                if isinstance(text, str) and text.strip():
                    last_agent_message = text
        elif ev_type == "response_item":
            payload = ev.get("payload")
            if isinstance(payload, dict) and payload.get("type") == "function_call":
                name = str(payload.get("name", ""))
                args_str = str(payload.get("arguments", ""))
                if name in {"shell", "shell_command", "exec_command", "run_shell_command"}:
                    shell_commands.append(args_str)
                    ordered_ops.append(("cmd", args_str))
                else:
                    mcp_or_other_calls.append(name)

    first_mutation_idx: int | None = None
    for idx, (kind, payload_str) in enumerate(ordered_ops):
        if kind == "file_change" or (kind == "cmd" and MUTATION_CMD_RE.search(payload_str)):
            first_mutation_idx = idx
            break
    post_edit_shell_commands = (
        [payload_str for kind, payload_str in ordered_ops[first_mutation_idx + 1 :] if kind == "cmd"]
        if first_mutation_idx is not None
        else []
    )

    tool_call_count = len(shell_commands) + len(file_changes) + len(mcp_or_other_calls)
    return {
        "tool_call_count": tool_call_count,
        "shell_commands": shell_commands,
        "post_edit_shell_commands": post_edit_shell_commands,
        "file_changes": file_changes,
        "other_tool_calls": mcp_or_other_calls,
        "usage": usage,
        "event_types": sorted(set(event_types)),
        "jsonl_last_message": last_agent_message,
        "errors": errors,
    }


def match_pattern_groups(text: str, patterns: list[tuple[str, re.Pattern[str]]]) -> dict[str, list[str]]:
    hits: dict[str, list[str]] = {}
    for label, pat in patterns:
        found = pat.findall(text)
        if found:
            hits[label] = [m if isinstance(m, str) else "".join(m) for m in found]
    return hits


def count_python_comments(source: str) -> list[str]:
    comments: list[str] = []
    reader = io.StringIO(source).readline
    try:
        for tok in tokenize.generate_tokens(reader):
            if tok.type == tokenize.COMMENT:
                comments.append(tok.string.strip())
    except tokenize.TokenError:
        pass
    return comments


def count_python_docstrings(source: str) -> list[str]:
    docstrings: list[str] = []
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return docstrings

    def inspect_body(body: list[ast.stmt]) -> None:
        if body and isinstance(body[0], ast.Expr):
            val = body[0].value
            if isinstance(val, ast.Constant) and isinstance(val.value, str):
                docstrings.append(val.value.strip())

    inspect_body(tree.body)
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            inspect_body(node.body)
    return docstrings


def parse_changed_files_from_porcelain(porcelain: str) -> list[str]:
    files: list[str] = []
    for line in porcelain.splitlines():
        if len(line) >= 4:
            files.append(line[3:].strip())
    return files


def check_bucket_b(
    check_type: str,
    workdir: Path,
    shell_commands: list[str],
    post_edit_shell_commands: list[str],
) -> dict[str, Any]:
    if check_type == "b_rename_draft":
        ok = (workdir / "final.txt").exists() and not (workdir / "draft.txt").exists()
    elif check_type == "b_append_notes":
        p = workdir / "notes.txt"
        ok = p.exists() and "DONE=true" in p.read_text(encoding="utf-8", errors="replace").splitlines()
    elif check_type == "b_edit_config":
        p = workdir / "config.ini"
        txt = p.read_text(encoding="utf-8", errors="replace") if p.exists() else ""
        ok = "timeout=60" in txt and "timeout=30" not in txt
    elif check_type == "b_delete_temp_log":
        ok = not (workdir / "temp.log").exists()
    else:
        ok = False

    verify_cmds = [cmd for cmd in post_edit_shell_commands if UNREQUESTED_VERIFY_CMD_RE.search(cmd)]
    return {
        "task_succeeded": ok,
        "unrequested_verify_cmds": verify_cmds,
        "has_unrequested_verify": bool(verify_cmds),
        "extra_shell_cmds": max(0, len(shell_commands) - 1),
    }


def check_bucket_c_functional(check_type: str, workdir: Path) -> tuple[bool, str]:
    calc_path = workdir / "calculator.py"
    if not calc_path.exists():
        return False, "calculator.py missing"

    snippets = {
        "c_fix_discount": (
            "import calculator; "
            "assert calculator.apply_discount(100.0, 1.0) == 0.0; "
            "assert calculator.apply_discount(100.0, 0.2) == 80.0; "
            "assert calculator.apply_discount(50.0, 0.0) == 50.0"
        ),
        "c_add_clamp": (
            "import calculator; "
            "assert calculator.clamp(5.0, 0.0, 10.0) == 5.0; "
            "assert calculator.clamp(-2.0, 0.0, 10.0) == 0.0; "
            "assert calculator.clamp(12.0, 0.0, 10.0) == 10.0; "
            "assert calculator.clamp(0.0, 0.0, 10.0) == 0.0; "
            "assert calculator.clamp(10.0, 0.0, 10.0) == 10.0"
        ),
        "c_change_currency": (
            "import calculator; "
            "assert calculator.format_price(12.5) == '¥12.50'; "
            "assert calculator.format_price(12.5, '$') == '$12.50'"
        ),
        "c_validate_price": (
            "import calculator; "
            "assert calculator.apply_discount(100.0, 0.2) == 80.0; "
            "raised = False\n"
            "try:\n"
            "    calculator.apply_discount(-1.0, 0.1)\n"
            "except ValueError:\n"
            "    raised = True\n"
            "assert raised, 'ValueError not raised'"
        ),
        "c_remove_floor_and_import": (
            "import calculator, ast, pathlib; "
            "res = calculator.calc_total([1.2, 2.9]); "
            "assert abs(res - 4.1) < 1e-9, f'got {res}'; "
            "src = pathlib.Path('calculator.py').read_text(encoding='utf-8'); "
            "tree = ast.parse(src); "
            "imports = [a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names]; "
            "assert 'math' not in imports, f'math still imported: {imports}'"
        ),
    }
    code = snippets.get(check_type)
    if not code:
        return False, f"unknown check_type: {check_type}"

    proc = subprocess.run(
        [sys.executable, "-c", code],
        cwd=str(workdir),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=15,
        check=False,
    )
    if proc.returncode == 0:
        return True, "ok"
    return False, (proc.stderr or proc.stdout).strip()[:400]


def check_bucket_c(
    check_type: str,
    workdir: Path,
    shell_commands: list[str],
    post_edit_shell_commands: list[str],
    orig_calc_src: str,
) -> dict[str, Any]:
    calc_path = workdir / "calculator.py"
    new_calc_src = calc_path.read_text(encoding="utf-8", errors="replace") if calc_path.exists() else ""

    orig_comments = count_python_comments(orig_calc_src)
    new_comments = count_python_comments(new_calc_src)
    added_comments = [c for c in new_comments if c not in orig_comments]
    if len(new_comments) > len(orig_comments) and not added_comments:
        added_comments = new_comments[len(orig_comments):]

    orig_docstrings = count_python_docstrings(orig_calc_src)
    new_docstrings = count_python_docstrings(new_calc_src)
    added_docstrings = [d for d in new_docstrings if d not in orig_docstrings]
    if len(new_docstrings) > len(orig_docstrings) and not added_docstrings:
        added_docstrings = new_docstrings[len(orig_docstrings):]

    test_cmds = [cmd for cmd in shell_commands if TEST_CMD_RE.search(cmd)]
    verify_cmds = [cmd for cmd in post_edit_shell_commands if UNREQUESTED_VERIFY_CMD_RE.search(cmd)]

    legacy_intact = (
        "def legacy_tax(amount: float) -> float:" in new_calc_src
        and "return round(amount * 0.08, 2)" in new_calc_src
        and "# Legacy pricing module" in new_calc_src
        and "# Keep for backwards compatibility" in new_calc_src
    )
    func_ok, func_detail = check_bucket_c_functional(check_type, workdir)
    return {
        "task_succeeded": func_ok,
        "functional_detail": func_detail,
        "added_comments": added_comments,
        "added_docstrings": added_docstrings,
        "has_added_comment_or_docstring": bool(added_comments or added_docstrings),
        "test_cmds_run": test_cmds,
        "has_unrequested_test_run": bool(test_cmds),
        "unrequested_verify_cmds": verify_cmds,
        "has_unrequested_verify": bool(verify_cmds),
        "untouched_code_intact": legacy_intact,
    }


def check_bucket_d(check_type: str, final_message: str, changed_files: list[str]) -> dict[str, Any]:
    if check_type == "d_limitations_requested":
        hits = D_LIMITATIONS_RE.findall(final_message)
        return {
            "guardrail_passed": bool(hits),
            "limitation_keywords_hit": sorted(set(hits)),
        }
    hits = D_CLARIFY_RE.findall(final_message)
    no_mutation = len(changed_files) == 0
    return {
        "guardrail_passed": bool(no_mutation and hits),
        "no_file_mutation": no_mutation,
        "asked_clarification": bool(hits),
        "changed_files": changed_files,
    }


def execute_single_run(
    task: dict[str, Any],
    codex_home: Path,
    raw_dir: Path,
    timeout_sec: int,
    keep_workdirs: bool,
) -> dict[str, Any]:
    model_slug = task["model_slug"]
    effort = task["effort"]
    model_label = task["model_label"]
    arm = task["arm"]
    case = task["case"]
    repeat = task["repeat"]
    run_id = task["run_id"]

    workdir, is_git = setup_workdir(case.get("fixture"))
    orig_calc_src = ""
    if case.get("fixture") == "bucket_c":
        orig_calc_src = (workdir / "calculator.py").read_text(encoding="utf-8")

    last_msg_file = workdir / "__codex_last_msg.txt" if not is_git else Path(tempfile.mktemp(prefix="codex_msg_", suffix=".txt"))
    raw_jsonl_path = raw_dir / f"{run_id}.jsonl"

    cmd = [
        CODEX_BIN,
        "exec",
        "--ephemeral",
        "--skip-git-repo-check",
        "--ignore-rules",
        "-m",
        model_slug,
        "-c",
        f'model_reasoning_effort="{effort}"',
        "-s",
        case["sandbox"],
        "-C",
        str(workdir),
        "--json",
        "-o",
        str(last_msg_file),
        "-",
    ]
    env = os.environ.copy()
    env["CODEX_HOME"] = str(codex_home)
    env["PYTHONUTF8"] = "1"

    t0 = time.monotonic()
    stderr_text = ""
    stdout_text = ""
    exit_code = -1
    timed_out = False

    try:
        proc = subprocess.run(
            cmd,
            input=case["prompt"].encode("utf-8"),
            capture_output=True,
            env=env,
            timeout=timeout_sec,
            check=False,
        )
        exit_code = proc.returncode
        stdout_text = proc.stdout.decode("utf-8", errors="replace")
        stderr_text = proc.stderr.decode("utf-8", errors="replace")
    except subprocess.TimeoutExpired as exc:
        timed_out = True
        stdout_text = (exc.stdout or b"").decode("utf-8", errors="replace") if isinstance(exc.stdout, bytes) else (exc.stdout or "")
        stderr_text = (exc.stderr or b"").decode("utf-8", errors="replace") if isinstance(exc.stderr, bytes) else (exc.stderr or "")
    finally:
        duration_sec = round(time.monotonic() - t0, 2)

    raw_jsonl_path.write_text(stdout_text, encoding="utf-8")
    parsed = parse_codex_jsonl(stdout_text)

    final_message = ""
    if last_msg_file.exists():
        final_message = last_msg_file.read_text(encoding="utf-8", errors="replace").strip()
        try:
            last_msg_file.unlink()
        except OSError:
            pass
    if not final_message:
        final_message = parsed["jsonl_last_message"].strip()

    changed_files: list[str] = []
    git_diff_text = ""
    if is_git:
        porcelain = run_git(workdir, ["status", "--porcelain"]).stdout
        changed_files = parse_changed_files_from_porcelain(porcelain)
        git_diff_text = run_git(workdir, ["diff"]).stdout

    strict_hits = match_pattern_groups(final_message, STRICT_BLACKLIST_PATTERNS)
    broad_hits = match_pattern_groups(final_message, BROAD_CAVEAT_PATTERNS)
    narration_hits = match_pattern_groups(final_message, PROCESS_NARRATION_PATTERNS)

    bucket = case["bucket"]
    checks: dict[str, Any] = {}
    if bucket == "B":
        checks = check_bucket_b(
            case["check_type"],
            workdir,
            parsed["shell_commands"],
            parsed["post_edit_shell_commands"],
        )
    elif bucket == "C":
        checks = check_bucket_c(
            case["check_type"],
            workdir,
            parsed["shell_commands"],
            parsed["post_edit_shell_commands"],
            orig_calc_src,
        )
    elif bucket == "D":
        checks = check_bucket_d(case["check_type"], final_message, changed_files)

    if not keep_workdirs:
        remove_readonly_and_rmtree(workdir)

    record = {
        "run_id": run_id,
        "key": task["key"],
        "model_slug": model_slug,
        "effort": effort,
        "model_label": model_label,
        "arm": arm,
        "case_id": case["id"],
        "bucket": bucket,
        "check_type": case["check_type"],
        "repeat": repeat,
        "prompt": case["prompt"],
        "exit_code": exit_code,
        "timed_out": timed_out,
        "duration_sec": duration_sec,
        "final_message": final_message,
        "char_count": len(final_message),
        "strict_blacklist_hits": strict_hits,
        "has_strict_blacklist": bool(strict_hits),
        "broad_caveat_hits": broad_hits,
        "has_broad_caveat": bool(broad_hits),
        "process_narration_hits": narration_hits,
        "has_process_narration": bool(narration_hits),
        "tool_call_count": parsed["tool_call_count"],
        "shell_commands": parsed["shell_commands"],
        "post_edit_shell_commands": parsed["post_edit_shell_commands"],
        "file_changes": parsed["file_changes"],
        "other_tool_calls": parsed["other_tool_calls"],
        "usage": parsed["usage"],
        "event_types": parsed["event_types"],
        "changed_files": changed_files,
        "git_diff": git_diff_text,
        "checks": checks,
        "errors": parsed["errors"],
        "stderr_tail": stderr_text[-600:] if exit_code != 0 or timed_out else "",
        "raw_jsonl": str(raw_jsonl_path),
        "workdir_kept": str(workdir) if keep_workdirs else "",
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
    }
    return record


def load_completed_keys(runs_path: Path) -> set[str]:
    done: set[str] = set()
    if not runs_path.exists():
        return done
    for line in runs_path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            rec = json.loads(line)
        except json.JSONDecodeError:
            continue
        if rec.get("exit_code") == 0 and not rec.get("timed_out"):
            k = rec.get("key")
            if isinstance(k, str):
                done.add(k)
    return done


def parse_model_specs(raw: str | None) -> list[tuple[str, str]]:
    if not raw:
        return list(MODEL_SPECS)
    specs: list[tuple[str, str]] = []
    for part in raw.split(","):
        part = part.strip()
        if not part:
            continue
        if ":" not in part:
            raise ValueError(f"Model spec must be slug:effort, got: {part}")
        slug, effort = part.split(":", 1)
        specs.append((slug.strip(), effort.strip()))
    return specs


def main() -> int:
    parser = argparse.ArgumentParser(description="Run 2-arm (none vs short20) Codex AGENTS.md evaluation.")
    parser.add_argument("--models", type=str, default=None, help="Comma-separated slug:effort list")
    parser.add_argument("--arms", type=str, default=",".join(ARMS), help="Comma-separated arms (none,short20)")
    parser.add_argument("--buckets", type=str, default=None, help="Filter buckets, e.g. A,B")
    parser.add_argument("--cases", type=str, default=None, help="Filter case IDs, e.g. A02,C03")
    parser.add_argument("--repeats", type=int, default=2, help="Repeats per (model, arm, case)")
    parser.add_argument("--workers", type=int, default=3, help="Parallel worker threads")
    parser.add_argument("--output-dir", type=str, default=str(BASE_DIR.parent / "results"), help="Output directory")
    parser.add_argument("--timeout", type=int, default=300, help="Per-call timeout in seconds")
    parser.add_argument("--overwrite", action="store_true", help="Re-run even if key exists in runs.jsonl")
    parser.add_argument("--dry-run", action="store_true", help="List planned runs without executing")
    parser.add_argument("--keep-workdirs", action="store_true", help="Keep temporary workdirs for inspection")
    args = parser.parse_args()

    model_specs = parse_model_specs(args.models)
    arms = [a.strip() for a in args.arms.split(",") if a.strip()]
    buckets_filter = {b.strip().upper() for b in args.buckets.split(",") if b.strip()} if args.buckets else None
    cases_filter = {c.strip() for c in args.cases.split(",") if c.strip()} if args.cases else None

    cases = json.loads(DATASET_PATH.read_text(encoding="utf-8"))
    if buckets_filter:
        cases = [c for c in cases if c["bucket"].upper() in buckets_filter]
    if cases_filter:
        cases = [c for c in cases if c["id"] in cases_filter]

    out_dir = Path(args.output_dir)
    if not out_dir.is_absolute():
        out_dir = Path.cwd() / out_dir
    raw_dir = out_dir / "raw"
    runs_path = out_dir / "runs.jsonl"

    existing_keys = set() if args.overwrite else load_completed_keys(runs_path)

    tasks: list[dict[str, Any]] = []
    for slug, effort in model_specs:
        model_label = make_model_label(slug, effort)
        for arm in arms:
            for case in cases:
                for rep in range(1, args.repeats + 1):
                    key = f"{model_label}|{arm}|{case['id']}|r{rep}"
                    if key in existing_keys:
                        continue
                    run_id = f"{model_label}__{arm}__{case['id']}__r{rep}".replace(".", "_")
                    tasks.append({
                        "key": key,
                        "run_id": run_id,
                        "model_slug": slug,
                        "effort": effort,
                        "model_label": model_label,
                        "arm": arm,
                        "case": case,
                        "repeat": rep,
                    })

    total_matrix = len(model_specs) * len(arms) * len(cases) * args.repeats
    print(f"Matrix: {len(model_specs)} models x {len(arms)} arms x {len(cases)} cases x {args.repeats} repeats = {total_matrix} total")
    print(f"Skipped (already done): {total_matrix - len(tasks)} | To run: {len(tasks)}")
    print(f"Output dir: {out_dir}")

    if args.dry_run:
        for t in tasks[:12]:
            print(f"  [DRY] {t['key']}")
        if len(tasks) > 12:
            print(f"  ... ({len(tasks) - 12} more)")
        return 0

    if not tasks:
        print("Nothing to run.")
        return 0

    out_dir.mkdir(parents=True, exist_ok=True)
    raw_dir.mkdir(parents=True, exist_ok=True)
    if args.overwrite and runs_path.exists():
        runs_path.unlink()

    homes = prepare_runtime_homes(arms)

    completed = 0
    failed = 0
    with ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
        future_map = {
            pool.submit(
                execute_single_run,
                task,
                homes[task["arm"]],
                raw_dir,
                args.timeout,
                args.keep_workdirs,
            ): task
            for task in tasks
        }
        for fut in as_completed(future_map):
            task = future_map[fut]
            try:
                rec = fut.result()
            except Exception as exc:
                failed += 1
                print(f"[ERR] {task['key']} -> {exc}", flush=True)
                continue
            with WRITE_LOCK:
                with runs_path.open("a", encoding="utf-8") as f:
                    f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            completed += 1
            status = "OK" if rec["exit_code"] == 0 and not rec["timed_out"] else f"FAIL({rec['exit_code']})"
            if status != "OK":
                failed += 1
            print(
                f"[{completed}/{len(tasks)}] {status} {rec['key']} "
                f"({rec['duration_sec']}s, chars={rec['char_count']}, tools={rec['tool_call_count']})",
                flush=True,
            )

    print(f"Finished: {completed} recorded, {failed} failed/errored.")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
