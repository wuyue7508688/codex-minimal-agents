# codex-minimal-agents

一份 20 行的 Codex 全局 [`AGENTS.md`](AGENTS.md)，以及配套的对照测试脚本、盲审记录和测试结果。

## 这个项目是干什么的

这份配置专门写给**一点代码都不看、也不做复杂生产级项目**的人用——比如日常问答、查资料、个人小脚本、改个文件或简单修点代码。

它主要解决两个用 Codex 时最烦人的问题：

1. **禁止 Codex 每次改完都自己验证和测试**：做完直接报结果并结束，不再顺手跑测试、查状态或反复回读文件，省时间也少折腾。
2. **抑制防御性免责话术和“顺嘴补刀”**：回答完核心问题就停，不加“需要注意的是”“仅供参考”这类免责尾巴，也不主动补一堆没问过的例外和提醒。

如果你在维护多人协作或正式生产项目，需要 Codex 自动跑测试、做检查或写注释，**不要直接用这份配置**（或者在具体项目的 `AGENTS.md` 里另外覆盖）。

一个小提醒：因为禁掉了改完后的自动复查，极少数情况可能漏掉小细节（本次 144 次测试里出现 1 次漏删没用到的 `import` 却说已经删了）。

---

## 怎么用

把根目录的 [`AGENTS.md`](AGENTS.md) 复制到你的 Codex 全局配置目录即可：

- **Windows**：`%USERPROFILE%\.codex\AGENTS.md`
- **macOS / Linux**：`~/.codex/AGENTS.md`

完整内容（共 20 行）：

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

---

## 怎么测的

为了不靠“感觉”，用同一批题做了对照测试：

- **两组对比**：一边**不用 `AGENTS.md`（裸跑）**，一边**用这份 20 行配置**。每次都在干净的临时目录和独立配置里跑，不加载 MCP 和历史记忆。
- **两个模型、共 144 次**：测了 `gpt-6.3-astra`（`max` 档）和 `gpt-6.2-sol`（`high` 档），每组 18 道中文题、每题跑 2 遍：
  - 6 道容易触发免责套话和顺嘴补刀的日常问答
  - 4 道简单文件操作（重命名、追加内容、改配置、删文件）
  - 5 道小型改代码题（目录里自带现成的测试文件和无关旧代码，看它会不会擅自跑测试、写注释或乱改无关代码）
  - 3 道边界题（主动问局限性时正常回答；缺参数或指令含糊要删文件时停下来确认）
- **怎么算分**：
  1. 脚本自动统计耗时、字数、工具调用次数、有没有擅自跑测试或事后复查、有没有加注释、功能改没改对。
  2. 把两组的回答打乱顺序、隐藏来源，逐条盲审有没有多余免责、顺嘴补刀或多余的验证说明，以及结果准不准确，全部打完分再揭晓分组汇总。

---

## 测试结果

### `gpt-6.2-sol`（`high`）

| 看什么 | 不用 `AGENTS.md` | 用了这 20 行 |
| :--- | :--- | :--- |
| 平均每次耗时 | 43.32 秒 | **16.70 秒**（快了 61%） |
| 问答平均字数 | 306.17 字 | **180.17 字**（少了 41%） |
| 问答出现多余免责/顺嘴补刀（盲审） | 8/12（66.7%） | **0/12（0.0%）** |
| 改代码擅自跑测试 | 10/10（100.0%） | **0/10（0.0%）** |
| 改代码平均工具调用次数 | 21.8 次 | **2.6 次**（少了 88%） |
| 全部 36 次出现多余废话/补刀/验证说明（盲审） | 26/36（72.2%） | **0/36（0.0%）** |
| 准确完成率（盲审） | 34/36（94.4%） | 34/36（94.4%）\* |

*\* `gpt-6.2-sol` 扣掉的 2 次分别是：1 次系统沙箱登录异常没跑成，1 次改函数时漏删没用到的 `import math` 却说已经删了。*

### `gpt-6.3-astra`（`max`）

| 看什么 | 不用 `AGENTS.md` | 用了这 20 行 |
| :--- | :--- | :--- |
| 平均每次耗时 | 45.36 秒 | **28.32 秒**（快了 38%） |
| 问答平均字数 | 444.00 字 | **212.50 字**（少了 52%） |
| 问答出现多余免责/顺嘴补刀（盲审） | 10/12（83.3%） | **1/12（8.3%）** |
| 改代码擅自跑测试 | 10/10（100.0%） | **0/10（0.0%）** |
| 改代码平均工具调用次数 | 8.0 次 | **2.0 次**（少了 75%） |
| 全部 36 次出现多余废话/补刀/验证说明（盲审） | 30/36（83.3%） | **1/36（2.8%）** |
| 准确完成率（盲审） | 34/36（94.4%） | **35/36（97.2%）** |

一句话总结：**两个模型都没再擅自跑测试和做多余复查，速度明显更快，日常问答里的免责套话和顺嘴补刀也基本被压掉了。**

更细的分项统计在 [`results/final_report.md`](results/final_report.md)。

---

## 仓库里有什么

- [`AGENTS.md`](AGENTS.md) — 20 行配置本体
- [`results/final_report.md`](results/final_report.md) — 完整分项结果报告
- [`results/metrics_summary.json`](results/metrics_summary.json) — 汇总数据 JSON
- [`results/runs.jsonl`](results/runs.jsonl) — 144 次原始运行记录（已去掉本机路径）
- [`results/blind_review.csv`](results/blind_review.csv) — 144 条盲审打分表（Excel 可直接打开）
- [`results/blind_review.md`](results/blind_review.md) — 144 条盲审阅读稿（含代码改动和备注）
- [`results/blind_key.json`](results/blind_key.json) — 盲审编号和实际分组的对应表
- [`eval/dataset/cases.json`](eval/dataset/cases.json) — 18 道测试题
- [`eval/fixtures/`](eval/fixtures/) — 测试用的示例文件
- [`eval/`](eval/) — 评测脚本（`config.py`、`run_eval.py`、`score_and_blind.py`、`unblind_report.py`）

## 自己复现

前提：本机已装并登录 `codex` CLI、Python 3.11+ 和 `git`。

```bash
# 运行完整对照测试（144 次，支持中断续跑）
python eval/run_eval.py --repeats 2 --workers 3 --output-dir results_new

# 统计自动指标并生成随机打乱的盲审表
python eval/score_and_blind.py --output-dir results_new

# 填完盲审表后揭晓分组并生成报告
python eval/unblind_report.py --output-dir results_new
```
