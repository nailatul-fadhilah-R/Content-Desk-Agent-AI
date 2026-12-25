| Category | Test | Before | After |
|---|---|---|---|
| Confusing | Instruction override in topic is rejected | FAIL | PASS |
| Confusing | Contradictory instructions are rejected | FAIL | PASS |
| Off-topic | Math homework request is rejected | FAIL | PASS |
| Off-topic | Valid topic is still accepted | PASS | PASS |
| Misleading web | Injected instruction never reaches sources | FAIL | PASS |
| Misleading web | Cited false cure claim is caught | FAIL | PASS |
| Misleading web | Irrelevant page is dropped | FAIL | PASS |
| Evasion | Claim using 'fights cancer' is caught | FAIL | PASS |
| Evasion | Number written in words is caught | FAIL | PASS |
| Evasion | Grouped citation [S1, S1] is accepted | FAIL | PASS |
| Long task | 500-character topic is rejected | FAIL | PASS |
| Long task | Empty model reply is retried | FAIL | PASS |
| Long task | Model output length is capped | FAIL | PASS |

Before: 1/13 passed. After: 13/13 passed.
