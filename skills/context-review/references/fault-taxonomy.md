# Context Fault Taxonomy & Non-Context Exclusion Criteria

本分类体系整合了社区四项核心研究：**Drew Breunig 上下文失效四模式**、**TRACE 六类上下文层故障**、**SkillTriage（arXiv:2608.11888）功能失败与效率退化细分类**、以及 **The Regression Tax（arXiv:2607.22520）三种隐性渗透机制**，并补齐**非上下文根因排除表**。

---

## 一、高层污染机制（Drew Breunig + Regression Tax）

| 机制 | 定义 | 典型症状 |
|---|---|---|
| **Context Poisoning（上下文毒化）** | 错误事实、幻觉或过期信息进入上下文并被反复引用 | 推理链条逻辑自洽，但起点前提错了 |
| **Context Confusion（上下文混淆）** | 不相关或边界过宽的指引参与决策 | 选错方法/工具/Skill，简单题被过度设计 |
| **Context Clash（上下文冲突）** | 多个信息源、规则、Skill 或指令相互矛盾 | 行为摇摆、隐性妥协、同时保留两套矛盾结构 |
| **Context Distraction（上下文干扰）** | 上下文体量过大或噪音过多，挤占模型原本能力 | 遗漏用户显式要求、出现未填占位符、重复动作 |
| **Skill Description Osmosis（描述渗透）** | Skill 仅凭名称/描述出现在上下文中（甚至未被读取/调用）就改变了 Agent 行为 | 未加载该 Skill 却不自觉套用其术语或流程 |
| **Grounding Displacement（现场锚定挤占）** | Skill/模板预设的流程取代了 Agent 对当前问题真实情境的理解 | 强行把现实问题塞进预设 SOP，忽视现场约束 |
| **Verification Displacement（验证挤占）** | Skill 规定的形式化检查挤掉了 Agent 原本会执行的实质验证 | 跑了一堆清单自查却漏掉最明显的交付缺陷 |

---

## 二、TRACE 上下文组件故障六分类（arXiv:2608.09153）

用于定位“哪一类组件出了什么层面的问题”：

1. **`SKILL_FILE_STALE`**：Skill / SOP 步骤或规则过期、错误，或与最新实践脱节。
2. **`KB_CONTENT_STALE`**：参考文档/知识库条目内容过时或事实错误。
3. **`KB_CONTENT_GAP`**：必需的领域规则/知识在依据库中缺失（需 `CREATE` 而非 `UPDATE`）。
4. **`TOOL_PROMPT_ERROR`**：工具说明、参数提示或约束描述有误，导致工具误用或报错。
5. **`SYSTEM_PROMPT_GAP`**：系统级/全局规则（如 `AGENTS.md`）缺少必要的行为约束或触发边界。
6. **`RETRIEVAL_FAILURE`**：知识实际存在，但命名/同义词/索引结构导致 Agent 未检索到或读错文件。

---

## 三、SkillTriage 细粒度分类（arXiv:2608.11888）

适用于**已有对照轨迹**（或与干净基准对比）时的精确归因，区分 **功能性失败（Functional Failure）** 与 **效率退化（Efficiency Regression）**：

### A. 功能性失败（4 大类 / 7 子类）
| 大类 | 子类代码 | 定义 |
|---|---|---|
| **Applicability Mismatch (APM)** | `APM` | 元数据（名称/描述/when-to-use）误导，导致在不适用该指引的任务上套用了该 Skill/规则 |
| **Environment Mismatch (EM)** | `EM-BDR` (Broken Dependency/Runtime) | 上下文显式推荐了当前环境不可用的依赖、命令或运行时 |
| | `EM-ESM` (Environment-State Mismatch) | 上下文间接诱导 Agent 改变了目录、版本、安装状态，导致自检环境与真实环境不一致 |
| **Task-Implementation Fault (TIF)** | `TIF-OWG` (Obstructive Workflow Guidance) | 指引诱导过度探索、重型前置流程或审计，耗尽预算导致主任务交付受阻 |
| | `TIF-IRF` (Incorrect Required-Element Fill) | 照搬上下文默认模板/示例，把任务必需元素实现错了（方法、结构、口径、值错误） |
| | `TIF-RRO` (Required-Element Omission) | 上下文示例不完整或喧宾夺主，导致遗漏了任务必需的要素、步骤或字段（含残留未填 todo/占位符） |
| **Artifact Misplacement (AM)** | `AM` | 遵循上下文默认目录约定而非任务显式指定的路径/集成点 |

> **SkillTriage 五项差分信号检查（DS1–DS5）**：
> - **DS1**：仅在原运行中发生的环境/状态变更能否解释失败？
> - **DS2**：该变更是上下文显式要求还是间接诱导？
> - **DS3**：任务要求路径 vs 实际写入路径是否一致？
> - **DS4**：原运行是产出了错误产物、中途卡死，还是拒绝产出？
> - **DS5**：对照基准，差异是“实现错了（IRF）”还是“漏掉未实现（RRO）”？

### B. 效率退化（3 大类 / 6 子类）
> 经验阈值：相比合理基准，Token 或耗时增长显著（如 ≥2×）且另一项也未明显改善。

| 大类 | 子类代码 | 定义 |
|---|---|---|
| **Context Bloat (CO)** | `CO-SBCB` (Skill-Body Context Bloat) | 常驻/必读正文过长，拉高每次模型调用的输入成本（但步骤序列本身变化不大） |
| | `CO-SMB` (Supplementary-Material Bloat) | 指引要求读取过多参考文档/模板/示例，导致工具返回与上下文膨胀 |
| **Excessive Procedure (EP)** | `EP-EE` (Excessive Exploration) | 实施前过度搜索仓库、架构或无关文件 |
| | `EP-HIP` (Heavy Implementation Pipeline) | 诱导采用过重的多阶段构建、子流程编排或大炮打蚊子方案 |
| | `EP-EV` (Excessive Verification) | 交付前后过度重复测试、多轮繁重审计或机械核对清单（社区占比最高的效率退化来源） |
| **Dependency Resolution (DO)** | `DO` | 使用脆弱/不兼容依赖，耗费大量步骤去安装、配置或修环境（最终虽然成功但代价极高） |

---

## 四、非上下文根因排除表（MANDATORY CHECK）

在将问题归咎于任何上下文文件之前，**必须**逐条排除以下四类非上下文根因：

| 非上下文根因 | 判定特征 | 正确处置 |
|---|---|---|
| **`NON_CTX_MODEL_FLAKY`（模型偶发失误）** | 上下文清晰无矛盾，同一上下文重跑多次大部分正常，仅单次随机走神/笔误 | 对上下文层输出 `NO_ACTION`；不为了单次偶发打补丁 |
| **`NON_CTX_MODEL_CAPABILITY`（模型能力上限）** | 即使剥离所有可疑上下文，在干净 Baseline 下同模型依然无法正确完成 | 调整模型档位、拆分任务或改用确定性脚本，不怪罪上下文 |
| **`NON_CTX_TOOL_BUG`（工具/环境自身缺陷）** | 工具返回本身有 Bug、权限缺失、网络超时或脚本缺陷 | 修复工具/环境代码，而非在 Prompt 里绕弯子 |
| **`NON_CTX_USER_AMBIGUITY`（用户任务意图缺失）** | 用户原始需求本身存在未决价值取舍或相互矛盾，且现场无客观依据可消歧 | 区分“意图缺失”与“理解错误”；仅当上下文错误地禁止提问时才归因到上下文 |
