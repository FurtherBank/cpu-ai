# Experimental & Anti-Overfitting Protocol

本协议用于 `diagnose` 与 `optimize` 模式，整合 **Chroma Context Rot**（受控长度/干扰/结构实验）、**WebDev-Skills-Bench**（等长对照实验）、**SkillTriage**（成对差分与 2-of-3 多数投票）及 **Anthropic Skill Creator**（盲评与多用例防过拟合），确保上下文污染归因与修复建立在**可重复因果证据**之上。

---

## 一、因果验证核心公式与机制鉴别

设原始上下文为 $C$，嫌疑上下文片段为 $c_i$，质量评价函数为 $Q$，则 $c_i$ 的净负面影响定义为：

$$D_i = \mathbb{E}[Q(C \setminus c_i)] - \mathbb{E}[Q(C)]$$

为避免把“长度稀释”“文本排布”或“偶然波动”误判为语义污染，按需组合以下对照鉴别：
1. **单片段消融（`ablated_ctx`）**：验证 $D_i > 0$（移除 $c_i$ 后质量恢复）。
2. **等长对照（`length_ctrl`，源自 WebDev-Skills-Bench & Chroma Context Rot）**：将 $c_i$ 替换为精确等长度文本 $c_{\text{ctrl}}$：
   - 无关中性文本对照：若 $Q(C_{\text{ctrl}}) \approx Q(C \setminus c_i) > Q(C)$ → 污染源于 $c_i$ 的**语义/指令内容**；若 $Q(C_{\text{ctrl}}) \approx Q(C) < Q(C \setminus c_i)$ → 主要源于**长度/注意力稀释**（Context Bloat / Distraction）。
   - 当怀疑存在**语义相似干扰（Chroma topical distractors）**而非指令冲突时，可进一步对比“同主题中性事实填充”与“指令性规则片段”。
3. **结构与位置扰动（`structure_ctrl`，源自 Chroma Context Rot）**：保持内容不变，仅改变上下文组织结构或 $c_i$ 在 Prompt 中的位置（前/中/后），用于鉴别是否是布局/位置效应而非内容本身。
4. **仅元数据消融（`metadata_only`，针对 Skill Description Osmosis）**：当嫌疑 Skill 在原对话中**从未被读取/调用**但仍怀疑其影响了决策时，对照“仅保留 `<skills>` 目录中该 Skill 的 name/description” vs “从目录中移除该条描述”。
5. **双向重新引入确认（`reintro_ctx`）**：在高风险或争议归因中，对已恢复的干净上下文重新插回被精确定位的最小片段（如某条强制规则），确认缺陷是否再次出现，形成“移除恢复 → 重插复现”双向因果闭环。

---

## 二、组合交互污染（Interaction Pollution）分层协议

当两个组件单独存在均无害甚至有益、同时加载却严重退化时（$Q(A+B) \ll \min(Q(A), Q(B))$），采用**分层缩小法**避免指数级穷举：
1. 先做组件级单因素消融定位嫌疑对 $(A, B)$；
2. 对 $(A, B)$ 运行 **2×2 交互矩阵**：
   - `none`（基准：不加载 A、B）
   - `A_only`（仅加载 A）
   - `B_only`（仅加载 B）
   - `A_and_B`（同时加载 A + B）
3. 确认存在交互退化后，再下钻到具体冲突段落/规则，通过调整优先级或触发边界消解冲突，而非简单删除其中一个正常组件。

---

## 三、聚焦切片、稳定性与盲评脱敏规范

1. **切片定位**：从 `root_cause.json` 锁定的关键偏差节点提取一个**自包含、可观测、无外部副作用**的决策或生成切片任务。
2. **输出沙盒化**：所有对照臂只允许向各自沙盒目录写文件，严禁修改真实工作区文件或执行 git push。
3. **控制变量与多次采样**：
   - 各对照臂固定**相同模型、相同切片输入、相同 Rubric**；唯一变量是目标上下文条件；
   - 对结果接近或高风险全局 Skill 改动，建议执行 **多轮采样（如 $n=3$）** 并经 `aggregate-benchmark.py` 统计方差；边界归因争议时采用 **2-of-3 多数投票**（SkillTriage Sec. VI-B）。
4. **盲评包严格脱敏（MANDATORY）**：
   - 打包匿名盲评目录 `blind/<pair>/A/`、`B/` 时，必须**移除 `transcript.md`、`metrics.json`、`timing.json`**，并检查并脱敏文件名/标题/正文中的 arm 身份标记（如 `original_ctx`、`patched_context`、`ablated_ctx`），映射关系只存 `blind_key.json` 且严禁 Comparator 读取。

---

## 四、`diagnose` 模式实验判定标准

- **`CONFIRMED`（证实）**：`original_ctx` 稳定复现目标偏差，且 `ablated_ctx`（及适用时的 `length_ctrl`）在盲评中胜出或核心缺陷消失（有 `reintro_ctx` 复现更佳）。
- **`PARTIAL`（部分相关）**：移除后改善但未完全消除，说明存在交互污染（升级 2×2 矩阵）或模型先验/非上下文因素叠加。
- **`REFUTED`（证伪）**：`ablated_ctx` 与 `original_ctx` 无实质差异，或 `baseline` 同样犯错 → 回退重新归因或归入非上下文根因。

---

## 五、`optimize` 模式三类回归用例防过拟合协议

修改高频复用上下文（Skill、规则、`AGENTS.md`、工具描述）时，至少构建 3 类回归用例：

| 用例目录 | 类型 | 设计要点 | 通过底线 |
|---|---|---|---|
| `eval-1-original` | **原始失败复现用例** | 直接还原本次历史对话的缺陷切片（含真实触发条件） | `patched_context` 修复原偏差且盲评不劣于 `old_context` |
| `eval-2-variant` | **同类变体泛化用例** | 换一个不同业务主题但结构/诱因相同的任务 | 确认修复可泛化，而非针对原题硬编码 |
| `eval-3-guardrail` | **原本成功防退化用例** | 选一个原本高度依赖该 Skill/规则核心价值的正常场景 | 确认核心能力零退化（Pass Rate 不降、质量不降） |

### 合并放行门禁（Merge Gate）
- **`APPROVE`**：`eval-1` 修复通过、`eval-2` 泛化不退化或提升、`eval-3` 核心能力零退化，且 Token/耗时/步骤成本无异常飙升。
- **`REVISE`**：`eval-1` 通过但 `eval-3` 出现能力退化，或 `eval-2` 未泛化 → 收窄修改边界再迭代。
- **`REJECT`**：未在 `eval-1` 上验证出稳定收益，或副作用大于收益 → 放弃上下文修改。
