#!/usr/bin/env python3
"""
extract-session.py - Historical session & context observability reconstructor for context-review.

Supports:
  - Antigravity transcripts (~/.gemini/antigravity/brain/<id>/.system_generated/logs/transcript_full.jsonl or transcript.jsonl)
  - Codex rollout jsonl (~/.codex/sessions/...)
  - Claude Code session jsonl (~/.claude/projects/...)

Produces 4 files in --out-dir:
  1. session_bundle.json   - Structured metadata, token/step metrics, context inventory, missing observability list
  2. trajectory_forward.md - Forward chronological trace (for Detector, Grader, human review)
  3. trajectory_reverse.md - Reverse temporal order trace (for TRACE P.2.2 Holistic Root Cause backward pass)
  4. task_fact_sheet.md    - Clean task facts stripped of downstream agent reasoning/skills (for Baseline Solver)
"""

import argparse
import json
import os
import re
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Any


def parse_timestamp(ts: str | None) -> datetime | None:
    if not ts:
        return None
    try:
        return datetime.fromisoformat(ts.replace("Z", "+00:00"))
    except ValueError:
        return None


def strip_arg_quotes(val: Any) -> str:
    if val is None:
        return ""
    s = str(val)
    if len(s) >= 2 and s[0] == '"' and s[-1] == '"':
        try:
            return json.loads(s)
        except Exception:
            return s[1:-1]
    return s


def truncate(text: str, limit: int = 1200) -> str:
    if len(text) <= limit:
        return text
    half = limit // 2
    return text[:half] + f"\n... [truncated {len(text) - limit} chars] ...\n" + text[-half:]


def resolve_input_path(conversation_id: str | None, path: str | None) -> tuple[Path, list[str]]:
    notes: list[str] = []
    if path:
        p = Path(path).expanduser().resolve()
        if not p.exists():
            sys.exit(f"Error: session file not found: {p}")
        return p, notes

    if not conversation_id:
        sys.exit("Error: provide either --conversation-id or --path")

    base = Path.home() / ".gemini" / "antigravity" / "brain" / conversation_id / ".system_generated" / "logs"
    full_path = base / "transcript_full.jsonl"
    compact_path = base / "transcript.jsonl"
    if full_path.exists():
        return full_path, notes
    if compact_path.exists():
        notes.append("transcript_full.jsonl not found; fell back to compact transcript.jsonl (some fields truncated).")
        return compact_path, notes
    sys.exit(f"Error: no transcript found for conversation_id={conversation_id} under {base}")


def detect_client(records: list[dict[str, Any]]) -> str:
    if not records:
        return "unknown"
    first = records[0]
    if "step_index" in first and "source" in first:
        return "antigravity"
    if "ordinal" in first and "payload" in first:
        return "codex"
    if "sessionId" in first and ("message" in first or "operation" in first):
        return "claude_code"
    return "unknown"


def extract_user_request_parts(raw_content: str) -> tuple[str, list[str]]:
    req_match = re.search(r"<USER_REQUEST>\s*(.*?)\s*</USER_REQUEST>", raw_content, flags=re.S)
    user_req = req_match.group(1).strip() if req_match else raw_content.strip()

    mentioned_paths: list[str] = []
    meta_match = re.search(r"<ADDITIONAL_METADATA>(.*?)</ADDITIONAL_METADATA>", raw_content, flags=re.S)
    if meta_match:
        meta = meta_match.group(1)
        for m in re.finditer(r"(/[^\s\n\"'<>]+)", meta):
            p = m.group(1).rstrip(".,;:)")
            if p not in mentioned_paths:
                mentioned_paths.append(p)
    return user_req, mentioned_paths


def classify_path(p: str) -> str:
    low = p.lower()
    if "skill.md" in low or "/skills/" in low:
        return "skills_read"
    if "agents.md" in low or "claude.md" in low or ".cursor/rules" in low or ".mdc" in low:
        return "rules_read"
    if "/subjects/" in low or "/chats/" in low or "核心上下文" in p:
        return "subject_docs_read"
    return "other_files_read"


def parse_antigravity(records: list[dict[str, Any]], source_path: Path, init_notes: list[str]) -> dict[str, Any]:
    nodes: list[dict[str, Any]] = []
    inventory: dict[str, list[Any]] = {
        "skills_read": [],
        "rules_read": [],
        "subject_docs_read": [],
        "other_files_read": [],
        "files_written": [],
        "files_edited": [],
        "commands_run": [],
        "subagents_invoked": [],
        "tool_errors": [],
        "compaction_events": [],
    }

    tool_counter: Counter[str] = Counter()
    models_seen: list[str] = []
    total_input = 0
    total_cache = 0
    total_output = 0
    user_turns: list[dict[str, Any]] = []
    truncated_steps: list[int] = []
    timestamps: list[datetime] = []

    i = 0
    while i < len(records):
        r = records[i]
        step = r.get("step_index", i)
        ts = parse_timestamp(r.get("created_at"))
        if ts:
            timestamps.append(ts)
        if r.get("truncated_fields"):
            truncated_steps.append(step)

        rtype = r.get("type", "")
        source = r.get("source", "")

        if rtype == "USER_INPUT":
            raw = r.get("content", "")
            req, paths = extract_user_request_parts(raw)
            user_turns.append({
                "step_index": step,
                "created_at": r.get("created_at"),
                "request": req,
                "mentioned_paths": paths,
            })
            nodes.append({
                "node_id": f"step_{step}",
                "step_index": step,
                "kind": "user_input",
                "created_at": r.get("created_at"),
                "content": req,
                "mentioned_paths": paths,
            })
            i += 1
            continue

        if rtype == "SYSTEM_MESSAGE":
            content = r.get("content", "")
            if "compact" in content.lower() or "summariz" in content.lower():
                inventory["compaction_events"].append({"step_index": step, "preview": content[:300]})
            nodes.append({
                "node_id": f"step_{step}",
                "step_index": step,
                "kind": "system_message",
                "created_at": r.get("created_at"),
                "content": content,
            })
            i += 1
            continue

        if rtype == "PLANNER_RESPONSE":
            model = r.get("model")
            if model and model not in models_seen:
                models_seen.append(model)
            total_input += int(r.get("input_tokens") or 0)
            total_cache += int(r.get("cache_read_tokens") or 0)
            total_output += int(r.get("output_tokens") or 0)

            tool_calls = r.get("tool_calls") or []
            paired_calls: list[dict[str, Any]] = []

            # Consume following GENERIC records corresponding to tool_calls
            j = i + 1
            for tc in tool_calls:
                name = tc.get("name", "unknown")
                tool_counter[name] += 1
                raw_args = tc.get("args") or {}
                args = {k: strip_arg_quotes(v) for k, v in raw_args.items()}

                out_text = ""
                out_step = None
                if j < len(records) and records[j].get("type") == "GENERIC":
                    out_text = records[j].get("content", "")
                    out_step = records[j].get("step_index")
                    j += 1

                # Track context inventory
                if name == "read_file":
                    p = args.get("Path", "")
                    if p:
                        bucket = classify_path(p)
                        if p not in inventory[bucket]:
                            inventory[bucket].append(p)
                elif name == "write_file":
                    p = args.get("Path", "")
                    if p and p not in inventory["files_written"]:
                        inventory["files_written"].append(p)
                elif name == "edit_file":
                    p = args.get("Path", "")
                    if p and p not in inventory["files_edited"]:
                        inventory["files_edited"].append(p)
                elif name == "run_command":
                    cmd = args.get("CommandLine", "")
                    if cmd:
                        inventory["commands_run"].append({"step_index": step, "cmd": cmd[:300]})
                elif name == "invoke_subagent":
                    inventory["subagents_invoked"].append({
                        "step_index": step,
                        "type": args.get("TypeName", ""),
                        "role": args.get("Role", ""),
                        "model": args.get("Model", "inherit"),
                        "prompt_preview": args.get("Prompt", "")[:400],
                    })

                if re.search(r"Command exited with code [1-9]|Error:|Traceback|FAILED", out_text):
                    inventory["tool_errors"].append({
                        "step_index": out_step or step,
                        "tool": name,
                        "preview": out_text[:400],
                    })

                paired_calls.append({
                    "name": name,
                    "args": args,
                    "output_step": out_step,
                    "output_preview": truncate(out_text, 1000),
                    "output_chars": len(out_text),
                })

            nodes.append({
                "node_id": f"step_{step}",
                "step_index": step,
                "kind": "planner_tool_turn" if paired_calls else "assistant_response",
                "created_at": r.get("created_at"),
                "model": model,
                "tokens": {
                    "input": int(r.get("input_tokens") or 0),
                    "cache_read": int(r.get("cache_read_tokens") or 0),
                    "output": int(r.get("output_tokens") or 0),
                },
                "thinking": r.get("thinking", ""),
                "content": r.get("content", ""),
                "tool_calls": paired_calls,
            })
            i = j
            continue

        # Fallback for orphan GENERIC or other record types
        nodes.append({
            "node_id": f"step_{step}",
            "step_index": step,
            "kind": f"{source.lower()}_{rtype.lower()}".strip("_"),
            "created_at": r.get("created_at"),
            "content": truncate(r.get("content", ""), 1200),
        })
        i += 1

    duration_sec = None
    if len(timestamps) >= 2:
        duration_sec = round((timestamps[-1] - timestamps[0]).total_seconds(), 1)

    missing_obs = list(init_notes) + [
        "Exact system prompt & full available-skills catalog text at runtime (not serialized inside transcript_full.jsonl; only tool-read files are observed).",
        "Exact historical git HEAD / disk snapshot of referenced files at conversation timestamp (current disk files may have been edited later; check git log before assuming file content matches runtime).",
        "Subagent internal transcripts unless separately extracted via their conversation IDs.",
    ]
    if truncated_steps:
        missing_obs.append(f"Some steps had truncated_fields in source log: {truncated_steps[:15]}")

    return {
        "meta": {
            "client": "antigravity",
            "source_path": str(source_path),
            "models": models_seen,
            "total_records": len(records),
            "total_nodes": len(nodes),
            "user_turn_count": len(user_turns),
            "duration_seconds": duration_sec,
            "tokens": {
                "input": total_input,
                "cache_read": total_cache,
                "output": total_output,
                "total": total_input + total_cache + total_output,
            },
            "tool_call_counts": dict(tool_counter.most_common()),
            "total_tool_calls": sum(tool_counter.values()),
        },
        "user_turns": user_turns,
        "context_inventory": inventory,
        "missing_observability": missing_obs,
        "nodes": nodes,
    }


def parse_generic_jsonl(records: list[dict[str, Any]], client: str, source_path: Path, init_notes: list[str]) -> dict[str, Any]:
    """Generic parser for Codex / Claude Code jsonl logs."""
    nodes: list[dict[str, Any]] = []
    user_turns: list[dict[str, Any]] = []
    inventory: dict[str, list[Any]] = {
        "skills_read": [],
        "rules_read": [],
        "subject_docs_read": [],
        "other_files_read": [],
        "files_written": [],
        "files_edited": [],
        "commands_run": [],
        "subagents_invoked": [],
        "tool_errors": [],
        "compaction_events": [],
    }
    for idx, r in enumerate(records):
        ts = r.get("timestamp")
        if client == "claude_code":
            rtype = r.get("type", "")
            msg = r.get("message") or {}
            content = msg.get("content", "")
            if isinstance(content, list):
                text_parts = []
                for item in content:
                    if isinstance(item, dict):
                        if item.get("type") == "text":
                            text_parts.append(item.get("text", ""))
                        elif item.get("type") == "tool_use":
                            text_parts.append(f"[tool_use: {item.get('name')} {str(item.get('input'))[:200]}]")
                        elif item.get("type") == "tool_result":
                            text_parts.append(f"[tool_result: {str(item.get('content'))[:200]}]")
                    else:
                        text_parts.append(str(item))
                content_str = "\n".join(text_parts)
            else:
                content_str = str(content)
            if rtype == "user" and content_str.strip():
                user_turns.append({"step_index": idx, "created_at": ts, "request": content_str, "mentioned_paths": []})
                nodes.append({"node_id": f"step_{idx}", "step_index": idx, "kind": "user_input", "created_at": ts, "content": content_str})
            elif rtype == "assistant" and content_str.strip():
                nodes.append({"node_id": f"step_{idx}", "step_index": idx, "kind": "assistant_response", "created_at": ts, "content": content_str, "thinking": "", "tool_calls": []})
        elif client == "codex":
            rtype = r.get("type", "")
            payload = r.get("payload") or {}
            ptype = payload.get("type", "")
            if rtype == "response_item":
                role = payload.get("role", ptype)
                text = json.dumps(payload.get("content", payload), ensure_ascii=False)
                if role == "user":
                    user_turns.append({"step_index": idx, "created_at": ts, "request": text, "mentioned_paths": []})
                    nodes.append({"node_id": f"step_{idx}", "step_index": idx, "kind": "user_input", "created_at": ts, "content": text})
                else:
                    nodes.append({"node_id": f"step_{idx}", "step_index": idx, "kind": f"codex_{role}", "created_at": ts, "content": truncate(text, 1200), "thinking": "", "tool_calls": []})

    missing_obs = list(init_notes) + [
        f"Generic {client} parser used: system prompt, hidden tool schemas, and exact historical file versions are not reconstructed.",
    ]
    return {
        "meta": {
            "client": client,
            "source_path": str(source_path),
            "models": [],
            "total_records": len(records),
            "total_nodes": len(nodes),
            "user_turn_count": len(user_turns),
            "duration_seconds": None,
            "tokens": {"input": 0, "cache_read": 0, "output": 0, "total": 0},
            "tool_call_counts": {},
            "total_tool_calls": 0,
        },
        "user_turns": user_turns,
        "context_inventory": inventory,
        "missing_observability": missing_obs,
        "nodes": nodes,
    }


def render_forward_md(bundle: dict[str, Any]) -> str:
    meta = bundle["meta"]
    inv = bundle["context_inventory"]
    lines = [
        "# Session Trajectory (Forward Chronological Order)",
        "",
        "## Metadata",
        f"- **Client**: `{meta['client']}`",
        f"- **Source**: `{meta['source_path']}`",
        f"- **Models**: `{', '.join(meta['models']) or 'unknown'}`",
        f"- **Nodes / User Turns / Tool Calls**: {meta['total_nodes']} / {meta['user_turn_count']} / {meta['total_tool_calls']}",
        f"- **Duration (s)**: {meta['duration_seconds']}",
        f"- **Tokens**: input={meta['tokens']['input']}, cache_read={meta['tokens']['cache_read']}, output={meta['tokens']['output']}, total={meta['tokens']['total']}",
        f"- **Tool Breakdown**: `{json.dumps(meta['tool_call_counts'], ensure_ascii=False)}`",
        "",
        "## Observed Context Inventory",
        f"- **Skills Read ({len(inv['skills_read'])})**:",
        *[f"  - `{p}`" for p in inv["skills_read"]],
        f"- **Rules / AGENTS Read ({len(inv['rules_read'])})**:",
        *[f"  - `{p}`" for p in inv["rules_read"]],
        f"- **Subject / Chat Docs Read ({len(inv['subject_docs_read'])})**:",
        *[f"  - `{p}`" for p in inv["subject_docs_read"]],
        f"- **Other Files Read ({len(inv['other_files_read'])})**:",
        *[f"  - `{p}`" for p in inv["other_files_read"]],
        f"- **Files Written ({len(inv['files_written'])})**:",
        *[f"  - `{p}`" for p in inv["files_written"]],
        f"- **Files Edited ({len(inv['files_edited'])})**:",
        *[f"  - `{p}`" for p in inv["files_edited"]],
        f"- **Subagents Invoked ({len(inv['subagents_invoked'])})**:",
        *[f"  - step_{s['step_index']} `{s['type']}` ({s['role']}, model={s['model']}): {s['prompt_preview'][:180].replace(chr(10), ' ')}" for s in inv["subagents_invoked"]],
        f"- **Tool Errors ({len(inv['tool_errors'])})**:",
        *[f"  - step_{e['step_index']} `{e['tool']}`: {e['preview'][:200].replace(chr(10), ' ')}" for e in inv["tool_errors"]],
        "",
        "## Missing Observability (DO NOT FABRICATE)",
        *[f"- {m}" for m in bundle["missing_observability"]],
        "",
        "## Chronological Execution Steps",
        "",
    ]

    for n in bundle["nodes"]:
        lines.append(f"### [{n['node_id']}] `{n['kind']}` ({n.get('created_at') or ''})")
        if n.get("tokens"):
            t = n["tokens"]
            lines.append(f"- Tokens: in={t['input']}, cache={t['cache_read']}, out={t['output']}")
        if n.get("thinking"):
            lines.append(f"- **Thinking**:\n> {truncate(n['thinking'], 1400).replace(chr(10), chr(10) + '> ')}")
        if n.get("content"):
            limit = 4000 if n["kind"] in ("user_input", "assistant_response", "system_message") else 1200
            lines.append(f"- **Content**:\n```text\n{truncate(n['content'], limit)}\n```")
        if n.get("tool_calls"):
            lines.append("- **Tool Calls**:")
            for tc in n["tool_calls"]:
                arg_summary = json.dumps(tc["args"], ensure_ascii=False)
                if len(arg_summary) > 360:
                    arg_summary = arg_summary[:360] + "...}"
                lines.append(f"  - `{tc['name']}` args={arg_summary} (out_chars={tc['output_chars']})")
                if tc["output_preview"]:
                    preview_one = tc["output_preview"][:300].replace("\n", " ")
                    lines.append(f"    - Output preview: `{preview_one}`")
        lines.append("")
    return "\n".join(lines)


def render_reverse_md(bundle: dict[str, Any]) -> str:
    lines = [
        "# Session Trajectory (REVERSE Temporal Order — for TRACE Backward Attribution)",
        "",
        "> Listed from the final step BACKWARD to the initial user query.",
        "> Walk backward to find the EARLIEST node whose output introduces the DELTA while its input did not.",
        "",
    ]
    for n in reversed(bundle["nodes"]):
        lines.append(f"## [{n['node_id']}] `{n['kind']}` ({n.get('created_at') or ''})")
        if n.get("thinking"):
            lines.append(f"- **Reasoning / Source Citations**: {truncate(n['thinking'], 1000).replace(chr(10), ' ')}")
        if n.get("tool_calls"):
            for tc in n["tool_calls"]:
                args = tc["args"]
                focus = args.get("Path") or args.get("CommandLine") or args.get("Role") or args.get("focus") or str(args)[:200]
                lines.append(f"- **Action**: `{tc['name']}` -> `{str(focus)[:240]}` (output {tc['output_chars']} chars)")
        if n.get("content"):
            limit = 1600 if n["kind"] in ("user_input", "assistant_response", "system_message") else 600
            lines.append(f"- **Output / Message**:\n```text\n{truncate(n['content'], limit)}\n```")
        lines.append("")
    return "\n".join(lines)


def render_task_fact_sheet(bundle: dict[str, Any]) -> str:
    first_user = bundle["user_turns"][0] if bundle["user_turns"] else None
    lines = [
        "# Clean Task Fact Sheet (Isolated Input for Baseline Solver)",
        "",
        "> WARNING: This file intentionally strips the original agent's thinking, tool history, loaded skills, and final outputs.",
        "> Use ONLY these primary task facts to derive an independent baseline solution or judgment.",
        "",
        "## Original User Request (Turn 0)",
        "",
    ]
    if first_user:
        lines.append("```text")
        lines.append(first_user["request"])
        lines.append("```")
        lines.append("")
        lines.append("## Explicitly Referenced Task Material Paths")
        if first_user["mentioned_paths"]:
            for p in first_user["mentioned_paths"]:
                lines.append(f"- `{p}`")
        else:
            lines.append("- (None explicitly listed in metadata)")
    else:
        lines.append("(No user turn found)")

    if len(bundle["user_turns"]) > 1:
        lines.append("")
        lines.append("## Subsequent User Turns (Follow-ups / Corrections)")
        for ut in bundle["user_turns"][1:]:
            lines.append(f"- **step_{ut['step_index']}**: {ut['request'][:400]}")

    lines.append("")
    lines.append("## Known Missing Runtime Context")
    for m in bundle["missing_observability"]:
        lines.append(f"- {m}")
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description="Extract and normalize an agent session for context-review.")
    parser.add_argument("--conversation-id", help="Antigravity conversation UUID")
    parser.add_argument("--path", help="Direct path to a session .jsonl file")
    parser.add_argument("--out-dir", required=True, help="Directory to write reconstructed session artifacts")
    args = parser.parse_args()

    source_path, init_notes = resolve_input_path(args.conversation_id, args.path)
    records: list[dict[str, Any]] = []
    with open(source_path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                records.append(json.loads(line))
            except json.JSONDecodeError:
                continue

    client = detect_client(records)
    if client == "antigravity":
        bundle = parse_antigravity(records, source_path, init_notes)
    else:
        bundle = parse_generic_jsonl(records, client, source_path, init_notes)

    out_dir = Path(args.out_dir).expanduser().resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    (out_dir / "session_bundle.json").write_text(json.dumps(bundle, ensure_ascii=False, indent=2), encoding="utf-8")
    (out_dir / "trajectory_forward.md").write_text(render_forward_md(bundle), encoding="utf-8")
    (out_dir / "trajectory_reverse.md").write_text(render_reverse_md(bundle), encoding="utf-8")
    (out_dir / "task_fact_sheet.md").write_text(render_task_fact_sheet(bundle), encoding="utf-8")

    meta = bundle["meta"]
    inv = bundle["context_inventory"]
    print(json.dumps({
        "status": "ok",
        "client": meta["client"],
        "out_dir": str(out_dir),
        "total_nodes": meta["total_nodes"],
        "user_turns": meta["user_turn_count"],
        "total_tool_calls": meta["total_tool_calls"],
        "total_tokens": meta["tokens"]["total"],
        "duration_seconds": meta["duration_seconds"],
        "skills_read": inv["skills_read"],
        "rules_read": inv["rules_read"],
        "files_written": inv["files_written"],
        "files_edited": inv["files_edited"],
        "tool_errors": len(inv["tool_errors"]),
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
