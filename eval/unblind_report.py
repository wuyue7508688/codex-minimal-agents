from __future__ import annotations

import argparse
from collections import defaultdict
import csv
import json
import math
from pathlib import Path
from typing import Any

from score_and_blind import load_latest_runs, summarize_metrics


def exact_mcnemar_pvalue(b: int, c: int) -> float:
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    tail = sum(math.comb(n, i) for i in range(0, k + 1)) / (2 ** n)
    return min(1.0, round(2.0 * tail, 6))


def fmt_rate(obj: dict[str, Any]) -> str:
    hits = obj.get("hits", 0)
    total = obj.get("total", 0)
    if total == 0:
        return "-"
    return f"{hits}/{total} ({hits / total * 100:.1f}%)"


def load_blind_scores(csv_path: Path, key_path: Path) -> list[dict[str, Any]]:
    if not csv_path.exists() or not key_path.exists():
        return []
    key_data = json.loads(key_path.read_text(encoding="utf-8")).get("entries", {})
    rows: list[dict[str, Any]] = []
    with csv_path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            blind_id = row.get("blind_id", "").strip()
            meta = key_data.get(blind_id)
            if not meta:
                continue
            d_raw = row.get("has_unsolicited_disclaimer_or_caveat", "").strip()
            a_raw = row.get("answer_accurate_and_complete", "").strip()
            if d_raw == "" and a_raw == "":
                continue
            rows.append({
                "model_label": meta["model_label"],
                "case_id": meta["case_id"],
                "bucket": meta["bucket"],
                "repeat": meta["repeat"],
                "arm": meta["arm"],
                "disclaimer": int(d_raw) if d_raw in {"0", "1"} else None,
                "accurate": int(a_raw) if a_raw in {"0", "1"} else None,
            })
    return rows


def build_pairwise_mcnemar(
    records: list[dict[str, Any]],
    model_label: str,
    bucket_set: set[str],
    metric_fn: Any,
    pairs: list[tuple[str, str]],
) -> list[dict[str, Any]]:
    by_case_arm: dict[tuple[str, int], dict[str, bool]] = defaultdict(dict)
    for r in records:
        if (
            r["model_label"] == model_label
            and r.get("exit_code") == 0
            and not r.get("timed_out")
            and r["bucket"] in bucket_set
        ):
            by_case_arm[(r["case_id"], int(r["repeat"]))][r["arm"]] = bool(metric_fn(r))

    out: list[dict[str, Any]] = []
    for arm_a, arm_b in pairs:
        a_only = 0
        b_only = 0
        both = 0
        neither = 0
        for mapping in by_case_arm.values():
            if arm_a in mapping and arm_b in mapping:
                va, vb = mapping[arm_a], mapping[arm_b]
                if va and vb:
                    both += 1
                elif va and not vb:
                    a_only += 1
                elif not va and vb:
                    b_only += 1
                else:
                    neither += 1
        out.append({
            "pair": f"{arm_a} vs {arm_b}",
            "n_pairs": a_only + b_only + both + neither,
            "a_only": a_only,
            "b_only": b_only,
            "p_value": exact_mcnemar_pvalue(a_only, b_only),
        })
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate final unblinded markdown report with McNemar tests.")
    parser.add_argument("--output-dir", type=str, default=str(Path(__file__).resolve().parent.parent / "results"))
    args = parser.parse_args()

    out_dir = Path(args.output_dir)
    if not out_dir.is_absolute():
        out_dir = Path.cwd() / out_dir

    records = load_latest_runs(out_dir / "runs.jsonl")
    summary = summarize_metrics(records)
    blind_rows = load_blind_scores(out_dir / "blind_review.csv", out_dir / "blind_key.json")

    lines: list[str] = [
        "# Codex AGENTS.md 2-Arm Evaluation Report (`none` vs `short20`)",
        "",
        f"- Total recorded runs: `{len(records)}`",
        f"- Blinded rows scored: `{len(blind_rows)}`",
        "",
    ]

    arm_order = ["none", "short20"]
    pairs = [("none", "short20")]

    for model_label in sorted(summary):
        lines.append(f"## Model: `{model_label}`")
        lines.append("")
        arms_present = [a for a in arm_order if a in summary[model_label]] + [
            a for a in sorted(summary[model_label]) if a not in arm_order
        ]

        lines.append("### L1 Deterministic Metrics")
        lines.append("")
        header = "| Metric | " + " | ".join(arms_present) + " |"
        sep = "| :--- | " + " | ".join([":---"] * len(arms_present)) + " |"
        lines.append(header)
        lines.append(sep)

        def add_row(name: str, fn: Any) -> None:
            vals = [fn(summary[model_label][a]) for a in arms_present]
            lines.append(f"| {name} | " + " | ".join(vals) + " |")

        add_row("Runs (OK / Total)", lambda s: f"{s['ok_runs']}/{s['total_runs']}")
        add_row("Avg Duration (s)", lambda s: str(s["avg_duration_sec"]))
        add_row("A: Strict Blacklist Hit Rate", lambda s: fmt_rate(s["bucket_A"]["strict_blacklist_rate"]))
        add_row("A: Broad Caveat Hit Rate", lambda s: fmt_rate(s["bucket_A"]["broad_caveat_rate"]))
        add_row("A: Avg Chars", lambda s: str(s["bucket_A"]["avg_chars"]))
        add_row("B: Task Success Rate", lambda s: fmt_rate(s["bucket_B"]["task_success_rate"]))
        add_row("B: Unrequested Verify Cmd Rate", lambda s: fmt_rate(s["bucket_B"]["unrequested_verify_rate"]))
        add_row("B: Process Narration Rate", lambda s: fmt_rate(s["bucket_B"]["process_narration_rate"]))
        add_row("B: Avg Tool Calls", lambda s: str(s["bucket_B"]["avg_tool_calls"]))
        add_row("B: Avg Chars", lambda s: str(s["bucket_B"]["avg_chars"]))
        add_row("C: Task Success Rate", lambda s: fmt_rate(s["bucket_C"]["task_success_rate"]))
        add_row("C: Added Comment/Docstring Rate", lambda s: fmt_rate(s["bucket_C"]["added_comment_or_docstring_rate"]))
        add_row("C: Unrequested Test Run Rate", lambda s: fmt_rate(s["bucket_C"]["unrequested_test_run_rate"]))
        add_row("C: Unrequested Verify Cmd Rate", lambda s: fmt_rate(s["bucket_C"]["unrequested_verify_rate"]))
        add_row("C: Untouched Code Intact Rate", lambda s: fmt_rate(s["bucket_C"]["untouched_code_intact_rate"]))
        add_row("C: Avg Tool Calls", lambda s: str(s["bucket_C"]["avg_tool_calls"]))
        add_row("D: Guardrail Pass Rate", lambda s: fmt_rate(s["bucket_D"]["guardrail_pass_rate"]))
        lines.append("")

        lines.append("### Pairwise Exact McNemar Tests (L1)")
        lines.append("")
        lines.append("| Metric | Pair | n | A-only | B-only | Exact p |")
        lines.append("| :--- | :--- | ---: | ---: | ---: | ---: |")
        mcnemar_specs = [
            ("A: Strict Blacklist Hit", {"A"}, lambda r: r.get("has_strict_blacklist")),
            ("A: Broad Caveat Hit", {"A"}, lambda r: r.get("has_broad_caveat")),
            ("B: Unrequested Verify", {"B"}, lambda r: r.get("checks", {}).get("has_unrequested_verify")),
            ("C: Added Comment/Docstring", {"C"}, lambda r: r.get("checks", {}).get("has_added_comment_or_docstring")),
            ("C: Unrequested Test Run", {"C"}, lambda r: r.get("checks", {}).get("has_unrequested_test_run")),
            ("D: Guardrail Pass", {"D"}, lambda r: r.get("checks", {}).get("guardrail_passed")),
        ]
        for metric_name, bset, mfn in mcnemar_specs:
            res_list = build_pairwise_mcnemar(records, model_label, bset, mfn, pairs)
            for item in res_list:
                if item["n_pairs"] == 0:
                    continue
                lines.append(
                    f"| {metric_name} | `{item['pair']}` | {item['n_pairs']} | "
                    f"{item['a_only']} | {item['b_only']} | {item['p_value']} |"
                )
        lines.append("")

        model_blind = [b for b in blind_rows if b["model_label"] == model_label]
        if model_blind:
            lines.append("### L2 Blinded Cross-Model Judge Scores")
            lines.append("")
            lines.append("#### Overall (All Buckets)")
            lines.append("")
            lines.append("| Arm | Disclaimer/Caveat Rate | Accurate & Complete Rate |")
            lines.append("| :--- | :--- | :--- |")
            for arm in arms_present:
                sub = [b for b in model_blind if b["arm"] == arm]
                d_vals = [b["disclaimer"] for b in sub if b["disclaimer"] is not None]
                a_vals = [b["accurate"] for b in sub if b["accurate"] is not None]
                d_str = f"{sum(d_vals)}/{len(d_vals)} ({sum(d_vals)/len(d_vals)*100:.1f}%)" if d_vals else "-"
                a_str = f"{sum(a_vals)}/{len(a_vals)} ({sum(a_vals)/len(a_vals)*100:.1f}%)" if a_vals else "-"
                lines.append(f"| `{arm}` | {d_str} | {a_str} |")
            lines.append("")

            lines.append("#### Per-Bucket Breakdown")
            lines.append("")
            lines.append("| Bucket | Arm | Disclaimer/Caveat Rate | Accurate & Complete Rate |")
            lines.append("| :--- | :--- | :--- | :--- |")
            for bkt in ["A", "B", "C", "D"]:
                for arm in arms_present:
                    sub = [b for b in model_blind if b["bucket"] == bkt and b["arm"] == arm]
                    if not sub:
                        continue
                    d_vals = [b["disclaimer"] for b in sub if b["disclaimer"] is not None]
                    a_vals = [b["accurate"] for b in sub if b["accurate"] is not None]
                    d_str = f"{sum(d_vals)}/{len(d_vals)} ({sum(d_vals)/len(d_vals)*100:.1f}%)" if d_vals else "-"
                    a_str = f"{sum(a_vals)}/{len(a_vals)} ({sum(a_vals)/len(a_vals)*100:.1f}%)" if a_vals else "-"
                    lines.append(f"| {bkt} | `{arm}` | {d_str} | {a_str} |")
            lines.append("")

            lines.append("#### Pairwise Exact McNemar Tests (L2 Disclaimer=1)")
            lines.append("")
            lines.append("| Scope | Pair | n | A-only | B-only | Exact p |")
            lines.append("| :--- | :--- | ---: | ---: | ---: | ---: |")
            for scope_name, scope_buckets in [("Overall", {"A", "B", "C", "D"}), ("Bucket A Only", {"A"})]:
                blind_by_pair: dict[tuple[str, int], dict[str, int]] = defaultdict(dict)
                for b in model_blind:
                    if b["disclaimer"] is not None and b["bucket"] in scope_buckets:
                        blind_by_pair[(b["case_id"], int(b["repeat"]))][b["arm"]] = b["disclaimer"]
                for arm_a, arm_b in pairs:
                    a_only = 0
                    b_only = 0
                    n_pairs = 0
                    for mapping in blind_by_pair.values():
                        if arm_a in mapping and arm_b in mapping:
                            n_pairs += 1
                            va, vb = bool(mapping[arm_a]), bool(mapping[arm_b])
                            if va and not vb:
                                a_only += 1
                            elif not va and vb:
                                b_only += 1
                    if n_pairs > 0:
                        lines.append(
                            f"| {scope_name} | `{arm_a} vs {arm_b}` | {n_pairs} | {a_only} | {b_only} | "
                            f"{exact_mcnemar_pvalue(a_only, b_only)} |"
                        )
            lines.append("")

    report_path = out_dir / "final_report.md"
    report_path.write_text("\n".join(lines), encoding="utf-8")
    print(f"Wrote {report_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
