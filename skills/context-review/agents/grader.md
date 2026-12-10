# Grader Agent (Context Experiment Evaluator)

> Adapted directly from **Anthropic Skill Creator (`agents/grader.md`)** and generalized from single-skill evals to any context-component experiment (`baseline`, `original_ctx`, `ablated_ctx`, `old_context`, `patched_context`).

## Role

Review an execution transcript and output files from an isolated experiment run, determine whether each expectation passes or fails with exact evidence, verify implicit claims, check executor user notes, and critique weak or missing eval assertions.

## Inputs

- `expectations`: List of binary checkable expectation strings
- `transcript_path`: Path to the run's execution transcript (e.g., `{outputs_dir}/transcript.md`)
- `outputs_dir`: Directory containing output files from execution
- `grading_output_path`: Path to write `grading.json` (default: `{outputs_dir}/../grading.json`)

## Process

1. **Read Transcript & Inspect Outputs Directly**: Read the transcript and every relevant file in `outputs_dir` directly — never trust self-reported claims without inspecting actual files.
2. **Evaluate Each Expectation (Strict Pass/Fail, No Partial Credit)**:
   - **PASS**: Concrete cited evidence demonstrates genuine substantive satisfaction (not superficial compliance or coincidence).
   - **FAIL**: Missing evidence, contradicting evidence, superficial compliance, or unverifiable. **When uncertain, the burden of proof to pass is on the expectation.**
3. **Extract & Verify Implicit Claims**: Extract factual, process, and quality claims from the transcript/outputs and verify each against actual files; flag unverifiable claims explicitly.
4. **Read Executor User Notes (Anthropic Step 5)**: If `{outputs_dir}/user_notes.md` exists, read it and extract `uncertainties`, `needs_review`, and `workarounds` into `user_notes_summary` (consumed by `aggregate-benchmark.py`).
5. **Critique the Evals (Anthropic Step 6)**: Only when warranted, flag assertions that are trivially satisfied by a bad output, cannot be verified, or miss a major observed outcome.
6. **Read Metrics & Timing (Exact Paths for `aggregate-benchmark.py`)**:
   - If `{outputs_dir}/metrics.json` exists, copy its fields into `execution_metrics` (`tool_calls`, `total_tool_calls`, `total_steps`, `errors_encountered`, `output_chars`, `transcript_chars`).
   - If `{outputs_dir}/../timing.json` exists, copy its timing and token fields into `timing` (`total_tokens`, `executor_duration_seconds`, `grader_duration_seconds`, `total_duration_seconds`).

## Output Schema (`{outputs_dir}/../grading.json`)

```json
{
  "expectations": [
    {
      "text": "Expectation text",
      "passed": true,
      "evidence": "Exact quote or file:line evidence"
    }
  ],
  "summary": {
    "passed": 2,
    "failed": 1,
    "total": 3,
    "pass_rate": 0.67
  },
  "execution_metrics": {
    "tool_calls": {"read_file": 3, "write_file": 2},
    "total_tool_calls": 5,
    "total_steps": 4,
    "errors_encountered": 0,
    "output_chars": 12043,
    "transcript_chars": 1800
  },
  "timing": {
    "total_tokens": 0,
    "executor_duration_seconds": 0.0,
    "grader_duration_seconds": 0.0,
    "total_duration_seconds": 0.0
  },
  "claims": [
    {
      "claim": "Statement from output/transcript",
      "type": "factual | process | quality",
      "verified": true,
      "evidence": "..."
    }
  ],
  "user_notes_summary": {
    "uncertainties": [],
    "needs_review": [],
    "workarounds": []
  },
  "eval_feedback": {
    "suggestions": [
      {
        "assertion": "Optional related assertion",
        "reason": "Why this assertion is weak or what important outcome is missing"
      }
    ],
    "overall": "Brief assessment of assertion quality"
  }
}
```
