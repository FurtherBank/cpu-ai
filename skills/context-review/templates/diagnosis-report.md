# Context Review Diagnosis Report

- **Target Session**: `<conversation_id or path>`
- **Mode**: `review | diagnose | optimize`
- **Verdict**: `CONFIRMED | SUSPECTED | REFUTED | NO_ACTION (Non-Context)`
- **Confidence**: `0.00 - 1.00`

---

## 1. 偏差摘要（The DELTA）

| 维度 | 内容 |
|---|---|
| **用户真实目标** | ... |
| **实际行为 / 产出** | ... |
| **更优行为 / 期望状态** | ... |
| **首次走偏节点** | `step_X`（区分根因引入节点 vs 下游传导症状） |
| **异常类型** | 显性失败 / 隐性方向走偏 / 效率退化 / 交付遗漏 |

## 2. 污染源与归因结论

```yaml
污染源:
  组件类型: skill | rule | tool_prompt | system_prompt | kb_doc | user_context | none
  组件路径: "<path>"
  具体文本片段: "<exact quote or section>"
  生效时机: "step_X"
  关联上下文: ["<other interacting components>"]

故障分类:
  高层机制: "Context Confusion / Grounding Displacement / ..."
  TRACE分类: "SKILL_FILE_STALE / SYSTEM_PROMPT_GAP / ..."
  SkillTriage分类: "TIF-RRO / EP-EV / ..."

四维核查:
  D1_存在性: "passed/failed + 证据"
  D2_可达性: "passed/failed + 证据"
  D3_正确性: "passed/failed + 证据"
  D4_一致性: "passed/failed + 证据"

非上下文排除:
  是否已排除模型偶发/能力上限/工具Bug/意图不清: true/false
  说明: "..."
```

## 3. 因果传导机制
1. **影响了哪个判断**：...
2. **改变了哪个决策**：...
3. **如何传导至最终结果 / 成本**：...

## 4. 实验验证证据（`diagnose` / `optimize` 模式填写；`review` 模式标明未重放）

| 对照臂 / 用例 | Pass Rate / 核心指标 | 盲评胜负 | 成本（步数 / 耗时 / 字符或Token） | 关键观察 |
|---|---|---|---|---|
| `baseline` | ... | ... | ... | ... |
| `original_ctx` | ... | ... | ... | ... |
| `ablated_ctx` / `patched_ctx` | ... | ... | ... | ... |

## 5. 最小修复方案与适用边界
- **操作类型**：`CREATE | UPDATE | DELETE | NO_ACTION`
- **修改目标**：`<path>`
- **最小改动说明 / Diff 摘要**：...
- **适用边界与防过拟合说明**：...

## 6. 缺失可观测性与尚未排除的其他原因
- （诚实列出历史现场未能观测到的信息及潜在替代解释）
