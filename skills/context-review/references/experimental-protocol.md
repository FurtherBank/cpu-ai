# Experimental & Anti-Overfitting Protocol

本协议用于 `diagnose` 与 `optimize` 模式，确保上下文污染归因与修复建立在**因果实验证据**而非事后脑补之上。

---

## 一、因果验证核心公式

设原始上下文为 $C$，嫌疑上下文片段为 $c_i$，质量评价函数为 $Q$，则 $c_i$ 的净负面影响定义为：

$$D_i = \mathbb{E}[Q(C \setminus c_i)] - \mathbb{E}[Q(C)]$$

- 若 $D_i > 0$ 且稳定成立，说明移除 $c_i$ 能显著恢复表现，存在负面因果证据；
- 若同时引入**等长无关文本对照臂** $C_{\text{ctrl}} = (C \setminus c_i) \cup c_{\text{neutral}}$：
  - 若 $Q(C_{\text{ctrl}}) \approx Q(C \setminus c_i) > Q(C)$ → 污染源于 $c_i$ 的**语义/指令内容**（Confusion / Clash / Grounding Displacement）；
  - 若 $Q(C_{\text{ctrl}}) \approx Q(C) < Q(C \setminus c_i)$ → 污染主要源于**长度/注意力稀释**（Context Bloat / Distraction）。

---

## 二、聚焦切片原则（低成本重放历史任务）

历史真实对话往往长达几十步、消耗数百万 Token，完整重放成本过高且可能带来真实磁盘副作用。因此实验须遵循：

1. **切片定位**：从 `root_cause.json` 锁定的**关键偏差节点（Critical Failure / Divergence Step）**出发，提取一个**自包含、可观测、无外部副作用的决策或生成切片任务**（例如：根据相同事实材料生成同一段核心结构、做出同一项执行规划、或完成同一项审查判断）。
2. **输出沙盒化**：所有对照臂只能向指定的临时输出目录（如 `02-diagnose/arms/<arm_name>/output/`）写文件，严禁修改真实工作区文件或执行 git push。
3. **控制变量与盲评脱敏**：
   - 各对照臂使用**相同模型**、**相同任务输入（`task_fact_sheet.md` + 切片提示）**、**相同评价 Rubric**；
   - 唯一变化量是注入的嫌疑上下文片段（有无、替换或修补版本）。
   - 打包匿名盲评目录 `A/`、`B/` 前，须移除 `transcript.md` 与 `metrics.json` 并脱敏标题/正文中的 arm 标识（如 `(original_ctx)` / `patched_context`），确保 Comparator 真正盲评。

---

## 三、`diagnose` 模式实验矩阵

| 对照臂 | 注入上下文 | 检验目的 |
|---|---|---|
| `baseline` | 仅纯任务事实（零嫌疑上下文） | 建立无污染质量/效率上限参考，识别隐性偏差 |
| `original_ctx` | 纯任务事实 + 原会话中的嫌疑上下文片段 | 在受控环境下复现偏差现象 |
| `ablated_ctx` | 纯任务事实 + 移除嫌疑上下文片段（或替换为最小中性约束） | 检验移除后偏差是否消失（$D_i$） |
| `length_ctrl`（可选） | 纯任务事实 + 等长度中性/无关文本 | 区分“语义污染”与“单纯长度干扰” |

**判定标准**：
- **`CONFIRMED`（证实）**：`original_ctx` 稳定复现目标偏差，且 `ablated_ctx` 在盲评中胜出或核心缺陷消失。
- **`PARTIAL`（部分相关）**：移除后有改善但未完全消除，说明存在交互污染（需检查另一组件）或非上下文叠加因素。
- **`REFUTED`（证伪）**：`ablated_ctx` 与 `original_ctx` 表现无实质差异，或 `baseline` 同样犯错 → 回退重新归因或归入非上下文根因。

---

## 四、`optimize` 模式三类回归用例防过拟合协议

修改高频复用上下文（Skill、规则、`AGENTS.md`、工具描述）时，至少构建 3 类回归用例：

| 用例目录 | 类型 | 设计要点 | 通过底线 |
|---|---|---|---|
| `eval-1-original` | **原始失败复现用例** | 直接还原本次历史对话的缺陷切片 | `patched_context` 必须修复原偏差且盲评不劣于 `old_context` |
| `eval-2-variant` | **同类变体泛化用例** | 换一个不同业务主题但结构/诱因相同的任务 | 确认修复泛化有效，不是针对原题的过拟合补丁 |
| `eval-3-guardrail` | **原本成功防退化用例** | 选一个原本高度依赖该 Skill/规则核心价值的正常场景 | 确认核心能力未因删改约束而退化（Pass Rate 不降、质量不降） |

### 合并放行门禁（Merge Gate）
- **`APPROVE`**：`eval-1` 修复通过、`eval-2` 泛化不退化或提升、`eval-3` 核心能力零退化，且 Token/步骤成本无异常飙升。
- **`REVISE`**：`eval-1` 通过但 `eval-3` 出现能力退化，或 `eval-2` 未泛化 → 收窄修改边界再迭代。
- **`REJECT`**：未在 `eval-1` 上验证出稳定收益，或副作用大于收益 → 放弃上下文修改。
