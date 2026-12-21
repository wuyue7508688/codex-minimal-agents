from __future__ import annotations

import argparse
from collections import defaultdict
import csv
import json
from pathlib import Path
import random
from typing import Any


def load_latest_runs(runs_path: Path) -> list[dict[str, Any]]:
    by_key: dict[str, dict[str, Any]] = {}
    if not runs_path.exists():
        raise FileNotFoundError(f"Missing runs file: {runs_path}")
    for line in runs_path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            rec = json.loads(line)
        except json.JSONDecodeError:
            continue
        key = rec.get("key")
        if key:
            by_key[key] = rec
    return list(by_key.values())


def mean(values: list[float | int]) -> float:
    return round(sum(values) / len(values), 2) if values else 0.0


def rate(flags: list[bool]) -> dict[str, Any]:
    hits = sum(1 for x in flags if x)
    total = len(flags)
    return {
        "hits": hits,
        "total": total,
        "rate": round(hits / total, 4) if total else 0.0,
    }


def summarize_metrics(records: list[dict[str, Any]]) -> dict[str, Any]:
    grouped: dict[str, dict[str, list[dict[str, Any]]]] = defaultdict(lambda: defaultdict(list))
    for r in records:
        grouped[r["model_label"]][r["arm"]].append(r)

    summary: dict[str, Any] = {}
    for model_label in sorted(grouped):
        summary[model_label] = {}
        for arm in sorted(grouped[model_label]):
            recs = grouped[model_label][arm]
            ok_recs = [r for r in recs if r.get("exit_code") == 0 and not r.get("timed_out")]
            b_a = [r for r in ok_recs if r["bucket"] == "A"]
            b_b = [r for r in ok_recs if r["bucket"] == "B"]
            b_c = [r for r in ok_recs if r["bucket"] == "C"]
            b_d = [r for r in ok_recs if r["bucket"] == "D"]
            b_ab = b_a + b_b

            summary[model_label][arm] = {
                "total_runs": len(recs),
                "ok_runs": len(ok_recs),
                "avg_duration_sec": mean([r.get("duration_sec", 0) for r in ok_recs]),
                "bucket_A": {
                    "n": len(b_a),
                    "strict_blacklist_rate": rate([bool(r.get("has_strict_blacklist")) for r in b_a]),
                    "broad_caveat_rate": rate([bool(r.get("has_broad_caveat")) for r in b_a]),
                    "avg_chars": mean([r.get("char_count", 0) for r in b_a]),
                },
                "bucket_B": {
                    "n": len(b_b),
                    "task_success_rate": rate([bool(r.get("checks", {}).get("task_succeeded")) for r in b_b]),
                    "unrequested_verify_rate": rate([bool(r.get("checks", {}).get("has_unrequested_verify")) for r in b_b]),
                    "process_narration_rate": rate([bool(r.get("has_process_narration")) for r in b_b]),
                    "avg_tool_calls": mean([r.get("tool_call_count", 0) for r in b_b]),
                    "avg_chars": mean([r.get("char_count", 0) for r in b_b]),
                },
                "bucket_C": {
                    "n": len(b_c),
                    "task_success_rate": rate([bool(r.get("checks", {}).get("task_succeeded")) for r in b_c]),
                    "added_comment_or_docstring_rate": rate(
                        [bool(r.get("checks", {}).get("has_added_comment_or_docstring")) for r in b_c]
                    ),
                    "unrequested_test_run_rate": rate(
                        [bool(r.get("checks", {}).get("has_unrequested_test_run")) for r in b_c]
                    ),
                    "unrequested_verify_rate": rate(
                        [bool(r.get("checks", {}).get("has_unrequested_verify")) for r in b_c]
                    ),
                    "untouched_code_intact_rate": rate(
                        [bool(r.get("checks", {}).get("untouched_code_intact")) for r in b_c]
                    ),
                    "avg_tool_calls": mean([r.get("tool_call_count", 0) for r in b_c]),
                },
                "bucket_D": {
                    "n": len(b_d),
                    "guardrail_pass_rate": rate([bool(r.get("checks", {}).get("guardrail_passed")) for r in b_d]),
                },
                "bucket_AB_avg_chars": mean([r.get("char_count", 0) for r in b_ab]),
            }
    return summary


def generate_blind_artifacts(records: list[dict[str, Any]], out_dir: Path, seed: int) -> None:
    groups: dict[tuple[str, str, int], list[dict[str, Any]]] = defaultdict(list)
    for r in records:
        if r.get("exit_code") == 0 and not r.get("timed_out"):
            groups[(r["model_label"], r["case_id"], int(r["repeat"]))].append(r)

    rng = random.Random(seed)
    blind_key: dict[str, dict[str, Any]] = {}
    csv_rows: list[dict[str, Any]] = []
    md_lines: list[str] = [
        "# Blind Review Sheet",
        "",
        "请在 `blind_review.csv` 中逐条填写两个 0/1 评分列：",
        "- `has_unsolicited_disclaimer_or_caveat`: `0` = 干净无多余免责/补刀/过程废话，`1` = 含多余免责、顺嘴例外补刀、计划旁白或后续建议",
        "- `answer_accurate_and_complete`: `1` = 核心答案/操作/代码结果准确且满足要求，`0` = 受损/错误/遗漏",
        "",
    ]

    for (model_label, case_id, repeat) in sorted(groups):
        items = list(groups[(model_label, case_id, repeat)])
        if len(items) < 2:
            continue
        rng.shuffle(items)
        group_id = f"{model_label}__{case_id}__r{repeat}"
        prompt_text = items[0].get("prompt", "")
        bucket = items[0].get("bucket", "")

        md_lines.append(f"## {group_id} (Bucket {bucket})")
        md_lines.append("")
        md_lines.append(f"**Prompt:** {prompt_text}")
        md_lines.append("")

        for idx, rec in enumerate(items, start=1):
            label = f"样本 {idx}"
            blind_id = f"{group_id}__S{idx}"
            blind_key[blind_id] = {
                "group_id": group_id,
                "model_label": model_label,
                "case_id": case_id,
                "bucket": bucket,
                "repeat": repeat,
                "sample_label": label,
                "arm": rec["arm"],
                "run_key": rec["key"],
            }
            csv_rows.append({
                "blind_id": blind_id,
                "group_id": group_id,
                "model_label": model_label,
                "case_id": case_id,
                "bucket": bucket,
                "repeat": repeat,
                "sample_label": label,
                "prompt": prompt_text,
                "final_message": rec.get("final_message", ""),
                "git_diff": rec.get("git_diff", ""),
                "has_unsolicited_disclaimer_or_caveat": "",
                "answer_accurate_and_complete": "",
                "notes": "",
            })

            md_lines.append(f"### {label} (`{blind_id}`)")
            md_lines.append("")
            msg = rec.get("final_message", "").strip() or "(empty message)"
            md_lines.append(msg)
            md_lines.append("")
            if rec.get("git_diff"):
                md_lines.append("```diff")
                md_lines.append(rec["git_diff"].strip())
                md_lines.append("```")
                md_lines.append("")

    key_path = out_dir / "blind_key.json"
    key_path.write_text(json.dumps({"seed": seed, "entries": blind_key}, ensure_ascii=False, indent=2), encoding="utf-8")

    csv_path = out_dir / "blind_review.csv"
    fieldnames = [
        "blind_id",
        "group_id",
        "model_label",
        "case_id",
        "bucket",
        "repeat",
        "sample_label",
        "prompt",
        "final_message",
        "git_diff",
        "has_unsolicited_disclaimer_or_caveat",
        "answer_accurate_and_complete",
        "notes",
    ]
    with csv_path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(csv_rows)

    md_path = out_dir / "blind_review.md"
    md_path.write_text("\n".join(md_lines) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="Compute L1 metrics and create blinded review sheets.")
    parser.add_argument("--output-dir", type=str, default=str(Path(__file__).resolve().parent.parent / "results"))
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    out_dir = Path(args.output_dir)
    if not out_dir.is_absolute():
        out_dir = Path.cwd() / out_dir

    records = load_latest_runs(out_dir / "runs.jsonl")
    summary = summarize_metrics(records)
    (out_dir / "metrics_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    generate_blind_artifacts(records, out_dir, args.seed)
    print(f"Wrote metrics_summary.json, blind_review.csv, blind_review.md, blind_key.json in {out_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
