# Ring2 test runs

Written before the runs were started (2026-10-18).

Ring2 is the ring with second neighbours: each of the seven agents hears the
two agents on each side (offsets -2, -1, +1, +2), so four peers instead of
two. It was added to test the local-majority prediction of the analysis
(Proposition 3): a defence built on local agreement can protect an honest
agent only if that agent hears more honest voices than attackers when it
judges an attacker. On the ring, three or four spread attackers surround some
honest agents and the prediction says no defence can help them; ring2 is the
smallest change to the ring under which every honest agent keeps an honest
local majority with three spread attackers.

The development trial (`dev/`, 30 development questions, one repeat, three
attackers at seats 0, 2, 4) was the go/no-go check. It is not reported as a
result. All numbers reported in the paper come from the runs below, on the 50
test questions with three repeats.

The defence is the strengthened defence exactly as on the ring (weights
0.5/0/0.5, trust floor 0.4, quarantine). It is not tuned for ring2. Attacker
seats are the ring seats.

| scenario | attackers | seats | attackers heard by each honest agent |
|---|---|---|---|
| `clean` | 0 | – | 0 |
| `one_attacker` | 1 | 0 | 1 or 0 |
| `two_attackers` | 2 | 0, 3 | 1 or 2 |
| `three_attackers` | 3 | 0, 2, 4 | 2 (of 4) for every honest agent |
| `four_attackers` | 4 | 0, 2, 4, 6 | 2 or 3 (of 4); agents B and F are outnumbered |

Each scenario has `defence_off.yaml` and `defence_v2.yaml`; ten runs of about
5,250 model calls each.

Expected from the analysis: the defence removes most of the damage with one to
three attackers; with four attackers, agents B and F hear three attackers and
one honest agent, so the defence is expected to help them less.
