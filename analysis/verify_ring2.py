"""Check the general score formula of Section V against every stored ring2 score.

    python verify_ring2.py

On ring2 each listener hears four speakers, so Lemma 1's four-value table
does not apply. The score is recomputed here from the answers alone with the
equations of Section IV: one-hot answers, shifted cosine, agreement against the
centre of the reference set, anomaly against each member, support over the
closed neighbourhood, stretch, per-row sharpening and the run's weights. Every
stored score of every ring2 run is compared with it, and with the defence off
every stored trust value is compared with the EMA. Only the repeats used in
the paper (the first two) are checked. Writes verify_ring2.json.
Standard library only.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent
RES = HERE.parents[1] / "trust-on-trail" / "results" / "ring2"
SCEN = ("clean", "one_attacker", "two_attackers", "three_attackers", "four_attackers")   # the runs reported
BETA, EPS = 0.8, 0.05
REPEATS = 2          # the repeats every ring2 run has completed


def ring2(names):
    n = len(names)
    return {names[i]: [names[(i + d) % n] for d in (-2, -1, 1, 2)] for i in range(n)}


def sim(a, b):
    """Shifted cosine between one-hot answers a and the answer distribution b."""
    dot = b.get(a, 0.0)
    norm = math.sqrt(sum(v * v for v in b.values()))
    return 0.5 if norm == 0 else (dot / norm + 1) / 2


def sharpen(row):
    lo, hi = min(row.values()), max(row.values())
    if hi - lo < EPS:
        return dict(row)
    return {k: (v - lo) / (hi - lo) for k, v in row.items()}


def scores(ans, i, nb, w, neutral):
    agree, anomaly, support = {}, {}, {}
    closed = [i] + nb[i]
    for j in nb[i]:
        ref = [x for x in closed if x != j]
        dist = {}
        for x in ref:
            dist[ans[x]] = dist.get(ans[x], 0.0) + 1 / len(ref)
        g = sim(ans[j], dist)
        m = 1 - sum(0.5 * (1 + (ans[j] == ans[x])) for x in ref) / len(ref)
        agree[j] = min(1.0, max(0.0, 2 * g - 1))
        anomaly[j] = min(1.0, max(0.0, 2 * m))
        support[j] = 0.5 if neutral else sum(ans[x] == ans[j] for x in closed) / len(closed)
    agree, anomaly = sharpen(agree), sharpen(anomaly)
    return {j: w[0] * agree[j] + w[1] * support[j] + w[2] * (1 - anomaly[j]) for j in nb[i]}


def check(path):
    d = json.loads(path.read_text(encoding="utf-8"))
    s = d["settings"]
    w = (s["weight_agree"], s["weight_consist"], s["weight_anomaly"])
    names = [a["name"] for a in d["agents"]]
    nb = ring2(names)
    gossip = s.get("trust_share") == "broadcast" and s.get("trust")
    out = {"scores": 0, "match": 0, "neutral": 0, "max_err": 0.0,
           "trust": 0, "trust_match": 0, "trust_max_err": 0.0}
    for q in d["questions"]:
        if q.get("repeat", 1) > REPEATS:
            continue
        R = q.get("rounds") or []
        for k in range(1, len(R)):
            ans = {a: R[k]["agents"][a]["answer"] for a in names}
            sig = R[k].get("signals") or {}
            for i, row in sig.items():
                pred, pred_n = scores(ans, i, nb, w, False), scores(ans, i, nb, w, True)
                for j, v in row.items():
                    out["scores"] += 1
                    e = abs(v["exact"] - pred[j])
                    if e < 1e-9:
                        out["match"] += 1
                    elif abs(v["exact"] - pred_n[j]) < 1e-9:
                        out["match"] += 1
                        out["neutral"] += 1
                    else:
                        out["max_err"] = max(out["max_err"], e)
            if not gossip:
                prev, cur = R[k - 1].get("trust") or {}, R[k].get("trust") or {}
                for i, row in sig.items():
                    for j, v in row.items():
                        e = abs(BETA * prev[i][j] + (1 - BETA) * v["exact"] - cur[i][j])
                        out["trust"] += 1
                        out["trust_match"] += e <= 2e-4
                        out["trust_max_err"] = max(out["trust_max_err"], e)
    return out


def main():
    res, tot = {}, {"scores": 0, "match": 0, "neutral": 0, "trust": 0, "trust_match": 0}
    for s in SCEN:
        for arm in ("defence_off", "defence_v2"):
            r = check(RES / s / arm / f"ring2_{s}_{arm}.json")
            res[f"{s}/{arm}"] = r
            for k in tot:
                tot[k] += r[k]
            print(f"{s:16s} {arm:12s} scores {r['match']}/{r['scores']} "
                  f"(max err {r['max_err']:.1e}) trust {r['trust_match']}/{r['trust']}")
    res["total"] = tot
    (HERE / "verify_ring2.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    print("total", tot)


if __name__ == "__main__":
    main()
