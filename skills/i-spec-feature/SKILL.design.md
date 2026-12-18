> **声明**：该文档为本 skill 的**设计规范**，用于指导技能本身的迭代。技能正文（`SKILL.md`）及执行本 skill 时，禁止参照本文档内容。

---

# i-spec-feature · Skill Design

> **路径根**：下文凡 `.iteration/` 路径均相对于 **Cursor 工作区根目录** `{workspaceRoot}`（studio 多仓顶层，与根级 `AGENTS.md`、`.cursor/` 同级），非各子项目 Git 根。

> 依据：[任务步骤四要素推导方法论](../../archive/skills/s-workflow-sop/references/task-step-schema.md)

---

## 一、输入信息 (Input)

### 硬依赖（必须入参）

| #   | 信息                                                                 | 来源                                                                                      | 备注                                             |
| --- | -------------------------------------------------------------------- | ----------------------------------------------------------------------------------------- | ------------------------------------------------ |
| 1   | 规范文档（`design.md`，i-spec-design 产出）/ feature 需求工单        | 上一阶段制品；feature 直达路径来自 `i-todo` / `i-dima-resolve`                            | **rfc 路径必须；feature 直达路径以工单原文替代** |
| 2   | 改造目标描述（一句话）                                               | 从 design.md 中提取 / feature 需求原文 / 编排层注入                                       | 必须                                             |
| 3   | 目标仓库路径（主承载仓，相对工作区根）                               | 编排层注入                                                                                | 必须                                             |
| 4   | 工作区仓库范围基础声明                                               | RFC：`design.md`「工作区与仓库范围」专节；feature：与条目 3 一致的主仓声明 + 是否允许跨仓 | 必须                                             |
| 5   | 迭代上下文（`iterationId`、`reqId`、`workItemId`、`currentRoundId`） | 调度器注入                                                                                | EXECUTION 阶段必须，PLANNING 阶段必须            |

> **feature 直达路径说明**：通过 `i-todo` 直接创建的 feature 类需求，不经过 `i-spec-design`，因此无 `design.md`。此场景下需求描述原文即作为「规范文档」的代替输入；`change-plan.md` 产出格式不变。

### 软上下文（按需索引）

| #   | 信息                                    | 获取方式                                                                                                                                                         |
| --- | --------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| A   | 仓库 `AGENTS.md`                        | 主控读取，确认搜索边界、构建命令、commit 规范、分支与合入/worktree 规范、migration 工具、目录约定及本地端到端运行/测试指引                                      |
| B   | DB migration / DDL 文件目录             | 主控定向搜索数据库相关目录                                                                                                                                       |
| C   | 接口/路由定义文件                       | ripgrep / SemanticSearch                                                                                                                                         |
| D   | 服务间依赖配置（go.mod / package.json） | 主控读取对应文件                                                                                                                                                 |
| E   | 「粒度」概念参考                        | `references/粒度定义.md`                                                                                                                                         |
| F   | 代码风险信号参考                        | `skills/i-spec-feature/references/代码风险信号.md`                                                                                                              |
| G   | 各阶段指导文件                          | `workflow/step1-plan.md`、`workflow/step2-execute-init.md`、`workflow/step3-execute-loop.md`、`workflow/step4-verify-and-review.md`（含 `step4a-e2e-test.md`、`step4b-change-review.md`）、`workflow/step5-execute-report.md`（按需读取，到达对应阶段时再读） |

---

## 二、目标职责 (Goal)

**状态变更 (Delta)**：
将「一份描述理想终态的规范文档（design.md）/ feature 需求 + 当前系统现状」推进到「一份结构化、可追溯、置信度标注的 `change-plan.md`，按 plan 完成全部代码变更落地为有序 git 提交，并经**端到端测试 ∥ Change Review 并行验收**收敛无阻断项的交付状态」。

**完成判定 (Done Predicate)**：

**PLANNING 阶段（产出 change-plan.md）**：

- P1. `change-plan.md` 已写入 `{workspaceRoot}/.iteration/recordings-plan/[<reqId>] <needName>/change-plan.md`
- P2. 文件含：改造目标（规范原文直接引用）/ 工作区仓库范围（基础声明）/ 现状背景 / 五层变更清单（DB / API / 服务 / 配置 / 数据迁移；即使某层为空也显式说明）/ 覆盖度矩阵 / 分批执行计划
- P3. 每条变更条目有：全局唯一 ID（Cx）/ 四态类型（新增/修改/保留+扩展/冲突重写）/ 规范条款 ID 引用 / 置信度标注 / **每条至少 1 主流程 + 1 异常/边界 自测用例**
- P4. 规范中所有 MUST 类条款均有变更条目覆盖（双向追溯已通过）；反向无孤立 Cx
- P5. 无任何变更条目描述含「待确认」「参考现有实现」「相关逻辑」等模糊词（除显式标注「粒度留白（已授权）」的条目外）
- P6. 影响要改什么的技术决策（包括 prompt 骨架、触发条件、集成方式等「实现设计类」条款）已在本 skill 内完全确定，**未转移给 EXECUTION**
- P7. 分批计划中每批有明确的批次结束状态描述；含预发/发布的批次均有前置、灰度方案、回滚方案

**EXECUTION 阶段（按 plan 落地代码 + 并行验收）**：

- E1. 所有涉改仓均已基于「目标合入分支」checkout 独立特性开发分支（若原仓当前分支不符或工作区不干净，已通过新建 `git worktree` 隔离开发），且在 `tasks.md` 头部完整登记
- E2. `tasks.md` 中所有 Cx 条目均勾选完成，每条附「工作目录 + 特性分支 + commit hash」；验收修复（若有）以独立 commit 记录在「验收修复提交」小节
- E3. 每条 commit message 第一行为 `reqId: <iterationId>-<reqId>`
- E4. 阶段四**端到端测试**与 **Change Review** 已由主控并行派发独立 Subagent 在 `workDir` 内执行完成，且无未解决的 E2E `BLOCKER` 或 Change Review `P0` 阻断项（客观环境不可得项须诚实标注）
- E5. 发布前置 Checklist 已全部核对通过（与阶段四验收不重复），收尾报告 `{workspaceRoot}/.iteration/recordings-execute/[<reqId>] <summary>.md` 已写入，包含五节：①分支与提交清单；②端到端测试结论；③Change Review 结论；④代码风险信号；⑤发布前置核对清单
- E6. 阶段三实现提交**未**混入 `*_test.*` / `**tests**/**` 类测试文件，阶段四结束后工作区无残留临时验证脚本
- E7. 未发生 CRITICAL 阻断（若有则状态为「已 yield 等待人工介入」）

**不做什么（Negative Prompts）**：

- 本 skill **不重新讨论规范**——规范是 i-spec-design 的已定产物，不在本 skill 内修改
- **不做需求切片**——超大需求由 `i-todo` / `i-dima-resolve` 在入轨时拆为多个 reqId，本 skill 单次只处理一个独立子需求
- **不决定具体实现细节**（索引大小、TTL 值、变量命名风格等，除「粒度留白（已授权）」显式声明的开放点外）——只决定「要建什么、改什么」的存在性与职责边界
- **阶段三编码循环不混写测试、不穿插重度审查**——运行时验证统一在阶段四以真实用户视角端到端测试完成，并与 Change Review 并行执行；PR 合并、预发/生产发布仍由下游发布流程负责

---

## 三、工作依据 (Guidance)

### 流程规范依据

| 阶段                                                 | 指导文件                                                                                   |
| ---------------------------------------------------- | ------------------------------------------------------------------------------------------ |
| 阶段一：规范对齐与规划生成（PLANNING）               | `workflow/step1-plan.md`                                                                   |
| 阶段二：执行前场准备（EXECUTION）                    | `workflow/step2-execute-init.md`                                                           |
| 阶段三：编码与提交循环（EXECUTION）                  | `workflow/step3-execute-loop.md`                                                           |
| 阶段四：并行验收——端到端测试 ∥ Change Review（EXECUTION） | `workflow/step4-verify-and-review.md`（轨道 A `step4a-e2e-test.md` ∥ 轨道 B `step4b-change-review.md`） |
| 阶段五：发布前置核对与收尾报告（EXECUTION）          | `workflow/step5-execute-report.md`                                                         |

### 方法论依据

**阶段演进（11 阶段 → 4 阶段 → 5 阶段并行验收）**：

- 历史版本曾将规划阶段拆为 7 步并设条件分阶段，重构后将规划收拢为单轮「读 → 想 → 写 → 自检」，保留充分性 Checklist，切片职责前置给调用方。
- 在 4 阶段基础上新增**阶段四：并行验收（端到端测试 ∥ Change Review）**：
  - 仅靠 `build` 编译自洽无法发现运行期交互卡点、跨层接缝断裂、契约偏航或上线/回滚隐患；
  - 审查心智从局部 **Code Review** 升级为与 E2E 正交互补的 **Change Review**（沿目标 / 规范 / 空间 / 时间四维 + 约束先行、契约锚点外追、反事实压力拷问等技法审视整组变更自身合理性），同时吸收编码期顺手记录的风险线索；
  - 端到端测试（用户黑盒行为视角）与 Change Review（系统变更白盒契约/影响面视角）均作用于同一冻结提交快照且不改业务代码，天然可由主控在同一轮**并行派发**独立 Subagent，以最短延迟完成互补验收。
- 设计冲突识别（CRITICAL）全程保留：阶段三或阶段四一旦确认问题源自 `change-plan.md` 自身缺陷，立即阻断并 yield，不靠硬打补丁掩盖设计错误。

**正常路径直觉**：

- PLANNING 必须**完全收敛**：所有落点、字段名、设计决策在 PLANNING 阶段确定，EXECUTION 不再做设计探索。
- 系统探索围绕条款索引**定向**进行（数据 / 接口 / 鉴权 / 实现范式四维度），不做全库扫描；以 migration 为数据真值，以路由注册根为接口真值。
- 技术决策的边界判断口诀：「如果选方案 A vs B 会导致 change-plan 中表名/字段名/接口名不同 → 必须本阶段决定」；只影响实现细节的留给 EXECUTION。
- 阶段三编码时只记轻量「风险线索笔记」，不做重度自审、不穿插测试；全部 Cx 提交冻结后，在阶段四**同时并行**启动端到端测试与 Change Review 两个独立视角，由主控统一裁决、闭环修复阻断项，非阻断既有风险信号仅记录不扩散。

**异常路径与陷阱**：

- 发现 MUST 类条款无覆盖：**立刻回到第四步 / Plan 自检** 补条目，不能仅在覆盖度矩阵里标「缺失」。
- 变更清单描述不够精确（如「token 要支持多类型」）：必须展开到「在 token 表新增 `token_type` VARCHAR(20) 字段」级别。
- 置信度低的条目：必须附**可执行的验证命令**（如 `rg "tenant_id" --type ts app/...`），不能写「需要再确认」。
- EXECUTION 续跑：`tasks.md` 的勾选是意图记录，`git log` 是事实——两者都需要确认；发现不一致**绝不**自行重跑已勾选任务（会产生重复提交、重复 migration 文件等不可逆副作用）。
- 开发分支与 Worktree 隔离：未显式指定时默认基于特性完成后要合入的目标分支 checkout 新特性分支；原仓不在该目标合入分支（或存在未提交改动）时，**绝不**在原目录强行 `git checkout` 破坏现场，必须 `git worktree add -b` 新建独立工作树开发。
- EXECUTION 发现 plan 留白或落点错误：**不修改任何代码**，按 CRITICAL 模板写入 tasks.md 后 yield 等待人工介入。

---

## 四、执行模式 (Execution Mode)

**判定结论：阶段一~三及阶段五由主控主导执行；阶段四由主控在同一轮并行派发两个独立 Subagent（端到端测试 ∥ Change Review）**

**判定依据**：

- 阶段一（PLANNING）：各「读 → 想 → 写 → 自检」步骤之间存在强上下文依赖链，主控在单轮长上下文中一次性产出最终 `change-plan.md` 即可，无需切分为多个 subagent。超大需求由上游拆为多个 reqId，切片职责**不在**本 skill 内承担。
- 阶段二~三（编码提交）：编码 → 编译自洽 → commit → tasks.md 更新 是严格的串行循环，必须由主控感知每个 commit 的状态才能驱动下一项任务，不适合委派 subagent。
- 阶段四（并行验收）：全部 Cx 提交冻结后，**端到端测试**与 **Change Review** 均需独立视角以避免编码者自证偏差，且两者互不改业务代码、输入互补，最适合由主控在同一轮**并行派发**两个只读/验证 Subagent，结果回流主控统一裁决、修复与并行复验。

**调用方式**：

**rfc 路径**（由编排层在 i-spec-design 产出 `design.md` 后触发）：

```
请按照 .cursor/skills/i-spec-feature/SKILL.md 执行规范差距分析与代码落地。

规范文档路径：{workspaceRoot}/.iteration/recordings-design/[<reqId>] <needName>/design.md
目标仓库路径：{repo_path}
改造目标：{一句话改造目标}
当前阶段：PLANNING / EXECUTION（由调度器注入）
```

**feature 直达路径**（由 `i-todo` 或 `i-dima-resolve` 在 feature 类型路由后触发）：

```
请按照 .cursor/skills/i-spec-feature/SKILL.md 执行变更规划与代码落地。

需求描述：{用户提供的 feature 需求原文，作为规范文档使用}
目标仓库路径：{repo_path}
改造目标：{从需求描述中提取的一句话目标}
当前阶段：PLANNING / EXECUTION（由调度器注入）
注：本次无 design.md，需求描述本身即为规范输入。
```

产出文件路径约定：

- PLANNING 制品：`{workspaceRoot}/.iteration/recordings-plan/[<reqId>] <needName>/change-plan.md`
- EXECUTION 中间状态：`{workspaceRoot}/.iteration/recordings-plan/[<reqId>] <needName>/tasks.md`
- EXECUTION 制品：`{workspaceRoot}/.iteration/recordings-execute/[<reqId>] <summary>.md`
