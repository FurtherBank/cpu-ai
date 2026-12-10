# 阶段二：执行前场准备 执行指导

将 PLANNING 阶段产出的 `change-plan.md` 转换为可执行的 `tasks.md`，并在续跑情况下校验状态一致性，避免重复提交、重复 migration 等不可逆副作用。

> **前置假设**：PLANNING 已收敛所有探索与粒度，本阶段及之后**不再做代码探索**，直接以 `change-plan.md` 为唯一蓝图。

---

## 第一步：加载规范与上下文

读取目标仓库 `AGENTS.md`，提取并记录：

- 构建命令（`go build ./...` / `npm run build` / `tsc --noEmit` 等，仅用于阶段三编译自洽性兜底）
- **Commit message 规范**（格式模板、scope 取值范围）
- **分支与合入规范**（默认目标合入分支如 `main`/`develop`、特性分支命名约定、worktree 路径及依赖初始化约定）
- Migration 工具与目录约定（若 plan 含 DDL 类 Cx）
- 依赖安装方式
- **本地运行与端到端测试指引**（启动命令、入口地址、环境/账号依赖，供阶段四端到端测试使用）

从迭代上下文读取 `iterationId` 与本次 `reqId`，组装 commit 头部模板：第一行**必须**为 `reqId: <iterationId>-<reqId>`（线性回退场景由用户显式提供）。

---

## 第二步：判断执行模式

在 plan 目录下检查 `tasks.md` 是否已存在并含 `[x]` 项：

- **不存在 / 全部未勾**：进入「**首次执行**」（依次执行第三步准备开发分支/worktree、第四步构建 `tasks.md`）。
- **存在且有勾选项**：进入「**续跑模式**」（跳到第五步校验）。

---

## 第三步：开发分支与 Worktree 准备（首次执行，必须）

对 `change-plan.md` 中「本 plan 是否含改动 = 是」的每个涉改仓库，必须先确立隔离的开发分支与实际工作目录（`workDir`），**严禁直接在合入主干开发，也严禁强行切走原仓正在进行的其他分支现场**。所有 Git 操作只调用原生 `git` 子命令。

### 1. 确定「目标合入分支」（Target Merge Branch）

若用户未显式说明开发基线，默认按以下优先级确定该特性完成后将合入的目标分支（不可凭空猜测）：

1. 用户指令 / 上游调度 / `change-plan.md`「工作区仓库范围」中显式指定的合入分支；
2. 目标仓库 `AGENTS.md` 中约定的默认合入分支（如 `main`、`master`、`develop` 或迭代集成分支）；
3. 仓库远端默认分支：执行 `git -C <repoDir> symbolic-ref --short refs/remotes/origin/HEAD`（去除 `origin/` 前缀；无 remote 时检查本地主干分支）；
4. 若仍无法唯一确定（例如同时存在多条活跃集成分支且无规范说明），**先向用户确认目标合入分支**后再继续。

确定目标合入分支 `<targetBranch>` 后，若有 remote 且可达，先拉齐基线引用（不改动工作区）：

```bash
git -C <repoDir> fetch origin <targetBranch>
```

记基线引用 `<baseRef>` 为 `origin/<targetBranch>`（若无 remote 或远端无该分支，则为本地 `<targetBranch>`），并记录其精确起点 commit：`git -C <repoDir> rev-parse <baseRef>`（供阶段四 Change Review 作为 diff 基准）。

### 2. 确定特性开发分支名

优先遵循目标仓 `AGENTS.md` 的分支命名规范；若未约定，默认使用 `feat/<reqId>-<short-slug>`（无 `reqId` 时用 `feat/<short-slug>`）。

### 3. 检查当前仓状态：直接 Checkout vs 新建 Worktree

检查原仓库当前分支与工作区状态：

```bash
git -C <repoDir> branch --show-current
git -C <repoDir> status --short
```

严格按以下分支决策：

- **情况 A（当前分支正是 `<targetBranch>` 且工作区完全干净）**：
  - 可在原仓库目录直接基于 `<baseRef>` 创建并切换到特性分支：
    ```bash
    git -C <repoDir> checkout -b <featureBranch> <baseRef>
    ```
  - 记 `workDir = <repoDir>`，`是否新建 Worktree = 否`。
- **情况 B（当前分支不是 `<targetBranch>`，或虽是 `<targetBranch>` 但工作区存在未提交改动/未跟踪文件）**：
  - **禁止**在原目录执行 `git checkout` 切换分支（避免破坏或污染原目录正在进行的工作）；
  - **必须基于 `<baseRef>` 新建独立 `git worktree`** 进行开发：
    ```bash
    git -C <repoDir> worktree add -b <featureBranch> <worktreePath> <baseRef>
    ```
  - `<worktreePath>` 选址：优先遵循目标仓 `AGENTS.md` 约定；未约定时放在与原仓同级目录 `../<repoName>-wt-<slug>`（绝不放在原仓目录内部，避免被主仓 git 或构建工具扫描）。
  - 记 `workDir = <worktreePath>`，`是否新建 Worktree = 是`。
  - 若项目需要独立安装依赖或复制本地忽略配置（如 `.env`），按目标仓 `AGENTS.md` 依赖安装方式在 `workDir` 中就绪。

> **约束**：一旦采用 worktree，后续阶段三（编码/编译/提交）、阶段四（端到端测试 ∥ Change Review）及阶段五报告均以 `workDir` 为实际操作目录，不再触碰原仓工作区。

---

## 第四步：构建 tasks.md（首次执行）

完整读取 `change-plan.md`，将每个 Cx 条目映射为 `tasks.md` 中的一个任务项。文件头部**必须登记各涉改仓的分支与工作目录信息**，每个任务项包含：

- **归属仓库与工作目录**（取自上方登记表的 `workDir`）
- **交付物文件路径**（具体到文件；DDL 类 Cx **显式标注**「创建 migration 文件，不执行迁移」）
- **依赖前置 Cx**（来自分批计划的顺序）

**模板**：

```markdown
# 执行任务清单 (Tasks)

来源：change-plan.md（{plan 路径}）

## 执行工作区与分支登记

| 原始仓库路径 | 目标合入分支 | 基线起点 Commit | 特性开发分支 | 实际工作目录（workDir） | 是否新建 Worktree |
| ------------ | ------------ | --------------- | ------------ | ----------------------- | ----------------- |
| {repoDir}    | {targetBranch} | {baseCommit}  | {featureBranch} | {workDir}            | 是 / 否           |

## Batch 1（C1~C4）

- [ ] C1: {动作} {对象}
  - 仓库/工作目录: {workDir}
  - 交付物: {文件路径或 migration 文件路径}
  - 说明: {若为 DDL 则标注"创建文件，不执行迁移"}
  - 依赖: 无
- [ ] C2: ...
  - 依赖: C1

## Batch 2（C5~C9）

...
```

**自检（首次执行）**：

- [ ] 每个涉改仓均已确认目标合入分支并基于该分支创建了特性开发分支（非对应分支或工作区不干净时已新建 worktree）
- [ ] `tasks.md` 头部已完整登记目标合入分支、基线起点 commit、特性开发分支与实际工作目录 `workDir`
- [ ] 每个 Cx 在 `tasks.md` 中有对应项，无遗漏
- [ ] 每项含**工作目录**与**文件路径**，无「待确认」「参考现有实现」「粒度留白」等模糊词
- [ ] 任务项中**不出现**编写测试代码、运行单测/集成测试的要求（端到端测试统一在阶段四与 Change Review 并行执行）

**完成判定**：分支/worktree 与 `tasks.md` 均已就绪 → 进入阶段三。

---

## 第五步：续跑状态校验（续跑模式）

读取 `tasks.md` 头部的「执行工作区与分支登记」表，记录各涉改仓的 `(repoDir, workDir, featureBranch)`、所有打勾项的 `(workDir, commitId)` 列表与第一个未勾选项（续跑起点）。

对每个涉改仓的 `workDir` 与每条已勾选项执行状态一致性验证：

```bash
git -C <repoDir> worktree list                 # 确认已有 worktree 状态
git -C <workDir> branch --show-current         # 确认当前分支与 featureBranch 一致
git -C <workDir> show <commitId> --name-only   # 确认 commit 真实存在
```

**处理结果**：

- **全部一致**：续跑起点已确定，进入阶段三（跳过第三、四步）。
- **`workDir` 所在分支不是预期的 `<featureBranch>`**：
  - 若 `workDir` 工作区干净且本身就是为本次特性专设的 worktree，可执行 `git -C <workDir> checkout <featureBranch>` 后重新验证；
  - 若 `workDir` 为原仓且当前正停留在其他分支或存在未提交改动：**禁止强切**，检查 `git -C <repoDir> worktree list` 中是否已挂载 `<featureBranch>`；若未挂载则执行 `git -C <repoDir> worktree add <worktreePath> <featureBranch>` 并在 `tasks.md` 中更新 `workDir` 后重新验证。
- **commit 不存在（分支已对）**：**立即停止**，输出不一致详情，等待人工介入；**绝不**自行重跑已勾选任务（会产生重复提交、重复 migration 文件等不可逆副作用）。

> **关键约束**：`tasks.md` 的勾选是**意图记录**，`git log` 是**事实**——两者都需要确认，缺一不可。发现不一致时绝不能以「重跑已勾选任务」来自愈。

**完成判定**：所有打勾项的 commit hash 均已通过 `git show` 验证；各涉改仓的 `workDir` 与特性开发分支已确认正确 → 进入阶段三。
