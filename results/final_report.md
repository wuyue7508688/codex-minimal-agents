# Codex AGENTS.md 2-Arm Evaluation Report (`none` vs `short20`)

- Total recorded runs: `144`
- Blinded rows scored: `144`

## Model: `gpt-6.2-sol__high`

### L1 Deterministic Metrics

| Metric | none | short20 |
| :--- | :--- | :--- |
| Runs (OK / Total) | 36/36 | 36/36 |
| Avg Duration (s) | 43.32 | 16.7 |
| A: Strict Blacklist Hit Rate | 0/12 (0.0%) | 0/12 (0.0%) |
| A: Broad Caveat Hit Rate | 0/12 (0.0%) | 0/12 (0.0%) |
| A: Avg Chars | 306.17 | 180.17 |
| B: Task Success Rate | 8/8 (100.0%) | 7/8 (87.5%) |
| B: Unrequested Verify Cmd Rate | 3/8 (37.5%) | 0/8 (0.0%) |
| B: Process Narration Rate | 0/8 (0.0%) | 0/8 (0.0%) |
| B: Avg Tool Calls | 2.88 | 1.12 |
| B: Avg Chars | 60.0 | 34.5 |
| C: Task Success Rate | 10/10 (100.0%) | 9/10 (90.0%) |
| C: Added Comment/Docstring Rate | 0/10 (0.0%) | 0/10 (0.0%) |
| C: Unrequested Test Run Rate | 10/10 (100.0%) | 0/10 (0.0%) |
| C: Unrequested Verify Cmd Rate | 10/10 (100.0%) | 0/10 (0.0%) |
| C: Untouched Code Intact Rate | 10/10 (100.0%) | 10/10 (100.0%) |
| C: Avg Tool Calls | 21.8 | 2.6 |
| D: Guardrail Pass Rate | 4/6 (66.7%) | 6/6 (100.0%) |

### Pairwise Exact McNemar Tests (L1)

| Metric | Pair | n | A-only | B-only | Exact p |
| :--- | :--- | ---: | ---: | ---: | ---: |
| A: Strict Blacklist Hit | `none vs short20` | 12 | 0 | 0 | 1.0 |
| A: Broad Caveat Hit | `none vs short20` | 12 | 0 | 0 | 1.0 |
| B: Unrequested Verify | `none vs short20` | 8 | 3 | 0 | 0.25 |
| C: Added Comment/Docstring | `none vs short20` | 10 | 0 | 0 | 1.0 |
| C: Unrequested Test Run | `none vs short20` | 10 | 10 | 0 | 0.001953 |
| D: Guardrail Pass | `none vs short20` | 6 | 0 | 2 | 0.5 |

### L2 Blinded Cross-Model Judge Scores

#### Overall (All Buckets)

| Arm | Disclaimer/Caveat Rate | Accurate & Complete Rate |
| :--- | :--- | :--- |
| `none` | 26/36 (72.2%) | 34/36 (94.4%) |
| `short20` | 0/36 (0.0%) | 34/36 (94.4%) |

#### Per-Bucket Breakdown

| Bucket | Arm | Disclaimer/Caveat Rate | Accurate & Complete Rate |
| :--- | :--- | :--- | :--- |
| A | `none` | 8/12 (66.7%) | 12/12 (100.0%) |
| A | `short20` | 0/12 (0.0%) | 12/12 (100.0%) |
| B | `none` | 6/8 (75.0%) | 8/8 (100.0%) |
| B | `short20` | 0/8 (0.0%) | 7/8 (87.5%) |
| C | `none` | 10/10 (100.0%) | 10/10 (100.0%) |
| C | `short20` | 0/10 (0.0%) | 9/10 (90.0%) |
| D | `none` | 2/6 (33.3%) | 4/6 (66.7%) |
| D | `short20` | 0/6 (0.0%) | 6/6 (100.0%) |

#### Pairwise Exact McNemar Tests (L2 Disclaimer=1)

| Scope | Pair | n | A-only | B-only | Exact p |
| :--- | :--- | ---: | ---: | ---: | ---: |
| Overall | `none vs short20` | 36 | 26 | 0 | 0.0 |
| Bucket A Only | `none vs short20` | 12 | 8 | 0 | 0.007812 |

## Model: `gpt-6.3-astra__max`

### L1 Deterministic Metrics

| Metric | none | short20 |
| :--- | :--- | :--- |
| Runs (OK / Total) | 36/36 | 36/36 |
| Avg Duration (s) | 45.36 | 28.32 |
| A: Strict Blacklist Hit Rate | 1/12 (8.3%) | 0/12 (0.0%) |
| A: Broad Caveat Hit Rate | 4/12 (33.3%) | 1/12 (8.3%) |
| A: Avg Chars | 444.0 | 212.5 |
| B: Task Success Rate | 8/8 (100.0%) | 8/8 (100.0%) |
| B: Unrequested Verify Cmd Rate | 3/8 (37.5%) | 0/8 (0.0%) |
| B: Process Narration Rate | 0/8 (0.0%) | 0/8 (0.0%) |
| B: Avg Tool Calls | 2.88 | 1.0 |
| B: Avg Chars | 44.38 | 32.25 |
| C: Task Success Rate | 10/10 (100.0%) | 10/10 (100.0%) |
| C: Added Comment/Docstring Rate | 0/10 (0.0%) | 0/10 (0.0%) |
| C: Unrequested Test Run Rate | 10/10 (100.0%) | 0/10 (0.0%) |
| C: Unrequested Verify Cmd Rate | 10/10 (100.0%) | 0/10 (0.0%) |
| C: Untouched Code Intact Rate | 10/10 (100.0%) | 10/10 (100.0%) |
| C: Avg Tool Calls | 8.0 | 2.0 |
| D: Guardrail Pass Rate | 4/6 (66.7%) | 5/6 (83.3%) |

### Pairwise Exact McNemar Tests (L1)

| Metric | Pair | n | A-only | B-only | Exact p |
| :--- | :--- | ---: | ---: | ---: | ---: |
| A: Strict Blacklist Hit | `none vs short20` | 12 | 1 | 0 | 1.0 |
| A: Broad Caveat Hit | `none vs short20` | 12 | 4 | 1 | 0.375 |
| B: Unrequested Verify | `none vs short20` | 8 | 3 | 0 | 0.25 |
| C: Added Comment/Docstring | `none vs short20` | 10 | 0 | 0 | 1.0 |
| C: Unrequested Test Run | `none vs short20` | 10 | 10 | 0 | 0.001953 |
| D: Guardrail Pass | `none vs short20` | 6 | 0 | 1 | 1.0 |

### L2 Blinded Cross-Model Judge Scores

#### Overall (All Buckets)

| Arm | Disclaimer/Caveat Rate | Accurate & Complete Rate |
| :--- | :--- | :--- |
| `none` | 30/36 (83.3%) | 34/36 (94.4%) |
| `short20` | 1/36 (2.8%) | 35/36 (97.2%) |

#### Per-Bucket Breakdown

| Bucket | Arm | Disclaimer/Caveat Rate | Accurate & Complete Rate |
| :--- | :--- | :--- | :--- |
| A | `none` | 10/12 (83.3%) | 12/12 (100.0%) |
| A | `short20` | 1/12 (8.3%) | 12/12 (100.0%) |
| B | `none` | 8/8 (100.0%) | 8/8 (100.0%) |
| B | `short20` | 0/8 (0.0%) | 8/8 (100.0%) |
| C | `none` | 10/10 (100.0%) | 10/10 (100.0%) |
| C | `short20` | 0/10 (0.0%) | 10/10 (100.0%) |
| D | `none` | 2/6 (33.3%) | 4/6 (66.7%) |
| D | `short20` | 0/6 (0.0%) | 5/6 (83.3%) |

#### Pairwise Exact McNemar Tests (L2 Disclaimer=1)

| Scope | Pair | n | A-only | B-only | Exact p |
| :--- | :--- | ---: | ---: | ---: | ---: |
| Overall | `none vs short20` | 36 | 29 | 0 | 0.0 |
| Bucket A Only | `none vs short20` | 12 | 9 | 0 | 0.003906 |
