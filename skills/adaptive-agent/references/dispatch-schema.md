# 部署调度指令与回执形式化 Schema

> 仅在向独立子 Agent 派发任务、对运行中的子 Agent 下发调控指令，或规范子 Agent 交回格式时加载本文件。单核自己直做（内包）的任务无需加载。

## 1. 指令全景：4 类派活 + 3 类运行调控

- **派活指令（新建或首次派发给子 Agent）**：
  - **`OWNER`（交责任）**：全权负责某一相对独立板块；开启**隐含职责发现权**与内部做法留白，可按需挂里程碑闸门。
  - **`TASK`（交任务）**：方案与边界已定好，照着做对并自测过关；遇计划外情况或前提冲突禁擅自改向，立刻回报。
  - **`PROBE`（派探路 / 出候选）**：摸底、最小可行性验证（PoC）、竞争假设排查或多路隔离出方案；**禁改主线业务**，带探索成本上限。
  - **`JUDGE`（派独立裁判）**：最终验收（含开放质量盲审）、过程跑偏拦截或红队套利攻击；**强制剥离主线推演与自评，只判不代改**。
- **运行调控指令（发给已在运行的子 Agent）**：
  - **`SYNC_CHANGE`（前提/契约变更）**：上游定死的约定或核心事实变更时，仅通知受影响的活跃子 Agent 同步基线或重算。
  - **`DECIDE_RESUME`（拍板放行 / 定向返修）**：回应里程碑/扩责申请，或附裁判反例要求返修（带返修计数，同一卡点连败 2 次强制止损）。
  - **`PAUSE_ABORT`（冻结暂停 / 叫停收回）**：前提被证伪时先冻结防白干，或连败 2 轮/暴露跨界强耦合时叫停并收回现场认知转内包。

> **轻重两档填写规则（防官僚化）**：
> - **轻档**（常规 `TASK` / 简单只读 `PROBE`）：只填 `directive_id + type + goal_and_endpoint + inputs(事实/约定) + boundaries(可改/禁改/熔断) + acceptance_criteria`，10 行以内搞定；
> - **重档**（`OWNER` / 多模块协同 / 高风险 `JUDGE`）：按下方完整 Schema 填齐。

---

## 2. 派活指令 Schema（`DispatchDirective`）

采用「公共信封 + 按类型分化的专属开关」结构；实际派发时可用紧凑 YAML 或结构化 Markdown 块书写：

```ts
type DispatchDirective =
  | (BaseDispatch & OwnerPayload)
  | (BaseDispatch & TaskPayload)
  | (BaseDispatch & ProbePayload)
  | (BaseDispatch & JudgePayload);

// ===== 公共信封（4 类派活共享：防空转、防互猜、防越界、防空话验收）=====
interface BaseDispatch {
  directive_id: string;                  // 唯一编号，如 "W1-D02"（关联项目总账）
  type: "OWNER" | "TASK" | "PROBE" | "JUDGE";

  purpose: {
    uncertainty_to_clear: string;        // 正在消除什么不确定性 / 解决什么卡点
    next_decision_supported: string;     // 完成后支撑什么下一步决策或衔接
  };

  goal_and_endpoint: {
    from_state: string;                  // 当前起点状态 S0（或待决命题）
    to_state: string;                    // 期望目标状态 S1
    stop_at: "facts_or_evidence"         // 明确停在哪一步：只到事实证据
           | "options_or_poc"            // 只到候选方案 / 最小原型
           | "artifact_ready"            // 到指定产出物 / 代码自测通过
           | "verified_in_target_env"    // 到目标环境真实生效
           | "verdict_only";             // 只到裁判结论
  };

  inputs: {                              // 防互猜核心：严格区分事实、定死约定、待验假设
    verified_facts: string[];            // 已证实事实（带路径/证据锚点）
    frozen_contracts: string[];          // 定死的约定（界内直接照办，不必互猜或复核上游）
    assumptions_to_test?: string[];      // 还没证实、需由本节点优先查证的假设
    known_unknowns?: string[];           // 已知但暂缺的信息
  };

  boundaries: {
    hard_constraints: string[];          // 必守全局硬约束（用户意志 + 客观规律）
    writable_scope: string[];            // 独占可改范围（文件/目录/环境；只读任务为空 []）
    forbidden_scope: string[];           // 非责禁越区（他人负责、禁猜禁改的模块与决策）
    isolation_level:
      | "shared_facts_only"              // 常规：只给必要事实与契约，不透传冗余历史
      | "blind_fork"                     // 多路比选/排查：互不透传同行草稿与主线倾向
      | "zero_main_conclusion";          // 裁判专用：严禁传入主线推演、辩护与作者自评
    stop_and_escalate_when: string[];    // 触发即停手携证据上报（推翻冻结约定/缺权限/连败2轮）
  };

  return_contract: {
    acceptance_criteria: string[];       // 可证伪的客观标准（禁用“高质量/完善”等空话）
    required_raw_evidence: string[];     // 必交原始实证（实跑日志/源码行号/压测/反例记录）
  };
}

// ===== 四类专属载荷（只保留真正改变子 Agent 行为的开关）=====

interface OwnerPayload {
  type: "OWNER";
  discover_hidden_duties: true;          // 硬授权：主动发现并补齐界内隐含条件与底层坑
  delegated_freedom: string;             // 已授权留白：内部探索与实现方式完全自主的范围
  milestones?: Array<{                   // 可选（里程碑共治）：关键方向节点回主 Agent 拍板
    gate_name: string;
    approval_needed_for: string;
  }>;
  sub_delegation: {
    allowed: boolean;                    // 是否允许向下再派子 Agent（宿主不支持则 false）
    max_remaining_depth: 0 | 1 | 2;      // 防套娃裂变护栏（总深度默认 ≤ 2，超大工程 ≤ 3）
  };
}

interface TaskPayload {
  type: "TASK";
  specified_approach: string;            // 主 Agent 已定好的做法、规格或接口细节
  deviation_policy: "stop_and_report";   // 遇计划外情况/方案失效禁擅自改向，立刻回报
}

interface ProbePayload {
  type: "PROBE";
  probe_mode:
    | "fact_finding"                     // 摸清私域现状 / 隐式依赖
    | "feasibility_poc"                  // 高代价决策前的下游最小可行性验证
    | "competing_hypotheses"             // 因果排查：验证 / 排除竞争假设
    | "multi_option_fork";               // 效果/创造型：独立产出异构候选或完整小原型
  target_questions: string[];            // 本次探路要回答的具体问题或待检验假设
  budget_limit: string;                  // 试探成本/轮次上限，防无限调研
  write_business_state: false;           // 硬锁死：严禁修改主线业务代码 / 线上状态
}

interface JudgePayload {
  type: "JUDGE";
  judge_mode:
    | "final_acceptance"                 // 最终结果独立验收（含开放质量盲审）
    | "process_drift_check"              // 过程偏差拦截（跑偏 / 方法失效 / 停滞 / 越权）
    | "red_team_attack";                 // 对抗压测 / 套利攻击（博弈规则、蓝图压测）
  target_under_review: string[];         // 待审交付物路径 / 可复现环境 / 待审方案
  mandatory_checks: string[];            // 必查的边界场景、反例或攻击视角
  main_reasoning_stripped: true;         // 硬校验：确认已剥离主线推导、辩护与作者自评
  allow_direct_fix: false;               // 硬锁死：只判通过/打回/给纠偏建议，禁顺手代改
}
```

---

## 3. 运行调控指令 Schema（`ControlDirective`）

```ts
interface ControlDirective {
  control_id: string;
  target_directive_id: string;           // 指向正在运行的哪一条派活指令
  control_type: "SYNC_CHANGE" | "DECIDE_RESUME" | "PAUSE_ABORT";
  reason_and_evidence: string;           // 触发调控的原因与原始证据

  payload:
    | { // SYNC_CHANGE：更新前提或跨模块约定
        updated_frozen_contracts?: string[];
        falsified_assumptions?: string[];
        required_action: "continue_with_update" | "recompute_affected_part";
      }
    | { // DECIDE_RESUME：里程碑拍板或裁判打回返修
        decision: "approve_continue" | "adjust_scope" | "rework_required";
        guidance_or_defects: string[];   // 拍板结论或待修缺陷清单
        rework_attempt?: 1 | 2;          // 返修计数；达到 2 仍不过禁止继续局部返修
      }
    | { // PAUSE_ABORT：冻结防白干或叫停收回内包
        action: "freeze_wait" | "abort_and_reclaim";
        handover_required: boolean;      // 收回时要求交回已发现事实、试错路径与卡点
      };
}
```

---

## 4. 统一回执 Schema（`DirectiveReceipt`）

子 Agent 交回必须按此结构输出，主 Agent 据此直接回写「项目总账」：

```ts
interface DirectiveReceipt {
  directive_id: string;
  status:
    | "completed"                        // 达到约定终点（OWNER / TASK / PROBE）
    | "passed"                           // 裁判通过（JUDGE）
    | "rejected"                         // 裁判打回或检出过程偏差（JUDGE）
    | "need_decision"                    // 到达里程碑或需主 Agent / 用户拍板
    | "blocked_or_contract_broken";      // 触发硬熔断（缺权限 / 推翻冻结约定 / 连败2轮）

  summary_and_artifacts: string[];       // 核心结论或交付物路径（带版本号/快照）
  raw_evidence: string[];                // 原始可复核实证
  confidence_state:                      // 对齐 review.md 六级认知状态
    | "直接验证" | "严格推导" | "条件成立" | "经验推测" | "未知" | "已证伪";

  ledger_updates: {                      // 回流更新项目总账
    newly_verified_facts?: string[];
    falsified_assumptions?: string[];    // 一旦非空，触发主 Agent 冻结受波及下游
    remaining_unknowns?: string[];
    newly_discovered_duties?: string[];  // OWNER 新扫出的隐含职责或契约变更申请
  };

  escalation?: {                         // status 为 need_decision / blocked 时必填
    issue: string;
    options_and_tradeoffs?: string[];
  };
}
```

---

## 5. 局部递归与宿主降级护栏

- **局部同构闭环**：上级签发的派活指令即下级「第二步」的局部要求；被委派主体在界内自行摸清局部现场、按需求解并实证自检。
- **防套娃裂变**：仅 `OWNER` 且 `sub_delegation.allowed: true` 时才可向下再派子 Agent，其余三类默认禁止裂变；总深度默认 ≤ 2 层（超大工程或规划升格至多 3 层）。
- **宿主不支持嵌套派生时**：将 `sub_delegation.allowed` 设为 `false`，由 `OWNER` 在界内单核迭代；若确需并行探索或独立裁判，通过 `need_decision` 回执向主 Agent 申请代派。

---

## 6. 最小示例

### 示例 A：`OWNER`（高自治板块，如游戏数值策划）

```yaml
directive_id: W1-D01
type: OWNER
purpose:
  uncertainty_to_clear: 确定核心战斗与成长曲线是否能撑起中后期策略深度且不数值崩坏
  next_decision_supported: 锁定正式数值表与主公式，放行程序与关卡批量配置
goal_and_endpoint:
  from_state: 已有战斗核心规则原型，数值体系尚未建立
  to_state: 产出经多局模拟验证不崩坏的数值模型与配置表
  stop_at: verified_in_target_env
inputs:
  verified_facts: [docs/combat-core.md]
  frozen_contracts: [伤害结算顺序与回合资源上限接口见 docs/combat-interface.md，界内直接遵守]
  known_unknowns: [后期遗物叠乘是否导致指数爆炸]
boundaries:
  hard_constraints: [单局时长 25~35 分钟；不得引入需重构战斗引擎的新机制]
  writable_scope: [design/balance/, scripts/balance-sim/]
  forbidden_scope: [src/combat-engine/, 战斗核心机制与美术表现决策]
  isolation_level: shared_facts_only
  stop_and_escalate_when:
    - 实测发现冻结的战斗接口无法仅靠调数值解决体验问题
    - 连续 2 轮模拟无法兼顾前期爽感与后期挑战度
return_contract:
  acceptance_criteria: [至少 3 种主流流派模拟胜率落在 40%~65% 且无无限循环/秒杀漏洞]
  required_raw_evidence: [模拟器运行日志, 关键局次数值曲线与极端流派边界测试]
discover_hidden_duties: true
delegated_freedom: 数值公式、经济产出分配、模拟脚本与调参策略全权自主
milestones:
  - gate_name: M1-主公式定型
    approval_needed_for: 确认经济与成长主公式后再铺开全量卡牌/怪物配置
sub_delegation: { allowed: false, max_remaining_depth: 0 }
```

### 示例 B：`JUDGE`（零主线污染独立验收 / 盲审）

```yaml
directive_id: W2-D04
type: JUDGE
judge_mode: final_acceptance
purpose:
  uncertainty_to_clear: 检验成稿能否真正击中目标技术读者的认知阻力，而非作者自嗨
  next_decision_supported: 决定直接交付还是退回重写
goal_and_endpoint:
  from_state: 已完成候选终稿 draft/article-v1.md
  to_state: 产出通过/打回结论及逐条可复现反例
  stop_at: verdict_only
inputs:
  verified_facts: [目标读者画像与核心阻力证据: research/audience-facts.md]
  frozen_contracts: [不得泄露内部项目代号与未验证性能数据]
boundaries:
  hard_constraints: [严禁直接修改稿件正文]
  writable_scope: []
  forbidden_scope: [draft/article-v1.md]
  isolation_level: zero_main_conclusion
  stop_and_escalate_when: [稿件核心事实无出处无法核验]
return_contract:
  acceptance_criteria: [逐条对照目标读者阻力给出成立/失效段落证据]
  required_raw_evidence: [逐段挑刺清单, 目标读者最可能反驳的 3 个硬反例]
target_under_review: [draft/article-v1.md]
mandatory_checks: [是否只批判旧方案却未证明新方案可行, 关键数据是否均有原始出处]
main_reasoning_stripped: true
allow_direct_fix: false
```
