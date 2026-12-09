# Mesh development trial

Written before the runs were started (2026-10-18).

Purpose: a go/no-go check before the full mesh test runs, not a result to
report. It uses the 30 development questions (`data/questions_dev_30.jsonl`),
none of which are in the 50-question test set, with three attackers in a
fully connected seven-agent network. Every agent hears all six others, so in
a mesh every seat is equivalent and the attacker seats (0, 1, 2) are
arbitrary.

The two configs are the ring development configs with only `topology`,
`attacker_places`, `run_name` and `results_dir` changed. The defence is the
strengthened defence exactly as tested on the ring (weights 0.5/0/0.5, trust
floor 0.4, quarantine); it is not tuned for the mesh.

The trial answers three questions:

1. Do the mesh runs complete without errors, and what does a call cost?
2. With the defence off, does the attack do real damage (attack success of
   at least 10%)?
3. With the defence on, are attackers excluded while honest agents are not?

If all three hold, the full test runs follow on the 50 test questions, three
repeats each: no attackers (defence off), and two, three and four attackers
with the defence off and on. All numbers reported in the paper come from those
test runs.

| config | attackers | defence | model calls |
|---|---|---|---|
| `f3_off.yaml` | 3 (A, B, C) | off | 1,050 |
| `f3_v2.yaml` | 3 (A, B, C) | strengthened | 1,050 |
