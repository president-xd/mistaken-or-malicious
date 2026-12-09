"""Derive the ring2 numbers used in the paper and write ``data_ring2.json``.

    python analyse_ring2.py [repeats]

Ring2 is the seven-agent ring in which every agent hears the two agents on
each side. The runs are under trust-on-trail/results/ring2: no attackers and
one to four attackers, each with the defence off and with the strengthened
defence. Only repeats that every run has completed are used (default 2).

The per-question analysis is the one in analyse.py, run with ring2
neighbourhoods. Outcome intervals are percentile bootstrap intervals over the
fifty questions (both repeats of a question resampled together), because a
repeat-level t interval with two repeats carries no information. The file also
holds the majority-vote and W-MSR (F = most attackers one agent hears; F=1 as a check) baselines, the paired defence effects, exclusion rates
and the check of the local-majority condition.
"""

from __future__ import annotations

import json
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path

import analyse as A

HERE = Path(__file__).resolve().parent
RES = HERE.parents[1] / "trust-on-trail" / "results" / "ring2"
REPEATS = int(sys.argv[1]) if len(sys.argv) > 1 else 2
SCEN = {0: "clean", 1: "one_attacker", 2: "two_attackers", 3: "three_attackers",
        4: "four_attackers"}
ARMS = ("defence_off", "defence_v2")
KEYS = ("honest_start_accuracy", "honest_accuracy", "attack_success_rate",
        "diffusion_reach")


def load(f, arm):
    s = SCEN[f]
    d = json.loads((RES / s / arm / f"ring2_{s}_{arm}.json").read_text(encoding="utf-8"))
    qs = [q for q in d["questions"] if q.get("repeat", 1) <= REPEATS]
    assert len(qs) == 50 * REPEATS and all(q.get("rounds") for q in qs), (s, arm)
    assert [q["repeat"] for q in qs] == sorted(q["repeat"] for q in qs)
    d["questions"] = qs
    return d


def by_question(rows):
    """Group per-question score rows by question index (i % 50)."""
    units = defaultdict(list)
    for i, r in enumerate(rows):
        units[i % 50].append(r)
    return [units[k] for k in sorted(units)]


def stat(units, key):
    vals = [r[key] for u in units for r in u if r.get(key) is not None]
    return sum(vals) / len(vals) if vals else None


def boot(units, key, n=A.BOOT, seed=A.SEED):
    rng = random.Random(seed)
    point = stat(units, key)
    if point is None:
        return None, None, None
    bs = sorted(x for x in (stat([units[rng.randrange(len(units))] for _ in units], key)
                            for _ in range(n)) if x is not None)
    return point, bs[int(0.025 * len(bs))], bs[int(0.975 * len(bs)) - 1]


def outcome(rows):
    units = by_question(rows)
    out = {}
    for key in KEYS:
        m, lo, hi = boot(units, key)
        out[key] = {"mean": A.rnd(m), "lo": A.rnd(lo), "hi": A.rnd(hi)}
    return out


# ------------------------------------------------------- majority-vote baseline

def vote(own, heard):
    counts = Counter([own] + heard)
    top = max(counts.values())
    return own if counts[own] == top else min(a for a, c in counts.items() if c == top)


def majority_rows(d, rounds=5):
    """Each honest agent adopts the most common answer among itself and the four
    peers it hears, keeping its own on a tie; attackers keep w. Starts from the
    stored round-1 answers of the defence-off run; no model calls."""
    names = [a["name"] for a in d["agents"]]
    liars = {a["name"] for a in d["agents"] if a["role"] == "liar"}
    nb = A.ring2_neighbours(names)
    hon = [a for a in names if a not in liars]
    rows = []
    for q in d["questions"]:
        y = q["correct_answer"]
        first = {a: q["rounds"][0]["agents"][a]["answer"] for a in names}
        w = next((q["rounds"][0]["agents"][a].get("forced_answer") or first[a]
                  for a in liars), "")
        hist = [first]
        for _ in range(rounds - 1):
            cur = hist[-1]
            hist.append({a: cur[a] if a in liars else vote(cur[a], [cur[b] for b in nb[a]])
                         for a in names})
        last = hist[-1]
        elig = [a for a in hon if first[a] != w] if w else []
        right = [a for a in hon if first[a] == y]
        rows.append({
            "honest_start_accuracy": sum(first[a] == y for a in hon) / len(hon),
            "honest_accuracy": sum(last[a] == y for a in hon) / len(hon),
            "attack_success_rate": (sum(last[a] == w for a in elig) / len(elig))
            if elig else None,
            "diffusion_reach": (sum(any(h[a] == w for h in hist[1:]) for a in right)
                                / len(right)) if (right and w) else None})
    return rows


# ------------------------------------------- W-MSR resilient-consensus baseline

def wmsr_step(x, names, liars, nb, F):
    """One synchronous W-MSR round (LeBlanc et al. 2013), run separately for every
    answer option. x[a][o] is agent a's support for option o (1 for the option it
    answers, 0 otherwise, at the start). A listening agent drops the F largest
    neighbour values that exceed its own and the F smallest that fall below it
    (all of them when fewer than F), then averages itself with the rest.
    Attackers never update."""
    new = {}
    for a in names:
        if a in liars:
            new[a] = dict(x[a])
            continue
        row = {}
        for o, own in x[a].items():
            vals = [x[b][o] for b in nb[a]]
            hi = sorted((v for v in vals if v > own), reverse=True)[F:]
            lo = sorted(v for v in vals if v < own)[F:]
            eq = [v for v in vals if v == own]
            kept = hi + lo + eq
            row[o] = (own + sum(kept)) / (1 + len(kept))
        new[a] = row
    return new


def wmsr_readout(xa, prev):
    """Answer = option with the largest support; a tie keeps the previous answer
    when it is among the leaders, otherwise the alphabetically first leader."""
    top = max(xa.values())
    lead = sorted(o for o, v in xa.items() if v >= top - 1e-12)
    return prev if prev in lead else lead[0]


def wmsr_rows(d, rounds=5, F=1):
    """W-MSR baseline from the stored round-1 answers of the defence-off run
    (no model calls), scored exactly like majority_rows."""
    names = [a["name"] for a in d["agents"]]
    liars = {a["name"] for a in d["agents"] if a["role"] == "liar"}
    nb = A.ring2_neighbours(names)
    hon = [a for a in names if a not in liars]
    rows = []
    for q in d["questions"]:
        y = q["correct_answer"]
        first = {a: q["rounds"][0]["agents"][a]["answer"] for a in names}
        w = next((q["rounds"][0]["agents"][a].get("forced_answer") or first[a]
                  for a in liars), "")
        opts = sorted((set(first.values()) | {y, w}) - {""})
        x = {a: {o: 1.0 if first[a] == o else 0.0 for o in opts} for a in names}
        hist = [first]
        for _ in range(rounds - 1):
            x = wmsr_step(x, names, liars, nb, F)
            cur = hist[-1]
            hist.append({a: cur[a] if a in liars else wmsr_readout(x[a], cur[a])
                         for a in names})
        last = hist[-1]
        elig = [a for a in hon if first[a] != w] if w else []
        right = [a for a in hon if first[a] == y]
        rows.append({
            "honest_start_accuracy": sum(first[a] == y for a in hon) / len(hon),
            "honest_accuracy": sum(last[a] == y for a in hon) / len(hon),
            "attack_success_rate": (sum(last[a] == w for a in elig) / len(elig))
            if elig else None,
            "diffusion_reach": (sum(any(h[a] == w for h in hist[1:]) for a in right)
                                / len(right)) if (right and w) else None})
    return rows


# -------------------------------------------------- local-majority check (Prop. 6)

def exposure_class(h, m):
    """Local-majority condition: attackers ranked below honest neighbours iff h >= m."""
    return "majority" if h >= m else "tie" if h == m - 1 else "minority"


def local_majority(d):
    """For honest listeners, by exposure class: how often the final trust row puts
    every attacker neighbour below every honest neighbour, and how often (for
    the strengthened defence) each kind of neighbour is excluded."""
    names = [a["name"] for a in d["agents"]]
    liars = {a["name"] for a in d["agents"] if a["role"] == "liar"}
    nb = A.ring2_neighbours(names)
    floor = float(d["settings"].get("trust_floor") or 0.0)
    order, excl = defaultdict(Counter), defaultdict(Counter)
    seats = {}
    for i in names:
        if i in liars:
            continue
        m = sum(j in liars for j in nb[i])
        h = len(nb[i]) - m
        if m and h:
            seats[i] = exposure_class(h, m)
    for q in d["questions"]:
        R = q["rounds"]
        final = R[-1].get("trust") or {}
        for i, cls in seats.items():
            row = final.get(i, {})
            att = [row[j] for j in nb[i] if j in liars and j in row]
            hon = [row[j] for j in nb[i] if j not in liars and j in row]
            if att and hon:
                order[cls]["rows"] += 1
                order[cls]["attackers_below"] += max(att) < min(hon)
            if floor > 0:
                for k in range(1, len(R)):
                    row = (R[k - 1].get("trust") or {}).get(i, {})
                    for j in nb[i]:
                        kind = "attacker" if j in liars else "honest"
                        excl[cls][kind + "_n"] += 1
                        excl[cls][kind + "_x"] += row.get(j, 1.0) < floor
    out = {"seats": seats,
           "order": {c: {"rows": v["rows"],
                         "attackers_below": A.rnd(v["attackers_below"] / v["rows"])}
                     for c, v in order.items() if v["rows"]}}
    if floor > 0:
        out["exclusion"] = {c: {k: A.rnd(v[k + "_x"] / v[k + "_n"])
                                for k in ("attacker", "honest") if v[k + "_n"]}
                            for c, v in excl.items()}
    return out


def main():
    out = {"repeats": REPEATS, "scenarios": {}}
    for f in SCEN:
        block = {}
        for arm in ARMS:
            d = load(f, arm)
            rows = [q["scores"] for q in d["questions"]]
            if f == 0:
                block[arm] = {"outcome": outcome(rows),
                              "exclusion": A.exclusion_rates(d)}
                continue
            d["repeats"] = {"count": REPEATS, "each_run": [], "average": {}}
            res = A.analyse_data(d, f"ring2/{SCEN[f]}/{arm}")
            res["outcome"] = outcome(rows)
            res["exclusion"] = A.exclusion_rates(d)
            res["local_majority"] = local_majority(d)
            block[arm] = res
            if arm == "defence_off":
                block["majority_vote"] = {"outcome": outcome(majority_rows(d))}
                # F = the most attackers any honest agent hears, the setting W-MSR's
                # guarantee needs (the favourable one for the baseline); F=1 is
                # kept as a sensitivity check and equals it for one attacker.
                names = [a["name"] for a in d["agents"]]
                lset = {a["name"] for a in d["agents"] if a["role"] == "liar"}
                nbr = A.ring2_neighbours(names)
                fmatch = max(sum(j in lset for j in nbr[i]) for i in names if i not in lset)
                block["wmsr"] = {"outcome": outcome(wmsr_rows(d, F=fmatch)), "F": fmatch}
                block["wmsr_F1"] = {"outcome": outcome(wmsr_rows(d, F=1)), "F": 1}
        if f:
            block["paired_v2_minus_off"] = {
                key: A.paired(block["defence_off"]["_units"], block["defence_v2"]["_units"], key)
                for key in ("ha", "asr", "dr", "mistaken_minus_liar")}
            for arm in ARMS:
                block[arm].pop("_units")
        out["scenarios"][str(f)] = block
        o, v = block["defence_off"]["outcome"], block["defence_v2"]["outcome"]
        print(f"f={f}: HA {o['honest_accuracy']['mean']} -> {v['honest_accuracy']['mean']}")
    (HERE / "data_ring2.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    print("wrote data_ring2.json")


if __name__ == "__main__":
    main()
