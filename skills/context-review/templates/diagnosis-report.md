# Context Review Dual-Track Synthesis Report（双维度交叉汇总报告）

- **Target Session / Context**: `<conversation_id or path>`
- **Mode**: `review | diagnose | optimize | eval-only`
- **Final Synthesized Verdict**: `CONFIRMED | SUSPECTED | PARTIAL | REFUTED | NO_ACTION (Non-Context)`
- **Confidence**: `0.00 - 1.00`
- **Cross-Track Agreement**: `ALIGNED | CONFLICT_RESOLVED_BY_EVAL | TRACK_B_ONLY`

---

## 1. 双维度交叉汇总结论（Executive Synthesis）

| 维度 | 独立代理结论 | 关键证据文件 |
|---|---|---|
| **维度 A：历史轨迹取证（Track A Forensics）** | 锁定主嫌疑组件 / 首次走偏节点 / 非上下文排除结果 / CRUD 建议 | `track-a-forensics/{detector,root_cause,recommender}.json` |
| **维度 B：零污染基准与双轨评测（Track B Eval）** | 零污染基准偏差 / 反事实 $D_i$ 与语义 vs 长度鉴别 / 三类回归与 Merge Gate | `track-b-eval/{baseline/,diagnose-analysis.json,benchmark/benchmark.md,merge_gate.json}` |
| **交叉裁决（Synthesis）** | 双路是否印证、是否存在分歧及最终采信依据 | 本文 |

---

## 2. 维度 A 详情：偏差摘要、污染源与静态归因（Track A）

### 2.1 偏差摘要（The DELTA）
| 维度 | 内容 |
|---|---|
| **用户真实目标** | ... |
| **实际行为 / 产出** | ... |
| **更优行为 / 期望状态** | ... |
| **首次走偏 / 关键失败节点** | `step_X`（区分根因引入节点 vs 下游传导症状） |
| **异常类型** | TRACE DSAT（显性/隐性）/ 静默质量缺陷 / 方向走偏 / 效率退化 |

### 2.2 污染源、分类与核查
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

### 2.3 因果传导机制
1. **影响了哪个判断**：...
2. **改变了哪个决策**：...
3. **如何传导至最终结果 / 成本**：...

---

## 3. 维度 B 详情：零污染基准、反事实消融与三类回归（Track B）

### 3.1 零污染基准对照（B1）
- **独立识别的核心目标与草稿固有缺陷**：...
- **与原始会话产出的关键分歧**：...

### 3.2 反事实消融与盲评证据（B2，`diagnose` 模式填写）
| 对照臂 / 匿名对 | Pass Rate / 核心指标 | 盲评胜负（1.0–10.0） | 成本（步数 / 耗时 / Token 或输出字符） | 关键观察 |
|---|---|---|---|---|
| `baseline` | ... | ... | ... | ... |
| `original_ctx` | ... | ... | ... | ... |
| `ablated_ctx` | ... | ... | ... | ... |
| `length_ctrl` / `structure_ctrl` | ... | ... | ... | ... |

### 3.3 三类回归防过拟合与合并门禁（B3，`optimize` / `eval-only` 模式填写）
- **隔离 Patch 与 Diff**：`track-b-eval/patched_context/`、`track-b-eval/patch.diff`
- **三类回归汇总**（`eval-1-original` / `eval-2-variant` / `eval-3-guardrail`）：见 `track-b-eval/benchmark/benchmark.md`
- **纯客观数据模式观察**：见 `track-b-eval/benchmark_notes.json`
- **Merge Gate 结论**：`APPROVE | REVISE | REJECT`（说明尚未修改生产文件，待用户批准合入）

---

## 4. 最小修复方案与适用边界
- **操作类型**：`CREATE | UPDATE | DELETE | NO_ACTION`
- **修改目标**：`<path>`
- **需协同更新的相关组件**：`[...]`
- **最小改动说明 / Diff 摘要**：...
- **适用边界与防过拟合说明**：...

## 5. 缺失可观测性与尚未排除的其他原因
- （诚实列出历史现场未能观测到的信息、双维度未消除的分歧及潜在替代解释）
