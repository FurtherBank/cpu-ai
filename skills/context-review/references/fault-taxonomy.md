# 上下文故障分类与非上下文排除标准

本分类表整合了四套社区实证分类方法（Drew Breunig 上下文失效四模式、The Regression Tax 三种隐性渗透机制、TRACE 六类上下文故障、SkillTriage 功能失败与效率退化细分类），并配齐**非上下文原因排除清单**。

> **核心判据**：一份 Skill 或文档本身写得没错，不代表它不会带偏当前任务。判断它是不是污染源，只看一件事：**在这个任务里，它实际有没有把 Agent 往偏里带，而不是它静态看写得好不好。**

---

## 一、高层污染机制：上下文是怎么把 Agent 带偏的？

| 机制名称 | 来源 | 大白话解释 | 常见表现 |
|---|---|---|---|
| **Context Poisoning（上下文毒化）** | Drew Breunig | 错误信息、模型编造的内容或过期事实进了上下文，又被后面反复拿来当真 | 基于错误前提一路推导，看着头头是道但结论全错 |
| **Context Confusion（上下文混淆）** | Drew Breunig | 不相关或适用范围写太宽的资料、工具、Skill 掺和进了决策 | 选错方法、工具或 Skill，比如小改动被硬套上重型架构流程 |
| **Context Clash（上下文冲突）** | Drew Breunig | 两份资料、规则、Skill 或指令互相打架 | 行为前后矛盾、摇摆不定，或强行把两种冲突写法拼在一起 |
| **Context Distraction（上下文干扰）** | Drew Breunig | 塞进去的上下文太多太长，把模型原本的推理能力压住了 | **思路变僵、机械重复旧套路**、质量下滑，或漏掉用户明确提的要求 |
| **Skill Description Osmosis（描述渗透）** | Regression Tax | 某个 Skill **根本没被点开读正文**，仅仅是它的名字和简介挂在目录里，就悄悄影响了 Agent 的思路 | 没加载正文，却不自觉套用了它的术语、套路或限制 |
| **Grounding Displacement（现场锚定挤占）** | Regression Tax | Skill 或模板自带的固定流程盖过了眼前的真实问题 | 硬把现实问题塞进预设 SOP，无视现场事实和实际边界 |
| **Verification Displacement（验证挤占）** | Regression Tax | Skill 规定的形式化检查占满了精力，挤掉了本来该做的实质验收 | 走完一大套审计清单，却漏掉了肉眼可见的交付错误 |

---

## 二、TRACE 六类上下文组件故障（写错了，还是漏写了？）

按“**已有内容写错/过时（Presence）**”和“**该有的没写或搜不到（Absence）**”分成 6 类：

| 类别代码 | 故障轴 | 具体指什么 | 通常怎么改（CRUD） |
|---|---|---|---|
| **`SKILL_FILE_STALE`** | Presence | Skill 或 SOP 里的流程指引过时或写错（比如审批门槛还是去年的旧规） | `UPDATE` Skill |
| **`KB_CONTENT_STALE`** | Presence | 知识库或参考文档里的事实内容过时或写错 | `UPDATE` KB |
| **`TOOL_PROMPT_ERROR`** | Presence | 工具说明、参数 Schema 或用法提示写错，导致工具调错 | `UPDATE` Tool Prompt |
| **`KB_CONTENT_GAP`** | Absence | 知识库里本来该有这条信息，但压根没写 | `CREATE` KB |
| **`SYSTEM_PROMPT_GAP`** | Absence | 系统提示词或全局规则少了必要的行为约束或边界 | `UPDATE` System Prompt / Rule |
| **`RETRIEVAL_FAILURE`** | Absence | 信息其实写在库里了，但因为同义词、缩写或索引没对上，检索没捞出来 | `UPDATE` Routing / Metadata / Index |

> **关键保真原则**：只看历史对话轨迹（阶段 A2）分不清到底是“写错了（`STALE`）”还是“没写（`GAP`）”。所以阶段 A2 只能先给**暂定猜测**，必须等到阶段 A3（Recommender）亲自读本地文件核实后再拍板。

---

## 三、SkillTriage 细分类与裁决规则（配对对比专用）

> **使用前提**：SkillTriage 必须拿**“有问题的跑法（target run）”和“正常的参照跑法（reference run）”配对对比**才能坐实。在只看单场对话的 `review` 模式下，下面这些代码只能标为 **`preliminary_unpaired`（单轨迹初步猜测）**；只有在 `diagnose` / `optimize` 跑完对照实验后，才能标为 **`paired_confirmed`**。
> **只选一个主标签**：每个坐实的问题，只给**最能解释结果差异的那一个主子类代码**。如果边界拿不准，用同一份配对证据独立跑 **3 次归因，取 2 票多数（2-of-3）**。

### A. 功能失败（目标组失败、参照组通过：`FAIL/PASS`，4 大类 / 7 子类）

| 大类 | 子类代码 | 具体指什么 |
|---|---|---|
| **Applicability Mismatch (APM)** | `APM` | 名称、简介或触发条件写得误导人，导致不该用这个 Skill 的任务错用了它 |
| **Environment Mismatch (EM)** | `EM-BDR` (Broken Dependency or Runtime) | 指引里明确推荐或依赖了当前环境装不上、导不进、跑不通的包、运行时或外部程序，导致直接报错失败 |
| | `EM-ESM` (Environment-State Mismatch) | 指引间接诱使 Agent 改了包解析、工作目录、依赖版本或工具状态，导致自己跑通了但评测环境失败 |
| **Task-Implementation Fault (TIF)** | `TIF-OWG` (Obstructive Workflow Guidance) | 指引让人做太多前置探索、配置或审计，把步数/预算耗光了，根本没产出要交的东西（`FAIL/PASS`） |
| | `TIF-IRF` (Incorrect Required-Element Fill) | 指引导致 Agent 把必做项做出来了，但方法、API、数值、策略或格式做错了（做了但做错） |
| | `TIF-RRO` (Required-Element Omission) | 指引导致必做的字段、选项、规则、校验或依赖步骤整个漏掉了（压根没做） |
| **Artifact Misplacement (AM / WAL)** | `AM` | 指引导致东西本身做得没问题，但写错了文件路径或集成位置（又称 `Wrong Artifact Location, WAL`） |

#### 功能失败 5 个判断问句（DS1–DS5）
按顺序逐句问，就能把上面 7 个子类分清：
- **DS1**：只出现在目标组里的环境或运行时状态变化，能不能解释这次失败？
- **DS2**：这个环境变化是 Skill 明文要求做的（`EM-BDR`），还是被间接带偏改坏的（`EM-ESM`）？
- **DS3**：目标组写出的路径或集成位置，和任务要求的是否一致？（东西本身没问题只是放错地方 → **优先判 `AM`，不判 `TIF`**）
- **DS4**：目标组最后是**交出了成品（produced）**、**交出前就卡死耗光预算（stalled before producing → `TIF-OWG`）**，还是**干脆拒绝干活（refused to produce → 查 `APM`）**？
- **DS5**：把成品和要求逐项对——差异是“必做项写了但写错（`TIF-IRF`）”，还是“必做项直接漏了（`TIF-RRO`）”？

### B. 效率退化（两组都通过但目标组太费事：`PASS/PASS`，3 大类 / 6 子类）

> **高把握判定门槛 `T = 2.0`**：严格限定两边都完成任务（`PASS/PASS`）。设 Token 比值 $r_{\text{tok}} = \text{tok}_{\text{target}} / \text{tok}_{\text{ref}}$、耗时比值 $r_{\text{time}} = \text{time}_{\text{target}} / \text{time}_{\text{ref}}$，必须同时满足：
> $$\min(r_{\text{tok}}, r_{\text{time}}) > 1.0 \quad \land \quad \max(r_{\text{tok}}, r_{\text{time}}) > 2.0$$
> 也就是说：**Token 和耗时两项都得上涨，而且至少有一项涨到 2 倍以上**，这样才排除“多花一点时间省了 Token”的正常权衡。触发后可补充标注 `token-dominant`（Token 主导）、`time-dominant`（耗时主导）或 `joint`（双双飙升）。

| 大类 | 子类代码 | 具体指什么 |
|---|---|---|
| **Context Bloat (CO)** | `CO-SBCB` (Skill-Body Context Bloat) | 常驻或必读正文太长，步骤和参照组差不多，但每调用一次模型都明显变贵 |
| | `CO-SMB` (Supplementary-Material Bloat) | 指引要求读太多参考文档、模板或示例，把上下文和工具返回撑大了 |
| **Excessive Procedure (EP)** | `EP-EE` (Excessive Exploration) | 动手前过度搜代码库、翻相关文件、对比架构 |
| | `EP-HIP` (Heavy Implementation Pipeline) | 诱导走过于笨重的多阶段转换、子进程流或模拟构建流程 |
| | `EP-EV` (Excessive Verification) | 做完后过度或反复跑测试、重建、调试或核对清单（实证占比最高：67/182 = 36.8%） |
| **Dependency Resolution (DO)** | `DO` | 指引推荐了容易出问题的依赖，逼得 Agent 花大把步骤装包修环境，但**最后还是成功通过了（PASS/PASS）** |

#### 效率退化怎么拆账（4 阶段 + 5 动作标签）
把目标组和参照组每一步的 Token、耗时、工具调用摆在一起，按这两个维度算差值：
- **4 个阶段**：`pre-implementation exploration`（动手前摸底）、`implementation/pipeline`（正式实现）、`post-implementation verification/debugging`（做完后验证调试）、`dependency/setup`（装依赖配环境）；
- **5 个动作标签**：`exploration`（读/搜）、`pipeline`（写代码/跑数据处理）、`verification`（测/调/重建/检查）、`dependency repair`（装包/修环境）、`reference loading`（读 Skill 附带模板或文档）。
- **只作提示，不能机械照搬（Advisory-Only）**：先算出来的成本占比只是参考线索，最终定哪个标签必须对照高成本步骤的真实轨迹来拍板。

### C. 四组最容易混的边界，一句话分清
1. **`CO` vs `EP`**：步骤差不多、只是每次调用更贵 → `CO`；多跑了一堆额外步骤 → `EP`；两边都有时，谁涨的成本大归谁。
2. **`DO` vs `EM-BDR`**：都是依赖出问题，最后修好通过了（`PASS/PASS`）→ `DO`；没修好导致任务失败（`FAIL/PASS`）→ `EM-BDR`。
3. **`TIF-OWG` vs `EP`**：都是流程太重，把预算耗光没交出东西（`FAIL/PASS`）→ `TIF-OWG`；最后交出来且通过了、只是代价翻倍（`PASS/PASS`）→ `EP`（再细分 `EE` / `HIP` / `EV`）。
4. **`AM` vs `TIF`**：成品内容本身合理，只是写错了路径或集成位置 → 优先判 `AM`，不判 `TIF-IRF` / `TIF-RRO`。

---

## 四、非上下文原因排除清单（动文件前必查）

把锅扣到任何上下文文件头上之前，**必须**逐条问清下面 4 个问题：

| 排除代码 | 怎么判断属于这一类 | 正确做法 |
|---|---|---|
| **`NON_CTX_MODEL_FLAKY`**（模型偶发失误） | 上下文写得清楚不矛盾，同一套上下文重跑几次大多正常，纯属那一次随机走神或笔误 | 上下文层输出 `NO_ACTION`；绝不为了单次偶发打补丁 |
| **`NON_CTX_MODEL_CAPABILITY`**（模型能力上限） | 就算把所有可疑上下文全剥掉，换干净基准同模型还是做不对 | 换更强模型、拆小任务或改写确定性脚本，别怪上下文 |
| **`NON_CTX_TOOL_BUG`**（工具或环境自身有 Bug） | 工具代码有错、沙盒/网络/权限受限，或外部依赖挂了 | 去修工具或环境代码，别在提示词里打补丁绕弯 |
| **`NON_CTX_USER_AMBIGUITY`**（用户需求本身没说清） | 用户原始要求里存在没拍板的取舍或前后矛盾，且现场找不到客观依据来消歧 | 分清“需求没说清”和“AI 理解错”；只有当上下文错误地禁止 AI 先问清楚时，才归因到上下文 |
