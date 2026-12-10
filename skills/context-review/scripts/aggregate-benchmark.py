#!/usr/bin/env python3
"""
Aggregate individual run results into benchmark summary statistics.

Adapted from Anthropic Skill Creator's aggregate_benchmark.py with context-review fixes:
  - Explicit --baseline / --candidate CLI flags + semantic fallback so Delta is always
    computed as (candidate - baseline), preventing alphabetical sign inversion
    (e.g., old_context vs patched_context).
  - Supports 2, 3, or more context configurations (e.g., diagnose mode multi-arm runs)
    in both benchmark.json and benchmark.md.
  - Always reads timing.json independently for total_tokens (even when grading.json
    already includes total_duration_seconds) and transparently labels tokens_source.

Usage:
    python3 aggregate-benchmark.py <benchmark_dir> [--skill-name NAME] [--baseline CFG] [--candidate CFG]
"""

import argparse
import json
import math
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


BASELINE_HINTS = ("old", "original", "without_skill", "baseline", "control")
CANDIDATE_HINTS = ("patched", "new", "with_skill", "ablated", "fixed", "candidate")


def calculate_stats(values: list[float]) -> dict[str, float]:
    """Calculate mean, stddev, min, max for a list of values."""
    if not values:
        return {"mean": 0.0, "stddev": 0.0, "min": 0.0, "max": 0.0}

    n = len(values)
    mean = sum(values) / n
    if n > 1:
        variance = sum((x - mean) ** 2 for x in values) / (n - 1)
        stddev = math.sqrt(variance)
    else:
        stddev = 0.0

    return {
        "mean": round(mean, 4),
        "stddev": round(stddev, 4),
        "min": round(min(values), 4),
        "max": round(max(values), 4),
    }


def load_run_results(benchmark_dir: Path) -> dict[str, list[dict[str, Any]]]:
    """Load all run results from eval-*/<config>/run-*/grading.json."""
    runs_dir = benchmark_dir / "runs"
    if runs_dir.exists():
        search_dir = runs_dir
    elif list(benchmark_dir.glob("eval-*")):
        search_dir = benchmark_dir
    else:
        print(f"Error: No eval-* directories found in {benchmark_dir} or {benchmark_dir / 'runs'}", file=sys.stderr)
        return {}

    results: dict[str, list[dict[str, Any]]] = {}

    for eval_idx, eval_dir in enumerate(sorted(search_dir.glob("eval-*"))):
        metadata_path = eval_dir / "eval_metadata.json"
        eval_name = eval_dir.name
        if metadata_path.exists():
            try:
                meta = json.loads(metadata_path.read_text(encoding="utf-8"))
                eval_id = meta.get("eval_id", eval_idx + 1)
                eval_name = meta.get("eval_name", eval_dir.name)
            except (json.JSONDecodeError, OSError):
                eval_id = eval_idx + 1
        else:
            try:
                eval_id = int(eval_dir.name.split("-")[1])
            except (IndexError, ValueError):
                eval_id = eval_idx + 1

        for config_dir in sorted(eval_dir.iterdir()):
            if not config_dir.is_dir():
                continue
            if not list(config_dir.glob("run-*")):
                continue
            config = config_dir.name
            results.setdefault(config, [])

            for run_dir in sorted(config_dir.glob("run-*")):
                try:
                    run_number = int(run_dir.name.split("-")[1])
                except (IndexError, ValueError):
                    run_number = 1

                grading_file = run_dir / "grading.json"
                if not grading_file.exists():
                    print(f"Warning: grading.json not found in {run_dir}", file=sys.stderr)
                    continue

                try:
                    grading = json.loads(grading_file.read_text(encoding="utf-8"))
                except json.JSONDecodeError as e:
                    print(f"Warning: Invalid JSON in {grading_file}: {e}", file=sys.stderr)
                    continue

                summary = grading.get("summary", {})
                grading_timing = grading.get("timing", {}) or {}
                exec_metrics = grading.get("execution_metrics", {}) or {}

                # Always read sibling timing.json independently (fixes S-02 bug)
                timing_data: dict[str, Any] = {}
                timing_file = run_dir / "timing.json"
                if timing_file.exists():
                    try:
                        timing_data = json.loads(timing_file.read_text(encoding="utf-8"))
                    except (json.JSONDecodeError, OSError):
                        timing_data = {}

                time_seconds = float(
                    grading_timing.get("total_duration_seconds")
                    or timing_data.get("total_duration_seconds")
                    or 0.0
                )

                # Prefer real tokens from timing.json / grading.timing; fall back to output_chars proxy
                real_tokens = timing_data.get("total_tokens") or grading_timing.get("total_tokens") or 0
                if real_tokens:
                    tokens_val = int(real_tokens)
                    tokens_source = "total_tokens"
                elif exec_metrics.get("output_chars"):
                    tokens_val = int(exec_metrics["output_chars"])
                    tokens_source = "output_chars_proxy"
                else:
                    tokens_val = 0
                    tokens_source = "none"

                expectations = grading.get("expectations", [])
                for exp in expectations:
                    if "text" not in exp or "passed" not in exp:
                        print(f"Warning: expectation in {grading_file} missing required fields", file=sys.stderr)

                notes: list[str] = []
                user_notes = grading.get("user_notes_summary", {}) or {}
                notes.extend(user_notes.get("uncertainties", []) or [])
                notes.extend(user_notes.get("needs_review", []) or [])
                notes.extend(user_notes.get("workarounds", []) or [])

                results[config].append({
                    "eval_id": eval_id,
                    "eval_name": eval_name,
                    "run_number": run_number,
                    "pass_rate": float(summary.get("pass_rate", 0.0)),
                    "passed": int(summary.get("passed", 0)),
                    "failed": int(summary.get("failed", 0)),
                    "total": int(summary.get("total", 0)),
                    "time_seconds": time_seconds,
                    "tokens": tokens_val,
                    "tokens_source": tokens_source,
                    "tool_call_rate": float(exec_metrics.get("total_tool_calls", 0)),
                    "errors": int(exec_metrics.get("errors_encountered", 0)),
                    "expectations": expectations,
                    "notes": notes,
                })

    return results


def pick_baseline_and_candidate(
    configs: list[str], baseline_arg: str | None, candidate_arg: str | None
) -> tuple[str | None, str | None]:
    """Select (baseline, candidate) so delta = candidate - baseline is semantically positive for improvement."""
    if len(configs) < 2:
        return (configs[0] if configs else None, None)

    if baseline_arg and baseline_arg not in configs:
        print(f"Error: specified --baseline={baseline_arg} not in {configs}", file=sys.stderr)
        sys.exit(1)
    if candidate_arg and candidate_arg not in configs:
        print(f"Error: specified --candidate={candidate_arg} not in {configs}", file=sys.stderr)
        sys.exit(1)
    if baseline_arg and candidate_arg:
        return baseline_arg, candidate_arg

    def match_hint(cfg: str, hints: tuple[str, ...]) -> bool:
        low = cfg.lower()
        return any(h in low for h in hints)

    baseline = baseline_arg
    candidate = candidate_arg

    if not baseline:
        for c in configs:
            if match_hint(c, BASELINE_HINTS) and c != candidate:
                baseline = c
                break
    if not candidate:
        for c in configs:
            if match_hint(c, CANDIDATE_HINTS) and c != baseline:
                candidate = c
                break

    # Fallbacks if custom names don't match hints
    remaining = [c for c in configs if c not in (baseline, candidate)]
    if not baseline and remaining:
        baseline = remaining.pop(0)
    if not candidate and remaining:
        candidate = remaining.pop(0)

    return baseline, candidate


def aggregate_results(
    results: dict[str, list[dict[str, Any]]],
    baseline_arg: str | None = None,
    candidate_arg: str | None = None,
) -> dict[str, Any]:
    """Aggregate run results into summary statistics and (candidate - baseline) delta."""
    run_summary: dict[str, Any] = {}
    configs = list(results.keys())

    for config in configs:
        runs = results[config]
        if not runs:
            run_summary[config] = {
                "pass_rate": calculate_stats([]),
                "time_seconds": calculate_stats([]),
                "tokens": calculate_stats([]),
                "tokens_source": "none",
            }
            continue

        sources = sorted({r.get("tokens_source", "none") for r in runs})
        run_summary[config] = {
            "pass_rate": calculate_stats([r["pass_rate"] for r in runs]),
            "time_seconds": calculate_stats([r["time_seconds"] for r in runs]),
            "tokens": calculate_stats([r["tokens"] for r in runs]),
            "tokens_source": sources[0] if len(sources) == 1 else ",".join(sources),
        }

    baseline_cfg, candidate_cfg = pick_baseline_and_candidate(configs, baseline_arg, candidate_arg)
    if baseline_cfg and candidate_cfg:
        base_s = run_summary[baseline_cfg]
        cand_s = run_summary[candidate_cfg]
        delta_pass = cand_s["pass_rate"]["mean"] - base_s["pass_rate"]["mean"]
        delta_time = cand_s["time_seconds"]["mean"] - base_s["time_seconds"]["mean"]
        delta_tokens = cand_s["tokens"]["mean"] - base_s["tokens"]["mean"]
        run_summary["delta"] = {
            "definition": f"{candidate_cfg} - {baseline_cfg}",
            "baseline": baseline_cfg,
            "candidate": candidate_cfg,
            "pass_rate": f"{delta_pass:+.2f}",
            "time_seconds": f"{delta_time:+.1f}",
            "tokens": f"{delta_tokens:+.0f}",
        }
    else:
        run_summary["delta"] = {
            "definition": "n/a",
            "baseline": baseline_cfg,
            "candidate": candidate_cfg,
            "pass_rate": "+0.00",
            "time_seconds": "+0.0",
            "tokens": "+0",
        }

    return run_summary


def generate_benchmark(
    benchmark_dir: Path,
    skill_name: str = "",
    skill_path: str = "",
    baseline_arg: str | None = None,
    candidate_arg: str | None = None,
) -> dict[str, Any]:
    results = load_run_results(benchmark_dir)
    if not results:
        sys.exit(1)

    run_summary = aggregate_results(results, baseline_arg, candidate_arg)

    runs: list[dict[str, Any]] = []
    for config, config_runs in results.items():
        for r in config_runs:
            runs.append({
                "eval_id": r["eval_id"],
                "eval_name": r["eval_name"],
                "configuration": config,
                "run_number": r["run_number"],
                "result": {
                    "pass_rate": r["pass_rate"],
                    "passed": r["passed"],
                    "failed": r["failed"],
                    "total": r["total"],
                    "time_seconds": r["time_seconds"],
                    "tokens": r["tokens"],
                    "tokens_source": r["tokens_source"],
                    "tool_calls": r["tool_call_rate"],
                    "errors": r["errors"],
                },
                "expectations": r["expectations"],
                "notes": r["notes"],
            })

    eval_ids = sorted({r["eval_id"] for config_runs in results.values() for r in config_runs})
    configs = list(results.keys())
    runs_per_config = len(results[configs[0]]) // max(len(eval_ids), 1) if configs else 0

    return {
        "metadata": {
            "skill_name": skill_name or "<target-context>",
            "skill_path": skill_path or "<path/to/context>",
            "executor_model": "<model-name>",
            "analyzer_model": "<model-name>",
            "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "evals_run": eval_ids,
            "configurations": configs,
            "runs_per_eval_per_configuration": runs_per_config,
        },
        "runs": runs,
        "run_summary": run_summary,
        "notes": [],
    }


def generate_markdown(benchmark: dict[str, Any]) -> str:
    metadata = benchmark["metadata"]
    run_summary = benchmark["run_summary"]
    configs = [k for k in run_summary.keys() if k != "delta"]
    delta = run_summary.get("delta", {})

    # Order baseline before candidate if both exist
    b_cfg = delta.get("baseline")
    c_cfg = delta.get("candidate")
    ordered: list[str] = []
    if b_cfg in configs:
        ordered.append(b_cfg)
    if c_cfg in configs and c_cfg not in ordered:
        ordered.append(c_cfg)
    for k in configs:
        if k not in ordered:
            ordered.append(k)

    token_sources = {run_summary[c].get("tokens_source", "none") for c in ordered}
    token_label = "Tokens" if token_sources == {"total_tokens"} else f"Tokens ({'/'.join(sorted(token_sources))})"

    lines = [
        f"# Context Benchmark: {metadata['skill_name']}",
        "",
        f"**Date**: {metadata['timestamp']}  ",
        f"**Evals**: {', '.join(map(str, metadata['evals_run']))} | **Configs**: {', '.join(ordered)}  ",
        f"**Delta Definition**: `{delta.get('definition', 'n/a')}` (positive pass_rate = improvement)",
        "",
        "## Summary",
        "",
    ]

    headers = ["Metric"] + [c.replace("_", " ").title() for c in ordered] + ["Delta"]
    lines.append("| " + " | ".join(headers) + " |")
    lines.append("|" + "|".join(["--------"] * len(headers)) + "|")

    pr_cells = [
        f"{run_summary[c]['pass_rate']['mean'] * 100:.1f}% ± {run_summary[c]['pass_rate']['stddev'] * 100:.1f}%"
        for c in ordered
    ]
    lines.append(f"| Pass Rate | " + " | ".join(pr_cells) + f" | {delta.get('pass_rate', '—')} |")

    t_cells = [
        f"{run_summary[c]['time_seconds']['mean']:.1f}s ± {run_summary[c]['time_seconds']['stddev']:.1f}s"
        for c in ordered
    ]
    lines.append(f"| Time | " + " | ".join(t_cells) + f" | {delta.get('time_seconds', '—')}s |")

    tok_cells = [
        f"{run_summary[c]['tokens']['mean']:.0f} ± {run_summary[c]['tokens']['stddev']:.0f}"
        for c in ordered
    ]
    lines.append(f"| {token_label} | " + " | ".join(tok_cells) + f" | {delta.get('tokens', '—')} |")

    if benchmark.get("notes"):
        lines.extend(["", "## Notes", ""])
        for note in benchmark["notes"]:
            lines.append(f"- {note}")

    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description="Aggregate benchmark run results into summary statistics.")
    parser.add_argument("benchmark_dir", type=Path, help="Path to the benchmark directory")
    parser.add_argument("--skill-name", default="", help="Name of the target skill/context")
    parser.add_argument("--skill-path", default="", help="Path to the target skill/context")
    parser.add_argument("--baseline", default=None, help="Explicit baseline configuration name for delta = candidate - baseline")
    parser.add_argument("--candidate", default=None, help="Explicit candidate configuration name for delta = candidate - baseline")
    parser.add_argument("--output", "-o", type=Path, help="Output path for benchmark.json (default: <benchmark_dir>/benchmark.json)")
    args = parser.parse_args()

    if not args.benchmark_dir.exists():
        print(f"Error: Directory not found: {args.benchmark_dir}", file=sys.stderr)
        sys.exit(1)

    benchmark = generate_benchmark(
        args.benchmark_dir, args.skill_name, args.skill_path, args.baseline, args.candidate
    )

    output_json = args.output or (args.benchmark_dir / "benchmark.json")
    output_md = output_json.with_suffix(".md")
    output_json.write_text(json.dumps(benchmark, ensure_ascii=False, indent=2), encoding="utf-8")
    output_md.write_text(generate_markdown(benchmark), encoding="utf-8")

    print(f"Generated: {output_json}")
    print(f"Generated: {output_md}")
    rs = benchmark["run_summary"]
    delta = rs["delta"]
    print("\nSummary:")
    for cfg in benchmark["metadata"]["configurations"]:
        print(f"  {cfg}: {rs[cfg]['pass_rate']['mean'] * 100:.1f}% pass rate ({rs[cfg]['tokens_source']}={rs[cfg]['tokens']['mean']:.0f})")
    print(f"  Delta ({delta['definition']}): pass_rate={delta['pass_rate']}, tokens={delta['tokens']}")


if __name__ == "__main__":
    main()
