# 阶段四：并行验收——端到端测试 ∥ Change Review 执行指导

在阶段三全部 Cx 编码提交完成后，由主控在**同一轮并行派发**两个独立 Subagent，基于同一批冻结的代码提交，同时完成：

- **轨道 A：端到端测试（E2E Testing）**——以真实用户视角走通目标路径与异常边界（遵循 [step4a-e2e-test.md](step4a-e2e-test.md)）
- **轨道 B：Change Review（变更审查）**——与 E2E 各查各的盲区、互不替代，从「改得准不准（目标）/ 守不守规矩（规范）/ 联动全不全（空间）/ 上得去回得来吗（时间）」四个方面审视整批改动自身的合理性与项目约束符合度（遵循 [step4b-change-review.md](step4b-change-review.md)）

> **核心原则**：
> 1. **双轨必须并行启动**：两个轨道均不修改业务代码，共享同一冻结快照，必须在同一轮同时派发，**不得**先串行等一方结束再启动另一方。
> 2. **独立视角**：严禁主控以「编码时已经看过 / build 通过」替代独立 Subagent 验收。
> 3. **权责清晰**：Subagent 只负责验证/审查并交付带证据的结论；代码修复、重新提交与最终裁决统一归主控。

---

## 第一步：冻结快照与准备派发包

在派发两个 Subagent 前，主控先确认当前变更快照已冻结：

1. **确认工作区干净**：对 `tasks.md` 登记的每个实际工作目录 `workDir`（原仓或新建的 worktree）执行 `git -C <workDir> status --short` 与 `git -C <workDir> branch --show-current`，确保位于正确的特性开发分支且没有未提交的源码改动或误生成的临时文件。
2. **提取本轮变更范围**：从 `tasks.md` 的「执行工作区与分支登记」表汇总每个涉改仓的 `workDir`、特性分支、基线起点 commit（`<baseCommit>`，即目标合入分支起点）到当前最新 `HEAD` 的提交范围（`base..head`）及完整 commit hash 列表，确保双轨面向完全一致的冻结版本。
3. **按轨道裁剪上下文包**（各自只拿本轨道必需信息，避免上下文污染）：
   - **轨道 A（端到端测试）输入包**：
     - 指导文件：`workflow/step4a-e2e-test.md`
     - `change-plan.md` 路径（重点：改造目标、各 Cx 自测用例、分批端到端测试路径）
     - 目标仓 `AGENTS.md` 中的本地运行 / 端到端测试指引（启动命令、入口地址、环境依赖）
     - 本轮涉改仓的实际工作目录 `workDir`（若新建了 worktree 必须指明在 worktree 中运行测试）与变更功能摘要
   - **轨道 B（Change Review）输入包**：
     - 指导文件：`workflow/step4b-change-review.md` 与 `references/代码风险信号.md`
     - `change-plan.md` 路径与原规范（`design.md` 或需求原文）路径
     - 目标仓 `AGENTS.md` 路径（及涉改模块专项规范/规则路径，用于「先拉清单，再看 diff」）
     - `tasks.md` 路径（含分支与工作目录登记、所有 Cx 对应 commit hash 及编码阶段顺手记下的风险线索）
     - 各涉改仓的 `workDir`、目标合入分支、特性分支及精确提交范围（`<baseCommit>..HEAD` / commit 列表）

---

## 第二步：同一轮并行派发双轨 Subagent

主控在**同一次工具调用回合**中同时发起以下两个独立 Subagent（只传冻结输入包，不注入主控的自我辩解或乐观假设）：

### 轨道 A 派发 Prompt 模板（端到端测试）

```markdown
请严格阅读并遵循 `.cursor/skills/i-spec-feature/workflow/step4a-e2e-test.md` 执行本轮变更的端到端测试。

## 冻结输入
- change-plan.md 路径：{change_plan_path}
- 实际工作目录（workDir，若为 worktree 须在此目录启动并验证）及变更摘要：{workdir_and_change_summary}
- 仓库运行与测试指引：{e2e_guide_from_agents_md_or_none}

## 约束
- 以真实用户视角完整走通目标路径与关键异常/边界路径，采集客观实测证据。
- 不得修改任何业务源代码；临时验证脚本或测试数据在结束前清理干净。
- 客观不可得的外部环境/依赖请诚实标定，绝不伪造通过。
- 按 step4a-e2e-test.md 规定的固定格式返回报告。
```

### 轨道 B 派发 Prompt 模板（Change Review）

```markdown
请严格阅读并遵循 `.cursor/skills/i-spec-feature/workflow/step4b-change-review.md` 与 `.cursor/skills/i-spec-feature/references/代码风险信号.md`，以 **Change Review** 心智（而非局部 Code Review）对本轮完整变更集执行独立审查。

## 冻结输入
- 原规范 / 需求输入：{spec_or_ticket_path}
- change-plan.md 路径：{change_plan_path}
- 目标仓 AGENTS.md 及专项规范路径：{target_agents_and_rules_paths}
- tasks.md 路径（含分支与工作目录登记、commit 清单与编码期风险线索）：{tasks_path}
- 涉改仓 workDir、目标合入分支、特性分支及 commit 范围：{workdir_branch_and_commit_ranges}

## 约束
- 严格只读审查，不得修改任何文件。
- 审查对象是「这批改动合起来是否合理、是否满足需求和项目全部硬约束」，须按 step4b-change-review.md 的五步顺序（先拉清单再看 diff、按架构层级读净改动、挑出公共约定往外追一层引用、四句极端场景追问、只管分内事拿证据和后果说话）覆盖目标/规范/空间/时间四个方面。
- 明确按严重程度区分 `P0`（阻断交付）、`P1`（非阻断提醒）与 `P2`（既有风险信号），同时为每条问题标明问题层级（`DESIGN` 系分设计 / `PLAN` 变更规划 / `CODE` 代码实现 / `LEGACY` 既有历史）及对应的建议处理方案。
- 按 step4b-change-review.md 规定的固定格式返回报告。
```

---

## 第三步：双轨结果汇聚与裁决

等待两个 Subagent **全部返回**后，主控统一汇总裁决，将全部发现归入四类：

| 分类 | 来源判定 | 主控动作 |
| ---- | -------- | -------- |
| **系分设计 / 变更规划级缺陷（CRITICAL）** | 任一轨道发现问题层级为 `DESIGN`（数据存储结构、核心算法/状态机、产品接口组织等上游系分设计有缺陷或规范自相矛盾），或 `PLAN`（`change-plan.md` 落点/拆批/联动有结构性错误，无法靠代码层补丁修复） | 立即停止自动修代码，按 `step3-execute-loop.md` 的 CRITICAL 模板写入 `tasks.md` 并 yield，等待回退修正系分设计或 `change-plan.md` 后再继续，严禁在代码里硬打补丁掩盖 |
| **代码实现阻断项（P0 / E2E Blocker）** | E2E 的 `FAIL` / 严重体验卡点；或 Change Review 中层级为 `CODE`（或已确认的 `PLAN` 明确补漏）的 `P0` 阻断项（条款/Cx 漏实现、行为走样、调用方/上下层契约断开、鉴权/数据安全隐患、无法安全上线或无法回滚） | 进入第四步：主控直接修代码并并行复验闭环 |
| **非阻断提醒 / 体验瑕疵（P1 / Friction）** | E2E 的轻微非阻断文案/反馈瑕疵、环境客观不可得项；Change Review 的 `P1` 非阻断提醒 | 评估是否低成本顺手连带处理；若不修，须如实记录入阶段五报告 |
| **既有代码风险信号（P2 / LEGACY）** | Change Review 整理确认的 `P2` 既有系统风险信号（`LEGACY` 层，吸收阶段三编码期线索） | **只记录、不修复、不扩散范围**，原样汇总至阶段五报告「代码风险信号」节，建议后续单开技术债/重构任务处理 |

---

## 第四步：修复与并行复验闭环（仅当存在 Blocker 时）

若汇聚后存在任意 `Blocker`，主控执行以下闭环：

1. **统一统筹修复**：先通盘看完双轨全部 Blocker（防止修 E2E 撞坏 Change Review 关注的契约，或重复改同一处），在对应 `workDir`（特性开发分支所在目录）内完成最小且根因性的修复。
2. **编译自洽校验**：在对应 `workDir` 执行目标仓 `AGENTS.md` 中的构建命令，确保编译通过。
3. **独立修复提交**：按与阶段三一致的 commit 规范在 `workDir` 提交，并在 `tasks.md` 末尾新增/追加「验收修复提交」小节记录 `(WorkDir: {workDir}, Branch: {featureBranch}, Commit: {hash}, 修复项: ...)`：

   ```bash
   git -C <workDir> add {本次修复范围内的文件}
   git -C <workDir> commit -m "$(cat <<'EOF'
   reqId: <iterationId>-<reqId>

   fix(scope): 修复验收阻断项 - <简述> [verify-fix]
   EOF
   )"
   ```

4. **并行增量复验**：修复提交完成后，再次**在同一轮并行派发**双轨 Subagent 做增量复验（传入原报告摘要 + 新增修复 commit 范围）：
   - **轨道 A（E2E）**：重测全部曾失败的场景 + 受修复波及的核心主路径回归；
   - **轨道 B（Change Review）**：复核新增修复 commit 是否真正闭环原 `P0` 阻断项、有没有扯断别处联动或顺手带入计划外改动。
   - 若某一轨道本次修复完全不涉及其关注面（例如仅修正文档/注释且轨道 A 已全 PASS），须在汇报中明示跳过理由；只要改动了运行期代码、配置或契约，**双轨均须并行复验**。

5. **止损门控**：同一阻断项累计修复并复验失败 **≥ 3 次**，立即停止自动循环，将完整失败轨迹与双轨证据写入 `tasks.md` 阻断说明并 yield 请求人工介入。

---

## 完成判定

- [ ] 轨道 A（端到端测试）与轨道 B（Change Review）均已完成，且为并行执行
- [ ] 无未解决的 CRITICAL 或 Blocker 项
- [ ] 所有验收修复均已以独立 commit 落盘并写入 `tasks.md`，工作区无脏文件与残留临时测试脚本
- [ ] 已整理好双轨最终结论、实测证据与风险信号清单 → 进入阶段五（[step5-execute-report.md](step5-execute-report.md)）
