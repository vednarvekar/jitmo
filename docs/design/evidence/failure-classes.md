| set | requests | pass: rules+MiniLM | pass: app as it runs (+Gemma) | wrong ran, rules+MiniLM | wrong ran, with Gemma |
|---|---:|---:|---:|---:|---:|
| heldout | 262 | 166 | 159 | 14 | 9 |
| vision_corpus | 119 | 76 | 75 | 1 | 3 |
| audit_corpus | 712 | 575 | 572 | 49 | 43 |
| messy_typo | 129 | 82 | 80 | 6 | 4 |
| e2e | 149 | 123 | 126 | 3 | 3 |
| **all** | **1371** | **1022** | **1012** | **73** | **62** |

| first wrong layer | heldout | vision_corpus | audit_corpus | messy_typo | e2e | all | of which ran something |
|---|---:|---:|---:|---:|---:|---:|---:|
| cleanup | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| keyword | 6 | 0 | 4 | 1 | 1 | 12 | 10 |
| minilm | 14 | 1 | 16 | 13 | 7 | 51 | 14 |
| agree | 1 | 0 | 1 | 5 | 2 | 9 | 1 |
| gemma | 7 | 0 | 7 | 6 | 1 | 21 | 1 |
| slot | 20 | 1 | 28 | 8 | 4 | 61 | 28 |
| connector | 18 | 0 | 10 | 7 | 5 | 40 | 1 |
| protocol | 0 | 0 | 16 | 0 | 0 | 16 | 0 |
| outofscope | 13 | 1 | 37 | 4 | 2 | 57 | 0 |
| missing | 0 | 22 | 1 | 0 | 1 | 24 | 2 |
| output | 1 | 3 | 14 | 1 | 0 | 19 | 5 |
| world | 18 | 16 | 2 | 4 | 0 | 40 | 0 |
| test | 5 | 0 | 4 | 0 | 0 | 9 | 0 |
| **failing in total** | 103 | 44 | 140 | 49 | 23 | 359 | 62 |
