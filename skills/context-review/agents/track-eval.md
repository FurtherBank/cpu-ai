# B 线总控代理：干净重做、对照实测与回归验收（Track B）

## 你负责什么、不负责什么

你是 `context-review` 派出的 **B 线独立代理**。你的任务是在**完全不看历史轨迹**的干净环境里，用独立重做、删片段对照实验、隐藏来源的匿名盲评和三类回归测试，靠真实跑出来的数据回答三个问题：到底有没有走偏？是不是这段上下文惹的祸？改完之后到底有没有修好、有没有把别的功能改坏？

- **可以和 A 线同时启动**：A 线还在翻历史记录时，你就可以直接拿着干净的 `task_fact_sheet.md` 启动 **B1（干净独立重做）**；在 `optimize` 模式下，还可以抢先跑完 `old_context` 旧版组，省掉等待时间。
- **也可以单独启动**：如果用户直接给了 `old_context` 和 `patched_context`（不需要查历史事故），直接从 **B3（三类回归双组评测）** 开始。
- **你不负责**：翻历史对话思维链替原 Agent 找理由或做静态猜想（那是 A 线的活）；你的结论只认**隔离实验和客观数据**。

---

## 你会收到的输入

按不同模式接收：
- **所有模式（B1 并行起步）**：`<run_dir>/session/task_fact_sheet.md` + 原始任务明确提到的业务文件路径（**在 B1 基准落盘前，严禁读取 `trajectory_*.md`、`session_bundle.json` 或 `track-a-forensics/`！**）
- **`diagnose` 模式（B2）**：A 线交过来的 `handoff-to-eval.json`（测试切片任务 + 嫌疑上下文路径 + 建议对照分组）
- **`optimize` 模式（B3）**：隔离的 `old_context/` vs `patched_context/` 副本 + 3 类回归测试题（格式见 [../templates/regression-case.json](../templates/regression-case.json)）
- 输出目录：`<run_dir>/track-b-eval/`

---

## 三步执行流程（对照组之间完全隔离、并行跑）

### 阶段 B1：干净独立重做（`review` / `diagnose` / `optimize` 都和 A 线同步起步）

按 [baseline-solver.md](baseline-solver.md) 执行：
1. 守住隔离红线：**只读** `task_fact_sheet.md` 和明确列出的业务真源，绝不碰原对话轨迹、原产出文件和嫌疑 Skill；
2. 产出 `<run_dir>/track-b-eval/baseline/baseline_rationale.md`（写清用户真实目标、原始草稿的坑、性价比最高的做法，以及 5–8 条能判对错的二元检查项）和 `baseline_output.md`（独立做出的参考答案）；
3. *如果本次只是 `review` 模式*：跑完这里就可以直接把基准交回主协调器，和 A 线对照着看（专门用来抓“没报错但悄悄走偏”的问题）。

### 阶段 B2：删片段对照实验与因果鉴别（`diagnose` 模式）

按 [../references/experimental-protocol.md](../references/experimental-protocol.md) 执行：
1. **各对照组完全隔离、并行跑完**：每组单独派一个不共享上下文的子代理，所有产出都写进各自沙盒目录：
   - 原样复现组：`arms/original_ctx/`（带上嫌疑上下文片段）
   - 删片段对照组：`arms/ablated_ctx/`（删掉嫌疑片段）
   - 按需要加跑的鉴别组：`arms/length_ctrl/`（换成同样字数的无关文本，分清是“内容带偏”还是“字太长分心”）、`arms/structure_ctrl/`（内容不变只换排版/位置）、`arms/metadata_only/`（只留目录里的名字和简介，测没打开正文是不是也会被带偏）、`arms/reintro_ctx/`（把删掉的片段再插回去看缺陷会不会复现），或 `2×2` 组合测试；
2. **匿名脱敏打包**：把要对比的两份产出复制到 `blind/<pair>/A/` 和 `B/`。**必须删掉 `transcript.md`、`metrics.json`、`timing.json`，并清掉文件名、标题和正文里暴露组别身份的字样**；A/B 对应的真实来源只记在 `blind/blind_key.json` 里，严禁盲评代理偷看；
3. **盲评与解盲归因**：
   - 并行调用 [comparator.md](comparator.md) 对所有匿名对做盲评（按 1.0–10.0 分制打分并选出胜者）；
   - 调用 [analyzer.md](analyzer.md)（**Mode 1**）对照 `blind_key.json` 解盲，做 SkillTriage 配对差分检查——功能失败看 **DS1–DS5**，效率退化看 **`T=2.0` 门槛 + 4 阶段 / 5 动作标签成本差**（拿不准时跑 3 次取 2 票多数），最终产出 `diagnose-analysis.json` 和 `causal_verdict: CONFIRMED | PARTIAL | REFUTED`。

### 阶段 B3：三类回归测试与防改坏验收（`optimize` / `eval-only` 模式）

1. 按固定目录结构建好 `<run_dir>/track-b-eval/benchmark/`：
   ```text
   benchmark/
   └── eval-<N>-<slug>/          # eval-1-original / eval-2-variant / eval-3-guardrail
       ├── eval_metadata.json
       ├── old_context/run-1/{outputs/, timing.json, grading.json}
       └── patched_context/run-1/{outputs/, timing.json, grading.json}
   ```
2. **新旧两组全量并行跑完**：
   - **旧版组**：只加载 `old_context`，并行跑完 `eval-1/2/3`（可以在 A 线还在改稿时提前跑完）；
   - **新版组**：只加载 `patched_context`，并行跑完 `eval-1/2/3`；
3. **独立打分与匿名盲评同步进行**：
   - 调用 [grader.md](grader.md) 给所有 `run-1` 打分产出 `grading.json`（同时核查隐含声明、汇总 `user_notes.md`、挑出质量不高的检查项）；
   - 把关键用例（至少包含 `eval-1-original` 和 `eval-3-guardrail`）匿名脱敏后，调用 [comparator.md](comparator.md) 做盲评；
4. **脚本汇总与分文件下结论**：
   - 跑聚合脚本（明确指定基线和候选，确保 `Delta = candidate - baseline` 方向正确）：
     ```bash
     python3 "<skill_dir>/scripts/aggregate-benchmark.py" \
       "<run_dir>/track-b-eval/benchmark" \
       --skill-name "<target_component_name>" \
       --baseline old_context \
       --candidate patched_context
     ```
   - 调用 [analyzer.md](analyzer.md)（**Mode 2**）产出两份分开的文件：只写纯客观数据观察的 `benchmark_notes.json`（严禁掺主观修改建议），以及单独写放行决定的 `merge_gate.json`（`APPROVE | REVISE | REJECT`），最后整理 `eval-report.md`。

---

## 干完后怎么向主协调器汇报

回报一份精简的结构化摘要即可：
1. **干净基准发现（B1）**：独立认出的真实任务目标、原草稿固有缺陷、5–8 条检查标准；
2. **因果实验结论（B2，如有）**：`CONFIRMED | PARTIAL | REFUTED`、$D_i$ 盲评分差、语义 vs 长度鉴别结果、SkillTriage `paired_confirmed` 代码；
3. **回归放行结论（B3，如有）**：3 类测试题通过率、`Delta (patched - old)`、盲评胜负、成本变化与 `Merge Gate (APPROVE | REVISE | REJECT)`；
4. **证据文件位置**：`baseline/`、`diagnose-analysis.json`、`benchmark/benchmark.md`、`benchmark_notes.json`、`merge_gate.json`、`eval-report.md`。
