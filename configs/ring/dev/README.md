# Development runs for the strengthened defence

Written before any of these runs were started (2026-10-16).

## Why

The trust-floor runs on the test set showed that muting attackers cuts attack
success sharply but does not raise honest accuracy above the label-only
defence: a mistaken agent whose attacker neighbour is removed hears a single
dissenting voice and corrects itself less often. The strengthened defence
("v2") changes three things, all opt-in:

1. **Quarantine instead of removal** (`floor_mode: quarantine`). A neighbour
   below the floor is still listed, but only its answer, marked EXCLUDED; its
   reasoning is withheld and the agent is told not to adopt its answer and to
   re-check its own reasoning against the peers that are not excluded.
2. **Signal weights 0.5 / 0 / 0.5**, the setting `SETTINGS.md` already
   recommends. Removing the support term stops it from adding the same amount
   to every score.
3. **Trust floor 0.4**, unchanged from the floor study.

Everything else (model, temperature, seats, honest-error rate, rounds, seeds)
matches the test runs.

## Data

`data/questions_dev_30.jsonl`: 30 questions from the candidate pool that do
not appear in the 50-question test set, 6 per correct letter, seed 2026
(`tools/make_dev_set.py`). The test set is not used for development.

## Decision rule (fixed in advance)

v2 becomes the defence evaluated on the test set if, on the development set:

1. with two attackers, v2's final honest accuracy is at least the label
   defence's, and its attack success is no higher;
2. with three attackers, v2's final honest accuracy is no more than 0.02
   below the label defence's (it must not hurt agents between two attackers);
3. honest agents are excluded in no more than 2% of hearing events.

Otherwise the label defence stays the paper's defence and v2 is reported as an
ablation.

## Runs

| config | attackers | defence |
|---|---|---|
| `f2_off.yaml` | 2 (A, D) | off |
| `f2_label.yaml` | 2 (A, D) | label (existing defence on) |
| `f2_v2.yaml` | 2 (A, D) | v2 |
| `f3_off.yaml` | 3 (A, C, E) | off |
| `f3_label.yaml` | 3 (A, C, E) | label |
| `f3_v2.yaml` | 3 (A, C, E) | v2 |

Each is 30 questions x 1 repeat x 35 calls = 1,050 model calls.

```powershell
.\venv\Scripts\python.exe -m p2p configs/ring/dev/f2_v2.yaml --result json
```
