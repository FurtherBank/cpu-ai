# Context Review Diagnosis Report

- **Target Session**: `<conversation_id or path>`
- **Mode**: `review | diagnose | optimize`
- **Verdict**: `CONFIRMED | SUSPECTED | PARTIAL | REFUTED | NO_ACTION (Non-Context)`
- **Confidence**: `0.00 - 1.00`

---

## 1. 偏差摘要（The DELTA）

| 维度 | 内容 |
|---|---|
| **用户真实目标** | ... |
| **实际行为 / 产出** | ... |
| **更优行为 / 期望状态** | ... |
| **首次走偏 / 关键失败节点** | `step_X`（区分根因引入节点 vs 下游传导症状） |
| **异常类型** | TRACE DSAT（显性/隐性）/ 静默质量缺陷 / 方向走偏 / 效率退化 |

## 2. 污染源与归因结论

```yaml
污染源:
  组件类型: skill | rule | tool_prompt | system_prompt | kb_doc | user_context | none
  组件路径: "<path>"
  具体文本片段: "<exact quote or line range>"
  生效时机: "step_X"
  关联上下文: ["<other interacting components>"]

故障分类:
  高层机制: "Skill Description Osmosis / Grounding Displacement / Verification Displacement / Context Confusion / ..."
  TRACE分类: "SKILL_FILE_STALE | KB_CONTENT_STALE | KB_CONTENT_GAP | TOOL_PROMPT_ERROR | SYSTEM_PROMPT_GAP | RETRIEVAL_FAILURE | NON_CONTEXT"
  SkillTriage分类: "<13 valid codes or NONE>"
  SkillTriage状态: "preliminary_unpaired | paired_confirmed"

四维核查:
  D1_存在性: "passed/failed + 证据"
  D2_可达性: "passed/failed + 证据"
  D3_正确性: "passed/failed + 证据"
  D4_一致性: "passed/failed + 证据"

权威裁决:
  冲突层级: "1_supersession | 2_official_status | 3_hierarchy | 4_recency | 5_domain_ownership | none | unresolved"
  权威真源: "<path>"

非上下文排除:
  已排除项: ["NON_CTX_MODEL_FLAKY", "NON_CTX_MODEL_CAPABILITY", "NON_CTX_TOOL_BUG", "NON_CTX_USER_AMBIGUITY"]
  说明: "..."
```

## 3. 因果传导机制
1. **影响了哪个判断**：...
2. **改变了哪个决策**：...
3. **如何传导至最终结果 / 成本**：...

## 4. 实验验证证据（`diagnose` / `optimize` 模式填写；`review` 模式标明未重放）

| 对照臂 / 用例 | Pass Rate / 核心指标 | 盲评胜负 | 成本（步数 / 耗时 / Token 或输出字符） | 关键观察 |
|---|---|---|---|---|
| `baseline` | ... | ... | ... | ... |
| `original_ctx` / `old_context` | ... | ... | ... | ... |
| `ablated_ctx` / `length_ctrl` / `patched_context` | ... | ... | ... | ... |

## 5. 最小修复方案与适用边界
- **操作类型**：`CREATE | UPDATE | DELETE | NO_ACTION`
- **修改目标**：`<path>`
- **需协同更新的相关组件**：`[...]`
- **最小改动说明 / Diff 摘要**：...
- **适用边界与防过拟合说明**：...

## 6. 优化闭环与合并门禁（仅 `optimize` 模式填写）
- **Patch 隔离路径与 Diff**：`03-optimize/patched_context/`、`03-optimize/patch.diff`
- **三类回归汇总（`eval-1-original` / `eval-2-variant` / `eval-3-guardrail`）**：见 `03-optimize/benchmark/benchmark.md`
- **Merge Gate 结论**：`APPROVE | REVISE | REJECT`（说明是否已获用户批准合入生产文件）

## 7. 缺失可观测性与尚未排除的其他原因
- （诚实列出历史现场未能观测到的信息及潜在替代解释）
