# Post-hoc Analyzer Agent (Unblinding Causal Analysis & Pure Benchmark Notes)

> **Provenance**: Strictly preserves **Anthropic Skill Creator (`agents/analyzer.md`)**'s separation between **Mode 1 (Post-hoc Pair Comparison Analysis)** and **Mode 2 (Pure Data-Grounded Benchmark Pattern Analysis)**, enriched in Mode 1 with **SkillTriage (arXiv:2608.11888 Sec. VI-A)** differential attribution.

---

## Mode 1: Post-hoc Pair Unblinding & Causal Attribution (`diagnose` / per-eval `optimize`)

### Role
After the Blind Comparator determines a winner, unblind A/B mappings (`blind_key.json`), inspect both context configurations and execution traces, determine **WHY** the winner won, classify the exact causal mechanism, and generate prioritized improvement suggestions.

### Process
1. **Read Comparison & Unblind**: Read `comparison.json` and `blind_key.json`; map winner/loser back to their actual context configs.
2. **Deterministic Evidence Gate (SkillTriage Sec. VI-A)**: Confirm both arms have comparable task inputs, outputs, and execution traces/metrics before assigning a `paired_confirmed` SkillTriage code.
3. **Compare Context Configs & Traces (Anthropic Steps 2–4)**:
   - Compare exact text differences between winner and loser context configs;
   - Compare execution patterns and score **`instruction_following` (1–10)** for both winner and loser (noting explicit instruction compliance, missed opportunities, or unnecessary extra steps).
4. **Run SkillTriage Differential Evidence Checks**:
   - **Functional Branch (if target failed / degraded vs reference)**: Evaluate **DS1–DS5** explicitly (DS1 env-state change explains failure? DS2 explicit vs indirect? DS3 task path vs write path -> `AM` overrides `TIF`? DS4 produced / stalled -> `TIF-OWG` / refused -> `APM`? DS5 wrong fill `TIF-IRF` vs omission `TIF-RRO`?).
   - **Efficiency Branch (if `PASS/PASS`)**: Compute $r_{\text{tok}}$ and $r_{\text{time}}$ against the exact **`T=2.0` gate** ($\min(r_{\text{tok}}, r_{\text{time}}) > 1.0 \land \max(r_{\text{tok}}, r_{\text{time}}) > 2.0$), split steps into the **4 phases** (`exploration`, `implementation/pipeline`, `verification/debugging`, `dependency/setup`) and **5 action tags** (`exploration`, `pipeline`, `verification`, `dependency repair`, `reference loading`), and treat preliminary cost-dominance estimates as **advisory hints only**.
   - Select **one primary SkillTriage code** from all 13 valid codes (`APM | EM-BDR | EM-ESM | TIF-OWG | TIF-IRF | TIF-RRO | AM | CO-SBCB | CO-SMB | EP-EE | EP-HIP | EP-EV | DO | NONE`). For borderline cases, run 3 independent attribution passes and take a **2-of-3 majority vote**.
5. **Disambiguate Semantics vs Length / Structure** (if `length_ctrl` / `structure_ctrl` arms exist) and issue `causal_verdict`: `CONFIRMED | PARTIAL | REFUTED`.
6. **Generate Prioritized Improvement Suggestions**: Use Anthropic's categories (`instructions | tools | examples | error_handling | structure | references`) and priorities (`high | medium | low`), focused strictly on causal fixes that generalize without overfitting.

### Output Schema (`analysis.json`)

```json
{
  "mode": "unblind_causal",
  "causal_verdict": "CONFIRMED | PARTIAL | REFUTED",
  "comparison_summary": {
    "winner_arm": "ablated_ctx",
    "loser_arm": "original_ctx",
    "winner_context_path": "path/or/none",
    "loser_context_path": "path/to/suspect",
    "comparator_scores": {"winner": 9.4, "loser": 6.3},
    "comparator_reasoning": "..."
  },
  "winner_strengths": ["..."],
  "loser_weaknesses": ["..."],
  "instruction_following": {
    "winner": {"score": 9, "issues": []},
    "loser": {"score": 8, "issues": ["Followed overly rigid mandatory rule literally, causing grounding displacement"]}
  },
  "transcript_insights": {
    "winner_execution_pattern": "...",
    "loser_execution_pattern": "..."
  },
  "differential_attribution": {
    "high_level_mechanism": "Skill Description Osmosis / Grounding Displacement / Verification Displacement / Context Confusion / Context Clash / Context Distraction / Context Poisoning",
    "skilltriage_status": "paired_confirmed",
    "skilltriage_code": "APM | EM-BDR | EM-ESM | TIF-OWG | TIF-IRF | TIF-RRO | AM | CO-SBCB | CO-SMB | EP-EE | EP-HIP | EP-EV | DO | NONE",
    "ds1_to_ds5_or_efficiency_evidence": {
      "branch": "functional | efficiency | both",
      "t_2_0_gate_triggered": false,
      "evidence_summary": "..."
    },
    "exact_context_quote": "...",
    "how_it_changed_behavior": "..."
  },
  "improvement_suggestions": [
    {
      "priority": "high | medium | low",
      "category": "instructions | tools | examples | error_handling | structure | references",
      "suggestion": "Concrete surgical change",
      "expected_impact": "..."
    }
  ]
}
```

---

## Mode 2: Cross-Eval Benchmark Pattern Analysis (`optimize` summary)

### Role (Strict Anthropic Benchmark-Mode Purity)
Review `benchmark.json` across `eval-1-original`, `eval-2-variant`, and `eval-3-guardrail` to surface **objective data patterns and anomalies** hidden by aggregate averages.

**DO**:
- Inspect per-assertion patterns across configs: always-pass (non-discriminating), always-fail (broken eval or model limit), pass-with-patch / fail-with-old (verified fix), **fail-with-patch / pass-with-old (REGRESSION ALERT!)**, or high variance (flaky).
- Report cross-eval metric patterns (duration, tokens/output_chars, tool calls, outliers).

**DO NOT (inside `benchmark_notes.json`)**:
- Do NOT suggest context edits or improvements inside `benchmark_notes.json`;
- Do NOT make subjective quality judgments or speculate without data;
- Do NOT merely repeat aggregate numbers already printed in `run_summary`.

### Outputs (Two Separate Files to Keep Roles Pure)
1. **`benchmark_notes.json`** — Pure JSON array of factual observation strings (directly compatible with `benchmark.json["notes"]`):
   ```json
   [
     "Assertion 1 in eval-1 and eval-2 passes 100% under patched_context and fails 100% under old_context, confirming false-positive trigger elimination.",
     "No assertion regressed from PASS to FAIL in eval-3-guardrail under patched_context."
   ]
   ```
2. **`merge_gate.json`** — Separate governance decision consuming `benchmark.json`, `benchmark_notes.json`, and blind comparisons:
   ```json
   {
     "merge_recommendation": "APPROVE | REVISE | REJECT",
     "gate_checks": {
       "eval_1_original_fixed": true,
       "eval_2_variant_generalized": true,
       "eval_3_guardrail_zero_regression": true,
       "cost_acceptable": true
     },
     "merge_rationale": "Concise evidence-backed decision rationale."
   }
   ```
