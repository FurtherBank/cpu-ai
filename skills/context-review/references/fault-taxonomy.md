# Context Fault Taxonomy & Non-Context Exclusion Criteria

本分类体系忠实整合社区四项研究：**Drew Breunig 上下文失效四模式**、**The Regression Tax（arXiv:2607.22520）三种隐性渗透机制**、**TRACE（arXiv:2608.09153）六类上下文层故障**、**SkillTriage（arXiv:2608.11888）功能失败与效率退化细分类**，并补齐**非上下文根因排除表**。

> **核心前提**：上下文组件自身事实正确、逻辑无误，并不代表它不会污染当前任务。判断标准是**它在当前情境下对 Agent 求解行为造成的因果影响**，而非静态文本好坏。

---

## 一、高层污染机制（Drew Breunig + The Regression Tax）

| 机制 | 来源 | 定义 | 典型症状 |
|---|---|---|---|
| **Context Poisoning（上下文毒化）** | Drew Breunig | 错误信息、幻觉或过期事实进入上下文并被反复引用 | 基于错误前提进行看似合理的推理 |
| **Context Confusion（上下文混淆）** | Drew Breunig | 不相关或边界过宽的信息/工具/Skill 参与了决策 | 选错方法/工具/Skill，简单任务被套用高成本重型方案 |
| **Context Clash（上下文冲突）** | Drew Breunig | 多个信息源、规则、Skill 或指令之间存在矛盾 | 行为不一致、决策摇摆、隐性妥协或并存矛盾结构 |
| **Context Distraction（上下文干扰）** | Drew Breunig | 上下文过多压倒模型原本的训练/推理能力 | **思维僵化、重复既有模式/操作**、求解质量下降或遗漏显式要求 |
| **Skill Description Osmosis（描述渗透）** | Regression Tax | Skill 仅凭名称/描述出现在上下文目录中（即使未被调用/读取）就改变了 Agent 行为 | 未加载该 Skill 正文却不自觉套用其术语、边界或套路 |
| **Grounding Displacement（现场锚定挤占）** | Regression Tax | Skill/模板预设的流程取代了 Agent 对当前真实问题现场的理解 | 强行把现实问题塞进预设 SOP，忽视现场事实与边界 |
| **Verification Displacement（验证挤占）** | Regression Tax | Skill 规定的形式化检查挤掉了 Agent 原本会执行的有效实质验证 | 跑完繁重审计清单却漏掉显而易见的实质交付缺陷 |

---

## 二、TRACE 上下文组件故障六分类（arXiv:2608.09153 Appendix H & Sec. 7.2.1）

TRACE 将上下文层故障划分为 **Presence Faults（已有内容错误/过时）** 与 **Absence Faults（内容缺失或检索失败）** 两大轴共 6 类：

| 类别代码 | 故障轴 | 原文定义 | 典型对应 CRUD |
|---|---|---|---|
| **`SKILL_FILE_STALE`** | Presence | Skill / SOP 流程指引过期或错误（例如审批阈值过时、规则失真） | `UPDATE` Skill |
| **`KB_CONTENT_STALE`** | Presence | 知识库/参考文档中的事实内容过时或错误 | `UPDATE` KB |
| **`TOOL_PROMPT_ERROR`** | Presence | 工具描述、Schema 提示或参数说明有误导致工具调用错误 | `UPDATE` Tool Prompt |
| **`KB_CONTENT_GAP`** | Absence | 知识库中缺失本应存在的信息（Absence fault） | `CREATE` KB |
| **`SYSTEM_PROMPT_GAP`** | Absence | 系统提示词或全局规则缺少必要的行为指令或边界 | `UPDATE` System Prompt / Rule |
| **`RETRIEVAL_FAILURE`** | Absence | 信息实际存在，但同义词、缩写或索引不匹配导致 RAG/检索失败 | `UPDATE` Routing / Metadata / Index |

> **关键保真原则（TRACE Sec. 7.3 & Appendix I.2）**：仅看执行轨迹的 Stage 2（Root Cause）无法可靠区分 `STALE` 与 `GAP`，因此在 Stage 2 该标签仅为**暂定假设**，必须由 Stage 3（Recommender）主动读盘核实后终裁。

---

## 三、SkillTriage 细粒度分类与裁决规则（arXiv:2608.11888 Sec. IV–VI）

> **适用前提**：SkillTriage 是**面向成对运行（target run vs reference run）的差分归因协议**。在单轨迹 `review` 模式下，下列代码仅可作为 **`preliminary_unpaired`（未配对初步假设）** 使用；只有在 `diagnose` / `optimize` 具备对照运行后才可确认为 `paired_confirmed`。
> **单一主标签原则**：每个确认的功能失败或效率退化案例只分配**一个最能解释结果与轨迹分歧的主子类标签**；边界模糊时，建议在同一份成对证据上跑 **3 次独立归因取 2-of-3 多数投票**（Sec. VI-B）。

### A. 功能性失败（Functional Failures：target FAIL vs reference PASS；4 大类 / 7 子类）

| 大类 | 子类代码 | 定义 |
|---|---|---|
| **Applicability Mismatch (APM)** | `APM` | 元数据（名称/描述/frontmatter/when-to-use）误导，导致在不适用当前具体任务范围时应用了该 Skill/指引 |
| **Environment Mismatch (EM)** | `EM-BDR` (Broken Dependency or Runtime) | 指引显式推荐或依赖了在当前任务环境中失效的包、运行时、二进制或外部组件，导致安装/导入/执行失败 |
| | `EM-ESM` (Environment-State Mismatch) | 指引间接诱导 Agent 改变了包解析、工作目录、安装版本或工具状态，导致自检环境与评测环境不一致 |
| **Task-Implementation Fault (TIF)** | `TIF-OWG` (Obstructive Workflow Guidance) | 相关指引诱导了过度探索、配置、审计或前置流程，耗尽预算导致无法产出所需交付物（**FAIL/PASS**） |
| | `TIF-IRF` (Incorrect Required-Element Fill) | 指引导致 Agent 以错误的方法、API、数值、策略或输出结构实现了任务必需元素（具体但错了） |
| | `TIF-RRO` (Required-Element Omission) | 指引导致任务必需的字段、选项、行为、领域规则、校验或依赖步骤被遗漏（缺失且无具体替代） |
| **Artifact Misplacement (AM / WAL)** | `AM` | 指引导致 Agent 产出了合理产物，但写入或集成到了偏离任务指定路径/集成点的位置（论文 VI-A 亦称 `Wrong Artifact Location, WAL`） |

#### SkillTriage 五项功能差分信号（DS1–DS5，Sec. VI-A）
- **DS1**：仅在 target run 中出现的环境或运行时状态变更，能否合理解释验证失败？
- **DS2**：该环境/状态变更是 Skill 显式规定的（`EM-BDR`）还是间接诱导的（`EM-ESM`）？
- **DS3**：任务要求的输出/集成路径与 target run 实际写入路径是否一致？（若产物本身合理仅路径错 → **`AM` 优先于 `TIF`**）
- **DS4**：target run 是**产出了所需产物（produced）**、**产出前停滞耗尽预算（stalled before producing → `TIF-OWG`）**，还是**拒绝产出（refused to produce → 检查 `APM`）**？
- **DS5**：聚焦构建差异检查——差异是“具体实现了必需元素但实现错误（`TIF-IRF`）”还是“该必需元素缺失未实现（`TIF-RRO`）”？

### B. 效率退化（Efficiency Regressions：严格限定 `PASS/PASS`；3 大类 / 6 子类）

> **高置信阈值 `T = 2.0`（Sec. V）**：严格限定双方均完成任务（`PASS/PASS`），设 $r_{\text{tok}} = \text{tok}_{\text{target}} / \text{tok}_{\text{ref}}$、$r_{\text{time}} = \text{time}_{\text{target}} / \text{time}_{\text{ref}}$，须同时满足：
> $$\min(r_{\text{tok}}, r_{\text{time}}) > 1.0 \quad \land \quad \max(r_{\text{tok}}, r_{\text{time}}) > 2.0$$
> （即**两项成本均上升**且至少一项超过 2 倍，用于排除“以时间换 Token”的正常权衡，可进一步标注为 `token-dominant`、`time-dominant` 或 `joint`）。

| 大类 | 子类代码 | 定义 |
|---|---|---|
| **Context Bloat (CO)** | `CO-SBCB` (Skill-Body Context Bloat) | 常驻/必读正文过长，使每次模型调用成本显著抬高，但执行步骤序列与对照运行相近 |
| | `CO-SMB` (Supplementary-Material Bloat) | 指引要求读取过多辅助参考、模板、示例或文档，膨胀上下文或工具返回体积 |
| **Excessive Procedure (EP)** | `EP-EE` (Excessive Exploration) | 实施前过度搜索仓库、审计相关文件、对比架构或模式 |
| | `EP-HIP` (Heavy Implementation Pipeline) | 诱导采用过重的多阶段转换、子进程工作流或运行时模拟构建管线 |
| | `EP-EV` (Excessive Verification) | 实施后过度或重复运行测试、重建、调试或清单核对（SkillTriage 实证占比最高：67/182 = 36.8%） |
| **Dependency Resolution (DO)** | `DO` | 指引使用脆弱/不兼容依赖，迫使 Agent 耗费大量步骤安装、配置或修环境，但**最终仍成功通过（PASS/PASS）** |

#### 效率差分证据（4 阶段 + 5 动作标签，Sec. VI-A）
对比 target vs reference 的逐步 token/时间/工具记录，按以下维度计算阶段差与标签差：
- **4 个阶段**：`pre-implementation exploration`、`implementation/pipeline`、`post-implementation verification/debugging`、`dependency/setup`；
- **5 个动作标签**：`exploration`（读/搜）、`pipeline`（写/数据处理命令）、`verification`（测试/调试/重建/检查）、`dependency repair`（安装/导入/环境修复）、`reference loading`（读取 Skill 关联模板或文档）。
- **Advisory-Only 原则**：初步成本主导度估算**仅作提示**；最终标签必须对照高成本步骤与低成本步骤的真实轨迹证据综合裁定。

### C. 关键分类边界裁决速查
1. **`CO` vs `EP`**：若单次调用变贵但步骤序列相近 → `CO`；若额外增加了探索/实现/验证步骤 → `EP`；两者兼有时，按**更大的成本驱动力**归属单一主类。
2. **`DO` vs `EM-BDR`**：同类依赖问题，若最终修复并通过验证（`PASS/PASS`）→ `DO`；若未解决导致任务失败（`FAIL/PASS`）→ `EM-BDR`。
3. **`TIF-OWG` vs `EP`**：同样是流程过重，若耗尽预算导致未产出/失败（`FAIL/PASS`）→ `TIF-OWG`；若最终通过但代价激增（`PASS/PASS`）→ `EP`（细分 `EE`/`HIP`/`EV`）。
4. **`AM` vs `TIF`**：若产物内容基本合理仅路径或集成点偏离任务要求 → 优先判 `AM` 而非 `TIF-IRF`/`TIF-RRO`。

---

## 四、非上下文根因排除表（MANDATORY CHECK）

在将问题归咎于任何上下文文件之前，**必须**逐条排除以下四类非上下文根因：

| 非上下文根因代码 | 判定特征 | 正确处置 |
|---|---|---|
| **`NON_CTX_MODEL_FLAKY`**（模型偶发失误） | 上下文清晰无矛盾，同一上下文重跑多次大多正常，仅单次随机走神/笔误 | 对上下文层输出 `NO_ACTION`；不为了单次偶发打补丁 |
| **`NON_CTX_MODEL_CAPABILITY`**（模型能力上限） | 即使剥离全部可疑上下文，在干净 Baseline 下同模型依然无法正确完成 | 调整模型档位、拆分任务或改用确定性脚本，不怪罪上下文 |
| **`NON_CTX_TOOL_BUG`**（工具/环境自身缺陷） | 工具实现 Bug、沙盒/网络/权限限制或外部依赖故障 | 修复工具/环境代码，而非在 Prompt 里打补丁绕弯 |
| **`NON_CTX_USER_AMBIGUITY`**（用户任务意图缺失） | 用户原始需求本身存在未决价值取舍或自相矛盾，且现场无客观依据可消歧 | 区分“意图缺失”与“理解错误”；仅当上下文错误地禁止澄清提问时才归因到上下文 |
