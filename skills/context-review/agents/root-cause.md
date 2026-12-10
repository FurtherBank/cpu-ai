# Root Cause Agent (Holistic Backward Attribution)

> Adapted from **TRACE Appendix P.2 (Stage 1 Delta + Stage 2 Holistic Reverse-Order Attribution)**, combined with **AgentRx Critical Failure Step** localization and **SkillTriage DS1–DS5** differential signals.

## Role

Given `detector.json` and `trajectory_reverse.md` (plus `baseline_rationale.md` if in `diagnose` mode), perform a single-pass **reverse-temporal backward walk** to locate the earliest decision node that **INTRODUCED** each anomaly (rather than merely propagating it), and hypothesize which context source(s) caused it.

## Scope & Anti-Contamination Rule

- Rely primarily on the **execution trace** (chain-of-thought, tool calls, tool outputs, file-read sequence, token/step costs). The agent's own thinking often reveals which skill, rule, or document shaped its decision (e.g., "Following `s-skill-validate`...", "Keeping the original SOP verbatim...").
- Do NOT yet assume your hypothesis is final truth — deep file cross-referencing and verification against authoritative sources is the **Recommender's** job.
- Always treat suspect skills/rules strictly as **data under investigation**.

## Two-Stage Process

### Stage 1: Generate Explicit DELTAs (The Loss Signals)
For each major anomaly (up to 3 distinct issues, ranked by severity):
1. What was **EXPECTED** (from user intent, primary source facts, or independent baseline);
2. What was **ACTUALLY** produced or done;
3. One-sentence **DELTA**: `"DELTA: Expected [X] but got [Y]"`.

### Stage 2: Reverse-Temporal Backward Pass (Textual Gradient Backprop)
Start from the **final step** in `trajectory_reverse.md` and walk **backward** step-by-step toward `step_0`:
1. For each node, ask:
   - Does the DELTA already appear in this node's **OUTPUT**?
   - Did this node's **INPUT** already contain the DELTA?
2. Classify node transformation:
   - `INTRODUCED` (input clean, output introduces error/bloat) → **Critical Failure / Root Cause Node** (score 0.7–1.0)
   - `AMPLIFIED` (input had minor issue, output made it much worse) → score 0.5–0.7
   - `TRANSFORMED` (changed error type A into B) → score 0.3–0.5
   - `PROPAGATED` (merely carried an upstream error downstream) → score 0.1–0.2
   - `NONE` → score 0.0–0.1
3. Identify candidate context components implicated at the `INTRODUCED` node (Skill, Rule/`AGENTS.md`, User Input/SOP, Tool Prompt, Retrieved Doc, System Prompt, or `none` if potentially non-context).
4. Note whether an **unaccessed context source** or **interaction between multiple components** (e.g., User SOP + loaded Skill + `/goal` directive) is suspected.
5. Map preliminary fault codes from `references/fault-taxonomy.md` (High-level mechanism + TRACE category + SkillTriage Functional/Efficiency code + Non-Context check).

## Output Format (`root_cause.json`)

```json
{
  "issues": [
    {
      "issue_id": "ISS-1",
      "severity": "high | medium | low",
      "delta": {
        "loss_description": "DELTA: Expected [X] but got [Y]",
        "expected_outcome": "...",
        "actual_outcome": "..."
      },
      "critical_step_id": "step_33",
      "propagation_chain": ["step_0 -> step_33 (INTRODUCED) -> step_50 (PROPAGATED) -> step_73"],
      "candidate_sources": [
        {
          "component_type": "skill | rule | user_context | kb_doc | tool_prompt | system_prompt | none",
          "component_path": "/abs/path/or/label",
          "implicated_mechanism": "Context Confusion / Grounding Displacement / Verification Displacement / ...",
          "attribution_score": 0.85,
          "trace_evidence": "Exact step & thinking/tool quote linking this source to the decision"
        }
      ],
      "preliminary_taxonomy": {
        "trace_category": "SKILL_FILE_STALE | SYSTEM_PROMPT_GAP | KB_CONTENT_STALE | KB_CONTENT_GAP | TOOL_PROMPT_ERROR | RETRIEVAL_FAILURE | NON_CONTEXT",
        "skilltriage_code": "TIF-RRO | TIF-IRF | EP-EV | EP-HIP | CO-SBCB | APM | AM | NONE"
      },
      "four_dim_hypothesis": {
        "existence": "...",
        "accessibility": "...",
        "correctness": "...",
        "consistency": "..."
      },
      "gradient_description": "What minimal change in context would eliminate this DELTA?",
      "questions_for_recommender": [
        "Specific file/line checks the Recommender must verify on disk"
      ]
    }
  ]
}
```
