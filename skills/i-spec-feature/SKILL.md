---
name: i-spec-feature
description: |
  WHAT：给定「规范文档（i-spec-design 产出 design.md）」或「feature 直达需求工单」，结合当前系统现状，**一次性**产出充分的 `change-plan.md`，按计划落地为有序 git 提交，并**并行执行端到端测试与 Change Review**形成交付闭环。
  WHEN：当 i-spec-design 已产出 design.md，或 feature 类工单可直接编码时启用。
iterationStages:
  - PLANNING
  - EXECUTION
skillKind: stage-bound
---

# i-spec-feature：规范差距分析 → 变更清单 → 代码落地 → 并行验收

本技能整合**规划阶段（一次性产出 change-plan.md）**与**执行阶段（按 plan 提交代码 → 并行执行端到端测试 ∥ Change Review → 收尾报告）**两个完整闭环。

## 核心约束

1. **PLANNING 必须完全收敛**：所有落点、字段名、设计决策必须在规划阶段确定；EXECUTION 不再做设计探索；EXECUTION 一旦发现 plan 留白，立即按 CRITICAL 流程阻断。
2. **开发分支与 Worktree 隔离**：若用户未显式说明，默认开发新特性**必须基于该特性完成后要合入的目标分支** checkout 出新的特性分支；若目标仓库当前所在分支不是该合入分支（或工作区存在未提交改动），**严禁在原目录强行切换分支**，必须使用 `git worktree` 新建独立工作树开发。
3. **编码与验收分离，双轨并行**：阶段三（编码与提交循环）仅做实现编码 + `build` 编译自洽校验，不在单条 Cx 提交中混写测试；全部 Cx 提交完成后，在阶段四由主控**同时并行派发**「端到端测试（E2E）」与「Change Review」两个独立 Subagent 完成验收闭环。
4. **Change Review 思路（别只盯单行代码）**：与端到端测试各查各的盲区、互不替代——把整批提交合起来看作对线上系统的一次整体改动，从**目标（改得准不准、克不克制）、规范（守不守规矩、融不融入项目与安全红线）、空间（联动全不全、运行暗角稳不稳）、时间（老数据与滚动发版兼容、能不能安全回滚）**四个方面审视变更本身合不合理；阻断项回流修复并复验，路过发现的旧系统风险信号只记录、不扩散修复。

## 边界外约定（上游负责拆分）

单次 `i-spec-feature` 调用仅处理**一个独立子需求**。当一个完整需求横跨多个独立范围（如同时涉及多个互不重叠的子系统）时，调用方先**拆为多个 reqId**，每个 reqId 对应独立的 `design.md` / `change-plan.md` / `change-execute` 产物。本技能**不**做切片、**不**做并行编排、**不**做跨需求合并。

> **调度兼容说明**：本 skill 支持由 `iteration-ctl tick` / `dispatch` 在 `PLANNING` 或 `EXECUTION` 阶段派发；也支持直接 `@i-spec-feature` 调用。若没有迭代上下文注入，则按线性流程执行。

## 工作流程（主控 Agent 调度模式）

> **任务阶段规划**：使用 TodoWrite 按下方五个阶段创建待办项，每阶段一项，名称与顺序与本文档一致，**不得跳过或合并**。

---

### 阶段一：规范对齐与规划生成（PLANNING）

**执行模式**：在迭代规划阶段，即 `PLANNING` 阶段，主控执行
**输入**：

- 调度器注入的 `iterationId`、`reqId`、`workItemId`、`currentRoundId`、`skillName`
- 规范文档（`design.md`）/ 需求工单 + 工作区仓库范围 + 目标仓 `AGENTS.md`
  **目标**：一次性吃透规范、检索系统现状、决策落点，直接产出最终的 `change-plan.md`，无中间产物。
  **执行指引**：执行到本步骤时，**必须**阅读 [workflow/step1-plan.md](workflow/step1-plan.md) 作为指导。
  **预期产出**：`change-plan.md` 已写入约定路径，且通过自检 Checklist。完成后立即结束当前 agent 调用，并在最终响应末尾输出 `[stage-yield] stage=PLANNING artifact=<路径>`。

---

### 阶段二：执行前场准备（EXECUTION）

**执行模式**：在迭代执行阶段，即 `EXECUTION` 阶段，主控执行
**输入**：

- 调度器注入的 `iterationId`、`reqId`、`workItemId`、`currentRoundId`、`skillName`
- 规划阶段产出 `change-plan.md`、目标仓库 `AGENTS.md`
  **目标**：加载构建/commit/分支规范，按约束准备特性开发分支（当前仓不在目标合入分支或工作区不干净时新建 `git worktree`），构建（或恢复）`tasks.md`，确定执行起点（首次 / 续跑）。
  **执行指引**：执行到本步骤时，**必须**阅读 [workflow/step2-execute-init.md](workflow/step2-execute-init.md) 作为指导。
  **预期产出**：各涉改仓的特性开发分支与实际工作目录（原仓或新建 worktree）已就绪并登记于 `tasks.md`；续跑模式下已确认 git 状态一致；commit 头部模板已加载。

---

### 阶段三：编码与提交循环（EXECUTION）

**执行模式**：在迭代执行阶段，即 `EXECUTION` 阶段，主控执行
**输入**：`tasks.md` 与各项目录代码
**目标**：严格按任务列表执行 编码 → 编译自洽 → pre-commit 校验 → Commit → 更新 tasks.md，循环至所有任务完成。每条 commit 的 message **第一行必须**为 `reqId: <iterationId>-<reqId>`。
**执行指引**：执行到本步骤时，**必须**阅读 [workflow/step3-execute-loop.md](workflow/step3-execute-loop.md) 作为指导。
**预期产出**：所有 Cx 已带 commit 记录；遭遇设计冲突时按 CRITICAL 流程阻断、yield。

---

### 阶段四：并行验收——端到端测试 ∥ Change Review（EXECUTION）

**执行模式**：在 `EXECUTION` 阶段，主控于**同一轮并行派发**两个独立 Subagent（轨道 A 端到端测试 ∥ 轨道 B Change Review），回收结果后由主控汇总裁决与闭环修复
**输入**：

- 冻结的本轮提交快照（`tasks.md` 含全部 commit hash 与编码期风险线索）
- `change-plan.md`、原规范（`design.md` / 需求原文）、目标仓 `AGENTS.md`
  **目标**：同时完成真实用户视角的端到端行为验证与系统级 Change Review；若存在阻断项则统一修复、以独立 commit 提交并并行增量复验，直至双轨均无阻断项。
  **执行指引**：执行到本步骤时，**必须**阅读 [workflow/step4-verify-and-review.md](workflow/step4-verify-and-review.md) 作为主控指导；轨道 A 遵循 [workflow/step4a-e2e-test.md](workflow/step4a-e2e-test.md)，轨道 B 遵循 [workflow/step4b-change-review.md](workflow/step4b-change-review.md)。
  **预期产出**：双轨均已完成且无未解决阻断项；所有验收修复已独立提交并记录于 `tasks.md`；工作区干净无临时残留。

---

### 阶段五：收尾报告（EXECUTION）

**执行模式**：在迭代执行阶段，即 `EXECUTION` 阶段，主控执行
**输入**：执行完成后的 `tasks.md`、阶段四端到端测试结论与 Change Review 结论（含代码风险信号）
**目标**：生成结构化的执行与验收报告，全流程结束。
**执行指引**：执行到本步骤时，**必须**阅读 [workflow/step5-execute-report.md](workflow/step5-execute-report.md) 作为指导。
**预期产出**：`{workspaceRoot}/.iteration/recordings-execute/[<reqId>] <summary>.md` 写入完成。完成后立即结束当前 agent 调用，并在最终响应末尾输出 `[stage-yield] stage=EXECUTION artifact=<路径>`。

---

## 全局注意事项

1. **严格遵守阶段顺序**，禁止跳过；阶段内自检与阶段四并行双轨验收均不可绕过。
2. **PLANNING 阶段必须收敛**所有落点、字段名、设计决策；不得把模糊要求转交 EXECUTION。
3. MUST 类条款**必须 100% 有变更条目覆盖**或显式标注「不适用：原因」；发现遗漏立刻补条目。
4. **严禁直接提交到合入主干或错切原仓现场**：未说明时一律基于目标合入分支 checkout 新特性分支；原仓当前分支不是目标合入分支（或存在未提交改动）时必须新建 `git worktree` 开发，后续编码、提交、端到端测试与 Change Review 全部在该 worktree 中执行。
5. 阶段三编码循环**严禁**穿插测试代码或单测；行为验证统一在阶段四以真实用户视角端到端测试执行，并与 Change Review **同时并行**推进。
6. **粒度留白须显式声明**：原则上极少出现；凡有意授权 EXECUTION 自行决策的点，必须用「粒度留白（已授权）」格式标注，否则视为 plan 设计缺陷。
7. **超大需求**由调用方提前拆为多个独立 reqId，各自产出 design、plan 和 execute 制品。
