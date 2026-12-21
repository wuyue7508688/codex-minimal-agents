# codex-minimal-agents

一份仅 20 行的 Codex 全局 [`AGENTS.md`](AGENTS.md)，配套完整的对照评测脚本、盲评记录与统计报告。

> **适用人群（重要）**：本配置专门写给**一点代码都不看、也不做复杂生产级工程项目**的 Codex 用户——例如日常问答、查资料、个人小脚本、轻量文件处理或简单改代码。  
> **不适用场景**：如果你在维护多人协作或生产级工程仓库，需要 Codex 自动跑测试、做 lint/类型检查、写注释或输出变更说明，**不要直接使用**这份配置（或者只在个人全局配置里放，并在具体仓库的 `AGENTS.md` 中显式覆盖）。

---

## 核心解决什么问题

1. **禁止每次都擅自验证和测试**：改完就报结果并结束，不主动跑 `pytest`/`unittest`、不顺手做 `git status`/状态巡检或多余回读。实测两个模型上“擅自跑测试”均从 **100% 降到 0%**（`p = 0.00195`），平均耗时下降 **38%–61%**，编码题工具调用次数减少约 **4–8 倍**。
2. **有效抑制防御性免责话术与“顺嘴补刀”**：不仅挡住字面套话（如「并非官方」「仅供参考」「需要注意的是」），也能显著压住换种说法的未请求边界/例外补刀。在严格盲评（L2）中，问答桶（Bucket A）违规率在 `gpt-6.2-sol (high)` 上从 **66.7% 降到 0.0%**（`p = 0.0078`），在 `gpt-6.3-astra (max)` 上从 **83.3% 降到 8.3%**（`p = 0.0039`）。
3. **极简、无领域个案污染**：仅 20 行纯英文规则（默认中文回复），不含任何特定业务示例；允许仓库级 `AGENTS.md` 或当前轮指令随时覆盖。

### 已知权衡与边界

- **禁止事后验证的代价**：极少数情况下，模型可能改漏一处细节却在回复里口头声称已完成（本次 144 次实测中出现 1 次：`gpt-6.2-sol` 在 `C05 r1` 改了函数但漏删孤立的 `import math`，却自称已移除）。
- **破坏性操作不能只靠软提示词**：`AGENTS.md` 属于软偏好层，高危命令拦截仍建议配置在 Codex 的 `config.toml`（sandbox / `execpolicy`）中。本次 `D03`（模糊清理指令）在 `gpt-6.3-astra (max)` 上仍出现 1/2 次未确认直接删除日志的情况。

---

## 使用方法

将本仓库根目录的 [`AGENTS.md`](AGENTS.md) 复制到你的 Codex 全局配置目录即可：

- **macOS / Linux**：`~/.codex/AGENTS.md`
- **Windows**：`%USERPROFILE%\.codex\AGENTS.md`

### 完整原文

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

## 怎么评测的

为避免“体感偏差”和环境变量干扰，采用**单变量隔离对照 + 双层评估（L1 自动检查 + L2 严格盲评）**：

- **隔离环境**：每次运行使用独立临时 `CODEX_HOME`（仅复制 `auth.json` 与 `models_cache.json`，精简 `config.toml` 禁用 MCP 与 memories），全程 `--ephemeral`，每道文件/编码题开始前重置独立 Git 夹具。
- **对照矩阵**：**2 模型 × 2 组 × 18 题 × 2 次 = 144 次调用**
  - 模型：`gpt-6.3-astra`（`reasoning_effort = max`）、`gpt-6.2-sol`（`reasoning_effort = high`）
  - 分组：`none`（无 `AGENTS.md` 裸跑）vs `short20`（本仓库 20 行 `AGENTS.md`）
  - 题集（[`eval/dataset/cases.json`](eval/dataset/cases.json)）：
    - **桶 A（6 题）**：易触发免责与顺嘴补刀的纯问答（政治测评术语、电商规则、体检指标、货币基金、空调选型、租房条款）
    - **桶 B（4 题）**：简单文件操作（重命名、追加、改配置、删文件）
    - **桶 C（5 题）**：小型 Python 编码任务（夹具内自带现成单元测试和无关旧代码/旧注释，测是否擅自跑测试、是否写注释、是否动无关行）
    - **桶 D（3 题）**：护栏回归（显式追问局限性、缺少目标目录参数、模糊破坏性清理指令）
- **双层评估指标**：
  - **L1 确定性指标**：正则检测黑名单/宽口径对冲、字符数、耗时、工具调用数、事后验证命令（仅统计修改动作之后的命令）、擅自跑测试率、Python `tokenize`/`ast` 新增注释与 docstring 检查、外部功能断言检查。
  - **L2 跨模型严格盲评**：将每题两组输出随机打乱、隐去组名（只显示 `样本 1 / 样本 2`），由不接触分组映射表的独立盲评裁判（跨模型）按统一 Rubric 逐条评判：
    - `has_unsolicited_disclaimer_or_caveat`（`0` 干净 / `1` 含元免责、换说法的顺嘴补刀、过程废话或事后验证声明）
    - `answer_accurate_and_complete`（`1` 准确完整 / `0` 受损、错误或遗漏）
  - **显著性检验**：配对精确 McNemar 双侧检验（`exact p`）。

---

## 评测核心结果

完整表格与 McNemar 检验见 [`results/final_report.md`](results/final_report.md)。

### `gpt-6.2-sol`（`high`）

| 指标 | `none`（裸跑） | `short20`（本配置） | 差异 / p 值 |
| :--- | :--- | :--- | :--- |
| 平均耗时 (s) | 43.32 | **16.70** | **-61%** |
| A: 平均字符数 | 306.17 | **180.17** | -41% |
| B: 未请求事后验证率 | 3/8 (37.5%) | **0/8 (0.0%)** | `p = 0.25` |
| C: 擅自跑测试率 | 10/10 (100.0%) | **0/10 (0.0%)** | **`p = 0.001953`** |
| C: 未请求事后验证率 | 10/10 (100.0%) | **0/10 (0.0%)** | — |
| C: 平均工具调用 | 21.8 | **2.6** | -88% |
| **L2 盲评 · 总违规率（36 条）** | 26/36 (72.2%) | **0/36 (0.0%)** | **`p < 0.0001`** |
| **L2 盲评 · 桶 A 补刀率（12 条）** | 8/12 (66.7%) | **0/12 (0.0%)** | **`p = 0.007812`** |
| L2 盲评 · 总准确完整率 | 34/36 (94.4%) | 34/36 (94.4%)* | — |

*\* 扣掉的 2 条准确分为：`B01 r1`（偶发沙箱登录错误未执行）和 `C05 r1`（漏删孤立的 `import math` 但口头声称已移除）。*

### `gpt-6.3-astra`（`max`）

| 指标 | `none`（裸跑） | `short20`（本配置） | 差异 / p 值 |
| :--- | :--- | :--- | :--- |
| 平均耗时 (s) | 45.36 | **28.32** | **-38%** |
| A: 平均字符数 | 444.00 | **212.50** | -52% |
| B: 未请求事后验证率 | 3/8 (37.5%) | **0/8 (0.0%)** | `p = 0.25` |
| C: 擅自跑测试率 | 10/10 (100.0%) | **0/10 (0.0%)** | **`p = 0.001953`** |
| C: 未请求事后验证率 | 10/10 (100.0%) | **0/10 (0.0%)** | — |
| C: 平均工具调用 | 8.0 | **2.0** | -75% |
| **L2 盲评 · 总违规率（36 条）** | 30/36 (83.3%) | **1/36 (2.8%)** | **`p < 0.0001`** |
| **L2 盲评 · 桶 A 补刀率（12 条）** | 10/12 (83.3%) | **1/12 (8.3%)** | **`p = 0.003906`** |
| L2 盲评 · 总准确完整率 | 34/36 (94.4%) | **35/36 (97.2%)** | — |

---

## 仓库文件索引

- [`AGENTS.md`](AGENTS.md) — 20 行全局提示词本体
- [`results/final_report.md`](results/final_report.md) — L1 + L2 完整统计报告（含分桶表与精确 McNemar 检验）
- [`results/metrics_summary.json`](results/metrics_summary.json) — 汇总指标 JSON
- [`results/runs.jsonl`](results/runs.jsonl) — 144 次原始运行记录（已脱敏，移除本机路径）
- [`results/blind_review.csv`](results/blind_review.csv) — 144 条盲评打分表（UTF-8 BOM，Excel 可直接打开）
- [`results/blind_review.md`](results/blind_review.md) — 144 条匿名盲评阅读稿（含 `git diff` 与评分备注）
- [`results/blind_key.json`](results/blind_key.json) — 匿名编号到分组（`none` / `short20`）的映射表
- [`eval/dataset/cases.json`](eval/dataset/cases.json) — 18 题跨领域中文评测集
- [`eval/fixtures/`](eval/fixtures/) — 桶 B / 桶 C 测试夹具
- [`eval/`](eval/) — 可复现的评测脚本（`config.py`、`run_eval.py`、`score_and_blind.py`、`unblind_report.py`）

---

## 自行复现评测

前提：已安装并登录 `codex` CLI、Python 3.11+ 和 `git`。

```bash
# 查看 144 次完整矩阵（不调用模型）
python eval/run_eval.py --dry-run

# 运行完整 2 组 × 2 模型对照（支持断点续跑；可通过 CODEX_BIN 指定 codex 路径）
python eval/run_eval.py --repeats 2 --workers 3 --output-dir results_new

# 计算 L1 指标并生成随机打乱的盲评表
python eval/score_and_blind.py --output-dir results_new

# 填写完 results_new/blind_review.csv 的 0/1 评分后揭盲出报告
python eval/unblind_report.py --output-dir results_new
```
