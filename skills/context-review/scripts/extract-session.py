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
  4. task_fact_sheet.md    - Clean Turn-0 task facts stripped of downstream corrections, reasoning & skills
                             (pass --include-followups ONLY for genuine incremental multi-turn requirements)
"""

import argparse
import json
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


def strip_timestamp_headers(text: str) -> str:
    """Remove repetitive Antigravity 'Created At:' / 'Completed At:' wrapper lines before previewing."""
    lines = [
        ln for ln in text.splitlines()
        if not ln.startswith("Created At:") and not ln.startswith("Completed At:")
    ]
    return "\n".join(lines).strip()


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
    """Scan up to the first 30 records to robustly identify session format."""
    for r in records[:30]:
        if "step_index" in r and "source" in r:
            return "antigravity"
        if "payload" in r and (r.get("type") in ("session_meta", "response_item", "event_msg") or "ordinal" in r):
            return "codex"
        if "sessionId" in r and (r.get("type") in ("user", "assistant", "queue-operation", "file-history-snapshot") or "message" in r):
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


def empty_inventory() -> dict[str, list[Any]]:
    return {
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


def is_real_tool_error(tool_name: str, out_text: str) -> bool:
    """Avoid false positives on read_file prose containing words like 'Error:' or 'FAILED'."""
    cleaned = strip_timestamp_headers(out_text)
    if not cleaned:
        return False
    if tool_name in ("run_command", "Bash", "shell_command", "exec_command"):
        if re.search(r"Command exited with code [1-9]|Exit code: [1-9]", cleaned):
            return True
    if tool_name in ("read_file", "Read"):
        return bool(re.match(r"^(Error:|File not found|ENOENT|Permission denied|Tool failed)", cleaned))
    return bool(re.match(r"^(Error:|Traceback \(most recent call last\)|Tool failed|Exception:)", cleaned))


def parse_antigravity(records: list[dict[str, Any]], source_path: Path, init_notes: list[str]) -> dict[str, Any]:
    nodes: list[dict[str, Any]] = []
    inventory = empty_inventory()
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
            interleaved_system_msgs: list[dict[str, Any]] = []

            # Consume following GENERIC records corresponding to tool_calls,
            # preserving any interleaved SYSTEM_MESSAGE records without breaking pairing.
            j = i + 1
            for tc in tool_calls:
                name = tc.get("name", "unknown")
                tool_counter[name] += 1
                raw_args = tc.get("args") or {}
                args = {k: strip_arg_quotes(v) for k, v in raw_args.items()}

                while j < len(records) and records[j].get("type") == "SYSTEM_MESSAGE":
                    sr = records[j]
                    sstep = sr.get("step_index", j)
                    interleaved_system_msgs.append({
                        "node_id": f"step_{sstep}",
                        "step_index": sstep,
                        "kind": "system_message",
                        "created_at": sr.get("created_at"),
                        "content": sr.get("content", ""),
                    })
                    j += 1

                out_text = ""
                out_step = None
                if j < len(records) and records[j].get("type") == "GENERIC":
                    out_text = records[j].get("content", "")
                    out_step = records[j].get("step_index")
                    j += 1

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
                    cid_m = re.search(r'"conversationId"\s*:\s*"([^"]+)"', out_text)
                    uri_m = re.search(r'"logAbsoluteUri"\s*:\s*"([^"]+)"', out_text)
                    inventory["subagents_invoked"].append({
                        "step_index": step,
                        "type": args.get("TypeName", ""),
                        "role": args.get("Role", ""),
                        "model": args.get("Model", "inherit"),
                        "conversation_id": cid_m.group(1) if cid_m else None,
                        "log_uri": uri_m.group(1) if uri_m else None,
                        "prompt_preview": args.get("Prompt", "")[:400],
                    })

                if is_real_tool_error(name, out_text):
                    inventory["tool_errors"].append({
                        "step_index": out_step or step,
                        "tool": name,
                        "preview": strip_timestamp_headers(out_text)[:400],
                    })

                paired_calls.append({
                    "name": name,
                    "args": args,
                    "output_step": out_step,
                    "output_preview": truncate(strip_timestamp_headers(out_text), 1000),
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
            nodes.extend(interleaved_system_msgs)
            i = j
            continue

        nodes.append({
            "node_id": f"step_{step}",
            "step_index": step,
            "kind": f"{source.lower()}_{rtype.lower()}".strip("_"),
            "created_at": r.get("created_at"),
            "content": truncate(r.get("content", ""), 1200),
        })
        i += 1

    duration_sec = round((timestamps[-1] - timestamps[0]).total_seconds(), 1) if len(timestamps) >= 2 else None
    missing_obs = list(init_notes) + [
        "Exact system prompt & full available-skills catalog text at runtime (not serialized inside transcript_full.jsonl; only tool-read files are observed).",
        "Exact historical git HEAD / disk snapshot of referenced files at conversation timestamp (check git log before assuming current disk files match runtime).",
        "Subagent internal transcripts unless separately extracted via their conversation_id / log_uri.",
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


def parse_claude_code(records: list[dict[str, Any]], source_path: Path, init_notes: list[str]) -> dict[str, Any]:
    """Structured parser for Claude Code ~/.claude/projects/*/*.jsonl logs."""
    nodes: list[dict[str, Any]] = []
    inventory = empty_inventory()
    tool_counter: Counter[str] = Counter()
    models_seen: list[str] = []
    user_turns: list[dict[str, Any]] = []
    timestamps: list[datetime] = []
    total_input = total_cache = total_output = 0

    for idx, r in enumerate(records):
        ts = parse_timestamp(r.get("timestamp"))
        if ts:
            timestamps.append(ts)
        rtype = r.get("type", "")
        msg = r.get("message") or {}

        if rtype == "user":
            content = msg.get("content", "")
            # Filter out tool_result-only records (Claude Code emits tool outputs with type="user")
            if isinstance(content, list):
                human_texts = [
                    item.get("text", "").strip()
                    for item in content
                    if isinstance(item, dict) and item.get("type") == "text" and item.get("text", "").strip()
                ]
                tool_results = [
                    item for item in content
                    if isinstance(item, dict) and item.get("type") == "tool_result"
                ]
                if tool_results:
                    for tr in tool_results:
                        tr_content = str(tr.get("content", ""))
                        if tr.get("is_error"):
                            inventory["tool_errors"].append({
                                "step_index": idx,
                                "tool": tr.get("tool_use_id", "tool_result"),
                                "preview": tr_content[:400],
                            })
                    if not human_texts:
                        nodes.append({
                            "node_id": f"step_{idx}",
                            "step_index": idx,
                            "kind": "tool_result",
                            "created_at": r.get("timestamp"),
                            "content": truncate("\n".join(str(tr.get("content", ""))[:400] for tr in tool_results), 1200),
                        })
                        continue
                text = "\n".join(human_texts)
            else:
                text = str(content).strip()

            if text:
                user_turns.append({"step_index": idx, "created_at": r.get("timestamp"), "request": text, "mentioned_paths": []})
                nodes.append({"node_id": f"step_{idx}", "step_index": idx, "kind": "user_input", "created_at": r.get("timestamp"), "content": text})

        elif rtype == "assistant":
            model = msg.get("model")
            if model and model not in models_seen:
                models_seen.append(model)
            usage = msg.get("usage") or {}
            in_tok = int(usage.get("input_tokens") or 0)
            cache_tok = int(usage.get("cache_read_input_tokens") or 0)
            out_tok = int(usage.get("output_tokens") or 0)
            total_input += in_tok
            total_cache += cache_tok
            total_output += out_tok

            content = msg.get("content", [])
            thinking_parts: list[str] = []
            text_parts: list[str] = []
            paired_calls: list[dict[str, Any]] = []

            if isinstance(content, list):
                for item in content:
                    if not isinstance(item, dict):
                        text_parts.append(str(item))
                        continue
                    itype = item.get("type")
                    if itype == "thinking":
                        thinking_parts.append(item.get("thinking", ""))
                    elif itype == "text":
                        text_parts.append(item.get("text", ""))
                    elif itype == "tool_use":
                        tname = item.get("name", "unknown")
                        targs = item.get("input") or {}
                        tool_counter[tname] += 1
                        fpath = targs.get("file_path") or targs.get("path") or ""
                        if tname in ("Read", "read_file") and fpath:
                            b = classify_path(fpath)
                            if fpath not in inventory[b]:
                                inventory[b].append(fpath)
                        elif tname in ("Write", "write_file") and fpath and fpath not in inventory["files_written"]:
                            inventory["files_written"].append(fpath)
                        elif tname in ("Edit", "MultiEdit", "edit_file") and fpath and fpath not in inventory["files_edited"]:
                            inventory["files_edited"].append(fpath)
                        elif tname == "Bash" and targs.get("command"):
                            inventory["commands_run"].append({"step_index": idx, "cmd": str(targs["command"])[:300]})
                        paired_calls.append({
                            "name": tname,
                            "args": targs if isinstance(targs, dict) else {"raw": str(targs)},
                            "output_step": None,
                            "output_preview": "",
                            "output_chars": 0,
                        })
            else:
                text_parts.append(str(content))

            nodes.append({
                "node_id": f"step_{idx}",
                "step_index": idx,
                "kind": "planner_tool_turn" if paired_calls else "assistant_response",
                "created_at": r.get("timestamp"),
                "model": model,
                "tokens": {"input": in_tok, "cache_read": cache_tok, "output": out_tok},
                "thinking": "\n".join(thinking_parts),
                "content": "\n".join(text_parts),
                "tool_calls": paired_calls,
            })

    duration_sec = round((timestamps[-1] - timestamps[0]).total_seconds(), 1) if len(timestamps) >= 2 else None
    missing_obs = list(init_notes) + [
        "Claude Code system prompt, loaded CLAUDE.md hierarchy, and exact historical disk file snapshots are not fully serialized in session jsonl.",
    ]
    return {
        "meta": {
            "client": "claude_code",
            "source_path": str(source_path),
            "models": models_seen,
            "total_records": len(records),
            "total_nodes": len(nodes),
            "user_turn_count": len(user_turns),
            "duration_seconds": duration_sec,
            "tokens": {"input": total_input, "cache_read": total_cache, "output": total_output, "total": total_input + total_cache + total_output},
            "tool_call_counts": dict(tool_counter.most_common()),
            "total_tool_calls": sum(tool_counter.values()),
        },
        "user_turns": user_turns,
        "context_inventory": inventory,
        "missing_observability": missing_obs,
        "nodes": nodes,
    }


def extract_codex_text(content: Any) -> str:
    if isinstance(content, str):
        return content.strip()
    if isinstance(content, list):
        parts = []
        for item in content:
            if isinstance(item, dict):
                t = item.get("text") or item.get("input_text") or item.get("output_text") or ""
                if t:
                    parts.append(str(t))
            else:
                parts.append(str(item))
        return "\n".join(parts).strip()
    return str(content).strip()


def is_codex_injected_wrapper(text: str) -> bool:
    stripped = text.lstrip()
    return stripped.startswith(("<environment_context>", "<AGENTS.md>", "<INSTRUCTIONS>", "# AGENTS.md instructions", "<permissions instructions>"))


def parse_codex(records: list[dict[str, Any]], source_path: Path, init_notes: list[str]) -> dict[str, Any]:
    """Structured parser for Codex ~/.codex/sessions/*/*.jsonl rollout logs."""
    nodes: list[dict[str, Any]] = []
    inventory = empty_inventory()
    tool_counter: Counter[str] = Counter()
    models_seen: list[str] = []
    user_turns: list[dict[str, Any]] = []
    timestamps: list[datetime] = []
    total_input = total_cache = total_output = 0

    for idx, r in enumerate(records):
        ts = parse_timestamp(r.get("timestamp"))
        if ts:
            timestamps.append(ts)
        rtype = r.get("type", "")
        payload = r.get("payload") or {}
        if not isinstance(payload, dict):
            continue

        if rtype == "session_meta" and payload.get("model"):
            if payload["model"] not in models_seen:
                models_seen.append(payload["model"])
        elif rtype == "event_msg" and payload.get("type") == "token_count":
            info = (payload.get("info") or {}).get("total_token_usage") or {}
            if info:
                total_input = max(total_input, int(info.get("input_tokens") or 0))
                total_cache = max(total_cache, int(info.get("cached_input_tokens") or 0))
                total_output = max(total_output, int(info.get("output_tokens") or 0))
        elif rtype == "response_item":
            ptype = payload.get("type", "")
            role = payload.get("role", "")
            if ptype == "message":
                text = extract_codex_text(payload.get("content", ""))
                if not text:
                    continue
                if role == "user":
                    if is_codex_injected_wrapper(text):
                        nodes.append({"node_id": f"step_{idx}", "step_index": idx, "kind": "system_context_injection", "created_at": r.get("timestamp"), "content": truncate(text, 800)})
                    else:
                        user_turns.append({"step_index": idx, "created_at": r.get("timestamp"), "request": text, "mentioned_paths": []})
                        nodes.append({"node_id": f"step_{idx}", "step_index": idx, "kind": "user_input", "created_at": r.get("timestamp"), "content": text})
                elif role == "assistant":
                    nodes.append({"node_id": f"step_{idx}", "step_index": idx, "kind": "assistant_response", "created_at": r.get("timestamp"), "content": text, "thinking": "", "tool_calls": []})
            elif ptype in ("function_call", "custom_tool_call"):
                tname = payload.get("name", ptype)
                tool_counter[tname] += 1
                raw_args = payload.get("arguments") or payload.get("input") or "{}"
                try:
                    targs = json.loads(raw_args) if isinstance(raw_args, str) else raw_args
                except Exception:
                    targs = {"raw": str(raw_args)[:300]}
                if isinstance(targs, dict) and targs.get("cmd"):
                    inventory["commands_run"].append({"step_index": idx, "cmd": str(targs["cmd"])[:300]})
                nodes.append({
                    "node_id": f"step_{idx}",
                    "step_index": idx,
                    "kind": "planner_tool_turn",
                    "created_at": r.get("timestamp"),
                    "thinking": "",
                    "content": "",
                    "tool_calls": [{"name": tname, "args": targs if isinstance(targs, dict) else {"raw": str(targs)}, "output_step": None, "output_preview": "", "output_chars": 0}],
                })
            elif ptype in ("function_call_output", "custom_tool_call_output"):
                out_str = str(payload.get("output", ""))
                if re.search(r"Exit code: [1-9]|Process exited with code [1-9]", out_str):
                    inventory["tool_errors"].append({"step_index": idx, "tool": ptype, "preview": out_str[:400]})
                nodes.append({"node_id": f"step_{idx}", "step_index": idx, "kind": "tool_result", "created_at": r.get("timestamp"), "content": truncate(out_str, 1000)})

    duration_sec = round((timestamps[-1] - timestamps[0]).total_seconds(), 1) if len(timestamps) >= 2 else None
    missing_obs = list(init_notes) + [
        "Codex rollout parser captures message/function_call items; exact historical disk file snapshots and unlogged prompt assembly details remain unobserved.",
    ]
    return {
        "meta": {
            "client": "codex",
            "source_path": str(source_path),
            "models": models_seen,
            "total_records": len(records),
            "total_nodes": len(nodes),
            "user_turn_count": len(user_turns),
            "duration_seconds": duration_sec,
            "tokens": {"input": total_input, "cache_read": total_cache, "output": total_output, "total": total_input + total_cache + total_output},
            "tool_call_counts": dict(tool_counter.most_common()),
            "total_tool_calls": sum(tool_counter.values()),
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
        *[f"  - step_{s['step_index']} `{s['type']}` ({s['role']}, model={s['model']}, id={s.get('conversation_id')}): {s['prompt_preview'][:180].replace(chr(10), ' ')}" for s in inv["subagents_invoked"]],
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
                focus = args.get("Path") or args.get("file_path") or args.get("CommandLine") or args.get("command") or args.get("Role") or args.get("focus") or str(args)[:200]
                lines.append(f"- **Action**: `{tc['name']}` -> `{str(focus)[:240]}` (output {tc['output_chars']} chars)")
        if n.get("content"):
            limit = 1600 if n["kind"] in ("user_input", "assistant_response", "system_message") else 600
            lines.append(f"- **Output / Message**:\n```text\n{truncate(n['content'], limit)}\n```")
        lines.append("")
    return "\n".join(lines)


def render_task_fact_sheet(bundle: dict[str, Any], include_followups: bool = False) -> str:
    first_user = bundle["user_turns"][0] if bundle["user_turns"] else None
    lines = [
        "# Clean Task Fact Sheet (Isolated Input for Baseline Solver)",
        "",
        "> WARNING: This file intentionally strips the original agent's thinking, tool history, loaded skills, final outputs, and subsequent post-failure user corrections.",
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

    if include_followups and len(bundle["user_turns"]) > 1:
        lines.append("")
        lines.append("## Subsequent User Turns (Explicitly Included via --include-followups)")
        for ut in bundle["user_turns"][1:]:
            lines.append(f"### step_{ut['step_index']}")
            lines.append("```text")
            lines.append(ut["request"])
            lines.append("```")
    elif len(bundle["user_turns"]) > 1:
        lines.append("")
        lines.append(f"> Note: {len(bundle['user_turns']) - 1} subsequent user turn(s) were intentionally omitted to prevent leaking post-failure corrections into the isolated Baseline Solver. Re-run with `--include-followups` only if those turns contain primary incremental requirements.")

    lines.append("")
    lines.append("## Known Missing Runtime Context")
    for m in bundle["missing_observability"]:
        lines.append(f"- {m}")
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description="Extract and normalize an agent session for context-review.")
    parser.add_argument("--conversation-id", help="Antigravity conversation UUID")
    parser.add_argument("--path", help="Direct path to a session .jsonl file (Antigravity / Codex / Claude Code)")
    parser.add_argument("--out-dir", required=True, help="Directory to write reconstructed session artifacts")
    parser.add_argument("--include-followups", action="store_true", help="Include subsequent user turns in task_fact_sheet.md (default: omitted to prevent leaking corrections)")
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

    if not records:
        sys.exit(f"Error: no valid JSONL records found in {source_path}")

    client = detect_client(records)
    if client == "antigravity":
        bundle = parse_antigravity(records, source_path, init_notes)
    elif client == "claude_code":
        bundle = parse_claude_code(records, source_path, init_notes)
    elif client == "codex":
        bundle = parse_codex(records, source_path, init_notes)
    else:
        sys.exit(f"Error: unrecognized session format in {source_path} (supported: antigravity, claude_code, codex)")

    out_dir = Path(args.out_dir).expanduser().resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    (out_dir / "session_bundle.json").write_text(json.dumps(bundle, ensure_ascii=False, indent=2), encoding="utf-8")
    (out_dir / "trajectory_forward.md").write_text(render_forward_md(bundle), encoding="utf-8")
    (out_dir / "trajectory_reverse.md").write_text(render_reverse_md(bundle), encoding="utf-8")
    (out_dir / "task_fact_sheet.md").write_text(render_task_fact_sheet(bundle, include_followups=args.include_followups), encoding="utf-8")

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
        "subagents_count": len(inv["subagents_invoked"]),
        "tool_errors": len(inv["tool_errors"]),
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
