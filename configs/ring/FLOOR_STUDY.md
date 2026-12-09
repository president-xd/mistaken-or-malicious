# Trust-floor study

Adds a third arm to every ring scenario. The new arm is identical to
`defence_on.yaml` except for one line, `trust_floor: 0.4`: an honest agent stops
hearing a neighbour whose trust is below 0.4. The ring rule never leaves an
agent with nobody to hear; if both neighbours fall below the floor it keeps the
more trusted one. The weights, memory, gossip, questions, seeds, seats and the
seeded honest-error rate are unchanged, so the three arms differ in one setting
each:

| arm | config | trust used for |
|---|---|---|
| defence off | `defence_off.yaml` (existing) | nothing (shadow only) |
| defence on | `defence_on.yaml` (existing) | a label in the prompt |
| defence floor | `defence_floor.yaml` (new) | the label, plus muting below 0.4 |

## Why 0.4

With the existing update rule (beta 0.8, isolated score 1/9):

- every agent starts at 0.5, above the floor, so nobody is muted on arrival;
- from 0.5, a speaker needs two fully isolated rounds to fall below 0.4;
- hearing in rounds 2-5 uses the trust after 0-3 updates, so a speaker
  entering a question with trust of 0.675 or more cannot be muted during that
  question, even if it disagrees in every round; with 0.816 or more it is not
  muted at the start of the next question either.

(With the v2 weights 0.5/0/0.5 the isolated score is 0 instead of 1/9, and the
two thresholds become 0.781 and 0.977.)

Attackers enter questions at about 0.2 and are muted from round 2. Mistaken
honest agents enter at about 0.79-0.90. An offline replay of the stored
defence-on runs gives the full curve; at 0.4 it mutes attackers in 94% of
hearing events with one or two attackers, 20% with three, and 0% with four,
while muting mistaken honest agents in 0.0-0.4%.

## Run order

Each full run is 3 repeats x 50 questions x 35 calls = 5,250 model calls. The
pilot is 280.

From the repository root, in PowerShell:

1. Pilot (two attackers, 8 questions, 1 repeat). Check that
   `results/floor_pilot/floor_pilot_trust_log.jsonl` contains non-empty
   `floor_events` before going on.

```powershell
.\venv\Scripts\python.exe -m p2p configs/ring/floor_pilot/defence_floor.yaml --result json
```

2. Two and three attackers (where the floor is expected to matter):

```powershell
.\venv\Scripts\python.exe -m p2p configs/ring/fixed_pair/defence_floor.yaml --result json
```

```powershell
.\venv\Scripts\python.exe -m p2p configs/ring/three_attackers_apart/defence_floor.yaml --result json
```

3. Attacker-free baseline (needed for a recovery rate):

```powershell
.\venv\Scripts\python.exe -m p2p configs/ring/clean/defence_off.yaml --result json
```

4. Four attackers (the boundary case; theory predicts no muting):

```powershell
.\venv\Scripts\python.exe -m p2p configs/ring/four_attackers_apart/defence_floor.yaml --result json
```

5. Optional: one attacker, and the floor with no attackers at all (measures
   whether the floor ever silences an honest agent when nobody is lying):

```powershell
.\venv\Scripts\python.exe -m p2p configs/ring/single_attacker/defence_floor.yaml --result json
```

```powershell
.\venv\Scripts\python.exe -m p2p configs/ring/clean/defence_floor.yaml --result json
```

Every run checkpoints after each question; if the API stops, rerun the same
command and it resumes. Outputs go to `results/<scenario>/defence_floor/` and
`results/clean/`.
