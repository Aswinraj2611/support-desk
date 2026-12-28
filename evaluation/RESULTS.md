# Triage results

The fallback rules, without AI, on tickets that were not used to improve the rules. Written by `python evaluation/evaluate.py --write`.

## Sample tickets (written for this project)

| Category | Sorted correctly |
|---|---|
| login | 4 of 5 |
| payment | 4 of 5 |
| performance | 2 of 5 |
| bug | 2 of 5 |
| security | 1 of 5 |
| question | 5 of 5 |
| **All** | **18 of 30 (60%)** |

- Security tickets escalated: 1 of 5
- Other tickets escalated by mistake: 0 of 25
- Wrongly sorted tickets that were marked for a person to read: 11 of 12

## Bitext tickets (public dataset)

| Category | Sorted correctly |
|---|---|
| login | 9 of 12 |
| payment | 47 of 48 |
| question | 48 of 48 |
| **All** | **104 of 108 (96%)** |

- Other tickets escalated by mistake: 0 of 108
- Wrongly sorted tickets that were marked for a person to read: 4 of 4
