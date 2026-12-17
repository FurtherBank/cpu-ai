# Context Review 交叉汇总报告

- **排查对象（会话 / 文件路径）**：`<conversation_id or path>`
- **运行模式**：`review | diagnose | optimize | eval-only`
- **最终汇总裁定**：`CONFIRMED | SUSPECTED | PARTIAL | REFUTED | NO_ACTION (Non-Context)`
- **置信度**：`0.00 - 1.00`
- **A、B 两条线是否一致**：`ALIGNED | CONFLICT_RESOLVED_BY_EVAL | TRACK_B_ONLY`

---

## 1. 一句话总结论（A、B 两条线交叉核对）

| 工作线 | 各自独立结论 | 证据文件位置 |
|---|---|---|
| **A 线：查历史记录与本地文件（Track A Forensics）** | 锁定的主要嫌疑文件 / 最早走偏步骤 / 非上下文排除结果 / 最小修改建议 | `track-a-forensics/{detector,root_cause,recommender}.json` |
| **B 线：干净重做与对照实测（Track B Eval）** | 干净基准对照发现 / 删片段 $D_i$ 分差与语义 vs 长度鉴别 / 三类回归与放行门槛 | `track-b-eval/{baseline/,diagnose-analysis.json,benchmark/benchmark.md,merge_gate.json}` |
| **最终拍板（Synthesis）** | 两边是否印证、如有分歧为什么采信这一边 | 本文 |

---

## 2. A 线详情：哪里出偏了、为什么出偏？（Track A）

### 2.1 偏差落差（The DELTA）
| 项目 | 内容 |
|---|---|
| **用户真正想达成什么** | ... |
| **实际做出来 / 执行了什么** | ... |
| **本来应该怎么做（期望状态）** | ... |
| **最早把偏差带进来的步骤** | `step_X`（写清“最早引入点”和“后面顺着传下去的症状”） |
| **异常类型** | 对话里露出的不满或报错（TRACE DSAT）/ 用户没明说的静默质量缺陷 / 方向走偏 / 效率退化 |

### 2.2 锁定的污染源、分类与核查记录
```yaml
污染源:
  组件类型: skill | rule | tool_prompt | system_prompt | kb_doc | user_context | none
  组件路径: "<path>"
  具体文本片段: "<exact quote or line range>"
  生效时机: "step_X"
  一起起作用的其他上下文: ["<other interacting components>"]

故障分类:
  高层机制: "Skill Description Osmosis / Grounding Displacement / Verification Displacement / Context Confusion / ..."
  TRACE分类: "SKILL_FILE_STALE | KB_CONTENT_STALE | KB_CONTENT_GAP | TOOL_PROMPT_ERROR | SYSTEM_PROMPT_GAP | RETRIEVAL_FAILURE | NON_CONTEXT"
  SkillTriage分类: "<13 valid codes or NONE>"
  SkillTriage状态: "preliminary_unpaired | paired_confirmed"

四项逐条核查:
  D1_有没有写: "passed/failed + 证据"
  D2_找不找得到: "passed/failed + 证据"
  D3_写得对不对: "passed/failed + 证据"
  D4_和别处冲不冲突: "passed/failed + 证据"

权威裁决:
  采用哪一层顺位: "1_supersession | 2_official_status | 3_hierarchy | 4_recency | 5_domain_ownership | none | unresolved"
  权威真源: "<path>"

非上下文原因排除:
  已排除项: ["NON_CTX_MODEL_FLAKY", "NON_CTX_MODEL_CAPABILITY", "NON_CTX_TOOL_BUG", "NON_CTX_USER_AMBIGUITY"]
  说明: "..."
```

### 2.3 它是怎么一步步把结果带偏的？
1. **影响了哪个判断**：...
2. **改变了哪个决策**：...
3. **怎么传到最终成品或成本上的**：...

---

## 3. B 线详情：干净基准、对照实验与三类回归（Track B）

### 3.1 干净独立重做对照（B1）
- **独立认出的核心目标与原始草稿的坑**：...
- **和原对话成品最关键的分歧**：...

### 3.2 删片段对照实验与匿名盲评（B2，`diagnose` 模式填写）
| 对照组 / 匿名对 | 通过率 / 核心指标 | 盲评胜负（1.0–10.0） | 成本（步数 / 耗时 / Token 或输出字符） | 关键观察 |
|---|---|---|---|---|
| `baseline` | ... | ... | ... | ... |
| `original_ctx` | ... | ... | ... | ... |
| `ablated_ctx` | ... | ... | ... | ... |
| `length_ctrl` / `structure_ctrl` | ... | ... | ... | ... |

### 3.3 三类回归测试与放行门槛（B3，`optimize` / `eval-only` 模式填写）
- **沙盒修改稿与 Diff**：`track-b-eval/patched_context/`、`track-b-eval/patch.diff`
- **三类回归汇总**（`eval-1-original` / `eval-2-variant` / `eval-3-guardrail`）：见 `track-b-eval/benchmark/benchmark.md`
- **纯客观数据观察**：见 `track-b-eval/benchmark_notes.json`
- **放行决定（Merge Gate）**：`APPROVE | REVISE | REJECT`（注明：尚未改动任何生产文件，等用户批准后再合入）

---

## 4. 最小修改方案与适用边界
- **操作类型**：`CREATE | UPDATE | DELETE | NO_ACTION`
- **要改的文件**：`<path>`
- **需要一起同步改的相关文件**：`[...]`
- **最小改动说明 / Diff 摘要**：...
- **适用边界与防改坏说明**：...

## 5. 没能看到的现场信息 & 还没彻底排除的可能
- （如实列出当时没记录到的信息、A/B 两条线还没完全消解的分歧，以及其他可能的解释）
