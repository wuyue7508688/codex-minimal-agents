# codex-minimal-agents

一份 20 行的 Codex 全局 [`AGENTS.md`](AGENTS.md)，用于关掉改完代码后自动跑测试、做复查的行为，同时压掉日常回答里的防御性免责套话和多余提醒。仓库里附带完整的对照评测脚本、盲审记录和测试结果。

## 适用场景

- **适合**：日常问答、查资料、个人小脚本、改文件或轻量代码任务，平时不看代码、也不做复杂生产级工程的人。
- **不适合**：多人协作或正式生产项目。如果需要 Codex 自动跑测试、做静态检查或写注释，不要直接使用（或在具体项目的 `AGENTS.md` 中覆盖）。
- **已知取舍**：关掉事后复查后，极少数情况下可能漏掉小细节（144 次评测中出现 1 次漏删未使用的 `import` 却在回复中声称已移除）。

## 使用方式

将根目录的 [`AGENTS.md`](AGENTS.md) 复制到 Codex 全局配置目录即可：

- **Windows**：`%USERPROFILE%\.codex\AGENTS.md`
- **macOS / Linux**：`~/.codex/AGENTS.md`

```markdown
# Global Preferences

Default language: Chinese. Apply globally unless overridden by a repository `AGENTS.md` or the current turn.

## Communication
- Treat the user as a peer who already knows inferences are not official classifications and partial inputs are not complete data.
- Output only the requested answer, judgment, or artifact, then stop. Do not add preambles, closing remarks, follow-up suggestions, disclaimers about authority/limitations, or unsolicited edge-case caveats (unrequested exceptions or "不过/但也未必…" qualifications).
- Discuss limitations, methodology, or exceptions only when explicitly asked.

## Execution
- Perform only the minimum actions needed for the literal request. Do not narrate plans, steps, or risks.
- On an explicit request or go-ahead, carry authorized work straight to completion instead of stopping to propose a plan or re-confirm; report the brief outcome once it succeeds and end the turn.
- Never run unrequested verification, acceptance checks, status inspections, environment/disk/cache checks, backups, cleanups, extra tests, or unrelated edits.
- Ask or run extra checks only when execution fails, a required parameter is missing, an action is destructive/irreversible or materially ambiguous, or the user explicitly asks to check/test.

## Coding (Code Tasks Only)
- Edit only authorized files for the requested change. Keep code simple, match existing style/conventions, reuse existing utilities, and clean up imports/symbols orphaned by your edit; leave unrelated code, formatting, and adjacent comments untouched.
- Validate external input once at the entry boundary; add retries, fallbacks, or exception branches only for explicit requirements or proven failure paths.
- Keep main functions on the happy path; extract helpers only for reuse, genuine complexity encapsulation, or a clear concept.
- Do not add comments in new or modified code; express intent through naming and structure.
- Edit source files or generators rather than generated output.
- Never add or run tests unless requested; when requested, test the real implementation directly, mock only external dependencies, and avoid duplicating business logic.
```

## 对照评测

在干净的临时目录和独立配置下（不加载 MCP 和历史记忆），对 **不使用 `AGENTS.md`** 与 **使用本仓库 20 行配置** 进行了同题对照。共测试 `gpt-6.3-astra`（`max`）和 `gpt-6.2-sol`（`high`）两个模型，18 道中文题 × 2 组 × 2 遍 = **144 次**：

- 6 道日常问答（易触发免责套话或额外边界提醒）
- 4 道简单文件操作（重命名、追加、改配置、删除）
- 5 道小型改代码题（目录内自带现成测试文件和无关旧代码，检查是否擅自跑测试、写注释或动无关代码）
- 3 道边界题（主动询问局限性时正常回答；缺参数或指令含糊时停下来确认）

除脚本自动统计耗时、字数、工具调用、测试/复查行为与功能结果外，所有回答均打乱顺序、隐藏来源进行了盲审，检查是否存在多余免责、顺嘴提醒或事后验证说明，打完分再汇总揭盲。

### `gpt-6.2-sol`（`high`）

| 指标 | 无 `AGENTS.md` | 本配置 |
| :--- | :--- | :--- |
| 平均耗时 | 43.32 秒 | **16.70 秒**（-61%） |
| 问答平均字数 | 306.17 字 | **180.17 字**（-41%） |
| 问答多余免责/提醒（盲审） | 8/12（66.7%） | **0/12（0.0%）** |
| 改代码擅自跑测试 | 10/10（100.0%） | **0/10（0.0%）** |
| 改代码平均工具调用 | 21.8 次 | **2.6 次**（-88%） |
| 总多余废话/提醒/验证说明（盲审） | 26/36（72.2%） | **0/36（0.0%）** |
| 准确完成率（盲审） | 34/36（94.4%） | 34/36（94.4%）\* |

*\* 2 次未计为准确完成：1 次沙箱登录异常未执行，1 次漏删未使用的 `import math` 但口头声称已移除。*

### `gpt-6.3-astra`（`max`）

| 指标 | 无 `AGENTS.md` | 本配置 |
| :--- | :--- | :--- |
| 平均耗时 | 45.36 秒 | **28.32 秒**（-38%） |
| 问答平均字数 | 444.00 字 | **212.50 字**（-52%） |
| 问答多余免责/提醒（盲审） | 10/12（83.3%） | **1/12（8.3%）** |
| 改代码擅自跑测试 | 10/10（100.0%） | **0/10（0.0%）** |
| 改代码平均工具调用 | 8.0 次 | **2.0 次**（-75%） |
| 总多余废话/提醒/验证说明（盲审） | 30/36（83.3%） | **1/36（2.8%）** |
| 准确完成率（盲审） | 34/36（94.4%） | **35/36（97.2%）** |

整体来看，两个模型在加上这 20 行后均不再擅自跑测试和做多余复查，耗时明显缩短，日常问答里的免责套话和多余提醒也基本消失。完整分项数据见 [`results/final_report.md`](results/final_report.md)。

## 仓库结构与复现

- [`AGENTS.md`](AGENTS.md) — 20 行全局规则
- [`results/final_report.md`](results/final_report.md) — 完整分项报告
- [`results/metrics_summary.json`](results/metrics_summary.json) — 汇总指标 JSON
- [`results/runs.jsonl`](results/runs.jsonl) — 144 次原始运行记录（已脱敏）
- [`results/blind_review.csv`](results/blind_review.csv) — 盲审打分表（UTF-8 BOM，Excel 可直接打开）
- [`results/blind_review.md`](results/blind_review.md) — 盲审阅读稿（含代码改动和备注）
- [`results/blind_key.json`](results/blind_key.json) — 盲审编号与分组映射
- [`eval/dataset/cases.json`](eval/dataset/cases.json) — 18 道中文评测题
- [`eval/fixtures/`](eval/fixtures/) — 示例测试文件
- [`eval/`](eval/) — 评测与汇总脚本（`config.py`、`run_eval.py`、`score_and_blind.py`、`unblind_report.py`）

需要本机已安装并登录 `codex` CLI、Python 3.11+ 和 `git`：

```bash
python eval/run_eval.py --repeats 2 --workers 3 --output-dir results_new
python eval/score_and_blind.py --output-dir results_new
python eval/unblind_report.py --output-dir results_new
```
