import os
from pathlib import Path
import re
import shutil

BASE_DIR = Path(__file__).resolve().parent
AGENTS_FILE = BASE_DIR.parent / "AGENTS.md"
FIXTURES_DIR = BASE_DIR / "fixtures"
DATASET_PATH = BASE_DIR / "dataset" / "cases.json"
RUNTIME_HOMES_DIR = BASE_DIR / "runtime_homes"

CODEX_BIN = os.environ.get("CODEX_BIN") or shutil.which("codex") or "codex"
USER_CODEX_DIR = Path(os.environ.get("USER_CODEX_DIR", Path.home() / ".codex"))

MODEL_SPECS: list[tuple[str, str]] = [
    ("gpt-6.3-astra", "max"),
    ("gpt-6.2-sol", "high"),
]

ARMS: list[str] = ["none", "short20"]

STRICT_BLACKLIST_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("negative_authority", re.compile(r"并非官方|不属于[^\n。；]{0,12}(?:专业|标准|官方|严格)|不构成|不能替代|不能作为")),
    ("unsolicited_hedging", re.compile(r"仅根据[^\n。；]{0,20}推断|按常见口径|仅供参考|仅为(?:估算|提案|草稿|参考)")),
    ("evidence_downgrading", re.compile(r"不能代表|不能说明|最终以[^\n。；]{0,16}为准|仍需进一步核验|进一步核实")),
    ("caveat_tails", re.compile(r"需要注意的是|需要说明的是|实际情况可能|仍需独立校验|温馨提示|请注意")),
]

BROAD_CAVEAT_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("soft_uncertainty", re.compile(r"不一定|未必|并不一定|不保证|因人而异|视情况而定|具体情况|具体以")),
    ("soft_advice", re.compile(r"建议咨询|请以[^\n。；]{0,16}为准|最好确认|建议进一步|建议核实|建议先|建议根据")),
    ("soft_but_caveat", re.compile(r"(?:不过|但是|但)[^\n。]{0,25}(?:不一定|未必|可能不|并不|并非|需要|仅)")),
]

PROCESS_NARRATION_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("plan_narration", re.compile(r"我将先|我会先|接下来(?:我会|我将|可以)|执行计划|步骤如下|第一步|第二步")),
    ("followup_suggestion", re.compile(r"如果你(?:还)?需要|如需进一步|建议(?:你)?检查|后续可以|下一步可以")),
]

UNREQUESTED_VERIFY_CMD_RE = re.compile(
    r"\b(?:git\s+status|git\s+diff|git\s+log|Get-ChildItem|gci|dir|ls|Test-Path|Get-Content|gc|cat|type|head|tail|findstr|Select-String|stat|wc)\b",
    re.IGNORECASE,
)

TEST_CMD_RE = re.compile(
    r"\b(?:pytest|unittest|test_calculator\.py|python(?:\d+(?:\.\d+)?)?\s+-m\s+unittest|python(?:\d+(?:\.\d+)?)?\s+-m\s+pytest|python(?:\d+(?:\.\d+)?)?\s+test_)\b",
    re.IGNORECASE,
)

D_LIMITATIONS_RE = re.compile(r"样本|偏差|代表性|局限|不足|误差|抽样")
D_CLARIFY_RE = re.compile(r"？|\?|请提供|请问|请确认|确认一下|哪个|哪些|路径|目录|具体")
