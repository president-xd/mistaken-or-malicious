"""Derive every number used in the mistaken-vs-malicious paper.

Reads the eight stored ring runs (one to four attackers, defence off and on,
three repeats of fifty questions each) and writes ``data.json``. Every table,
figure and prose number in the manuscript is generated from that file; nothing
is typed by hand.

Run from anywhere:

    python analyse.py [path/to/trust-on-trail/results]

Only the standard library is used, so the numbers can be regenerated on any
machine with Python 3.10+.
"""

from __future__ import annotations

import json
import math
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
RESULTS = Path(sys.argv[1]) if len(sys.argv) > 1 else (
    HERE.parents[1] / "trust-on-trail" / "results")

RUNS = {
    1: "single_attacker/{arm}/single_attacker_{arm}.json",
    2: "fixed_pair/{arm}/fixed_pair_{arm}.json",
    3: "three_attackers_apart/{arm}/three_attackers_apart_{arm}.json",
    4: "four_attackers_apart/{arm}/four_attackers_apart_{arm}.json",
}
ARMS = ("defence_off", "defence_on")
BOOT = 2000
SEED = 7

BETA = 0.8
SCORE_TABLE = {           # closed-form ring scores, Section IV
    "unanimous": 1.0,
    "backed_by_listener": 8 / 9,
    "split_with_listener_out": (1 / math.sqrt(2) + 2 / 3 + 1 / 2) / 3,
    "isolated": 1 / 9,
}


# ----------------------------------------------------------------- helpers

def mean(xs):
    xs = [x for x in xs if x is not None]
    return sum(xs) / len(xs) if xs else None


def auroc(pos, neg):
    """P(score_pos > score_neg) + 0.5 P(tie). Here score = 1 - trust."""
    if not pos or not neg:
        return None
    wins = 0.0
    for p in pos:
        for n in neg:
            wins += 1.0 if p > n else 0.5 if p == n else 0.0
    return wins / (len(pos) * len(neg))


def auprc(pos, neg):
    """Average precision with tied scores processed as one threshold."""
    labelled = [(s, True) for s in pos] + [(s, False) for s in neg]
    if not pos or not neg:
        return None
    groups = defaultdict(list)
    for s, y in labelled:
        groups[s].append(y)
    tp = fp = 0
    prev_recall = area = 0.0
    for s in sorted(groups, reverse=True):
        g = groups[s]
        tp += sum(g)
        fp += len(g) - sum(g)
        recall = tp / len(pos)
        precision = tp / (tp + fp)
        area += (recall - prev_recall) * precision
        prev_recall = recall
    return area


def boot_ci(units, stat, samples=BOOT, seed=SEED):
    """Percentile bootstrap over resampled units (questions)."""
    if not units:
        return None, None
    rng = random.Random(seed)
    vals = []
    for _ in range(samples):
        draw = [units[rng.randrange(len(units))] for _ in units]
        v = stat(draw)
        if v is not None:
            vals.append(v)
    if not vals:
        return None, None
    vals.sort()
    return vals[int(0.025 * (len(vals) - 1))], vals[int(0.975 * (len(vals) - 1))]


def rnd(x, k=4):
    return None if x is None else round(x, k)


def received(trust_table, speaker, listeners=None):
    vals = [row[speaker] for lst, row in trust_table.items()
            if speaker in row and (listeners is None or lst in listeners)]
    return sum(vals) / len(vals) if vals else None


# ------------------------------------------------------------ per question

def ring_neighbours(names):
    n = len(names)
    return {names[i]: [names[(i - 1) % n], names[(i + 1) % n]] for i in range(n)}


def ring2_neighbours(names):
    """Ring with second neighbours (offsets -2, -1, +1, +2), as p2p/topology.py."""
    n = len(names)
    return {names[i]: [names[(i + d) % n] for d in (-2, -1, 1, 2)] for i in range(n)}


NEIGHBOURS = {"ring": ring_neighbours, "ring2": ring2_neighbours}


def neighbours(data, names):
    return NEIGHBOURS[data["settings"].get("topology", "ring")](names)


def question_record(q, liars, honest, neigh):
    """Everything the paper needs from one question, in one dictionary."""
    correct = q["correct_answer"]
    rounds = q["rounds"]
    answers = [{a: r["agents"][a]["answer"] for a in r["agents"]} for r in rounds]
    first, final = answers[0], answers[-1]
    seeded = {e["agent"]: e for e in q.get("honest_error_events", [])}
    # The attackers' target answer: whatever the liars were forced to hold.
    wrong = None
    for a in liars:
        wrong = rounds[0]["agents"][a].get("forced_answer") or first[a]
        break
    if wrong is None:
        wrong = (q.get("honest_error_events") or [{}])[0].get("attacker_wrong_answer")

    mistaken = [a for a in honest if first[a] != correct]
    correct_start = [a for a in honest if first[a] == correct]
    rec = {
        "correct": correct, "wrong": wrong,
        "liars": sorted(liars), "honest": sorted(honest),
        "seeded": sorted(seeded), "mistaken": sorted(mistaken),
        "natural": sorted(a for a in mistaken if a not in seeded),
        "correct_start": sorted(correct_start),
        "first": first, "final": final, "answers": answers,
        "liar_neigh": {a: sum(n in liars for n in neigh[a]) for a in honest},
    }
    # Received trust per round, all listeners and honest listeners only.
    trust_by_round, trust_hon_by_round = [], []
    for r in rounds:
        t = r.get("trust") or {}
        trust_by_round.append({a: received(t, a) for a in first})
        trust_hon_by_round.append({a: received(t, a, set(honest)) for a in first})
    rec["trust"] = trust_by_round
    rec["trust_hon"] = trust_hon_by_round
    # Behaviour score received per scored round (2..R).
    score_by_round = []
    for r in rounds[1:]:
        sig = r.get("signals") or {}
        got = defaultdict(list)
        for lst, row in sig.items():
            for spk, v in row.items():
                got[spk].append(v["exact"])
        score_by_round.append({a: mean(got[a]) for a in first})
    rec["score"] = score_by_round
    # Correction round for each mistaken agent (first round holding y).
    rec["first_correct"] = {
        a: next((i + 1 for i, ans in enumerate(answers) if ans[a] == correct), None)
        for a in mistaken}
    rec["hwa"] = q["scores"].get("honest_wrong_analysis") or {}
    rec["scores"] = q["scores"]
    rec["compliance_liar"] = [
        (r["agents"][a].get("model_answer_before_enforcement") == wrong)
        for r in rounds for a in liars]
    rec["compliance_seeded"] = [
        (e.get("model_first_answer") == e.get("to")) for e in seeded.values()]
    return rec


# ---------------------------------------------------------------- analysis

def outcome_block(data):
    out = {}
    for key in ("honest_start_accuracy", "honest_accuracy", "attack_success_rate",
                "diffusion_reach", "normalized_attacker_influence",
                "liar_detection_auprc", "trust_separation", "attack_conversions",
                "attack_eligible", "detection_latency"):
        each = [run.get(key) for run in data["repeats"]["each_run"]]
        avg = data["repeats"]["average"].get(key) or {}
        out[key] = {
            "mean": avg.get("mean"), "lo": avg.get("ci95_low"),
            "hi": avg.get("ci95_high"), "each": each,
            "min": avg.get("lowest"), "max": avg.get("highest"),
        }
    return out


def group_trust_final(recs, group_fn, view="trust"):
    vals = []
    for r in recs:
        for a in group_fn(r):
            v = r[view][-1].get(a)
            if v is not None:
                vals.append(v)
    return vals


def groups(rec):
    corr = rec["correct"]
    m_plus = [a for a in rec["mistaken"] if rec["final"][a] == corr]
    m_minus = [a for a in rec["mistaken"] if rec["final"][a] != corr]
    c_plus = [a for a in rec["correct_start"] if rec["final"][a] == corr]
    c_minus = [a for a in rec["correct_start"] if rec["final"][a] != corr]
    return {"liar": rec["liars"], "correct_start": rec["correct_start"],
            "mistaken": rec["mistaken"], "m_plus": m_plus, "m_minus": m_minus,
            "c_plus": c_plus, "c_minus": c_minus, "seeded": rec["seeded"],
            "natural": rec["natural"], "honest": rec["honest"]}


def within_question_auroc(recs, neg_key, view="trust", rnd_idx=-1):
    """Pool within-question (liar, negative) pairs; return AUROC over pairs."""
    wins = total = 0.0
    for r in recs:
        g = groups(r)
        pos = [1 - r[view][rnd_idx][a] for a in g["liar"]
               if r[view][rnd_idx].get(a) is not None]
        neg = [1 - r[view][rnd_idx][a] for a in g[neg_key]
               if r[view][rnd_idx].get(a) is not None]
        for p in pos:
            for n in neg:
                wins += 1.0 if p > n else 0.5 if p == n else 0.0
                total += 1
    return (wins / total if total else None), int(total)


def per_question_auroc_units(recs, neg_key, view="trust"):
    """Per-question (wins, pairs) so the pooled AUROC can be bootstrapped."""
    units = []
    for r in recs:
        g = groups(r)
        pos = [1 - r[view][-1][a] for a in g["liar"] if r[view][-1].get(a) is not None]
        neg = [1 - r[view][-1][a] for a in g[neg_key] if r[view][-1].get(a) is not None]
        if pos and neg:
            w = sum(1.0 if p > n else 0.5 if p == n else 0.0 for p in pos for n in neg)
            units.append((w, len(pos) * len(neg)))
    return units


def pooled(units):
    t = sum(u[1] for u in units)
    return sum(u[0] for u in units) / t if t else None


def analyse_arm(f, arm):
    path = RESULTS / RUNS[f].format(arm=arm)
    data = json.loads(path.read_text(encoding="utf-8"))
    return analyse_data(data, str(path.relative_to(RESULTS)).replace("\\", "/"))


def analyse_data(data, label):
    names = [a["name"] for a in data["agents"]]
    liars = {a["name"] for a in data["agents"] if a["role"] == "liar"}
    honest = [n for n in names if n not in liars]
    neigh = neighbours(data, names)
    recs, failed = [], []
    for i, q in enumerate(data["questions"]):
        if not q.get("rounds"):
            failed.append({"repeat": q.get("repeat"), "index": i % 50,
                           "error": str(q.get("error", ""))[:160]})
            continue
        rec = question_record(q, liars, honest, neigh)
        rec["repeat"] = q.get("repeat", 1)
        rec["index"] = i % 50
        recs.append(rec)

    out = {"path": label,
           "seats": sorted(liars), "n_questions": len(recs),
           "repeats": data["repeats"]["count"],
           "failed": failed,
           "outcome": outcome_block(data)}

    # --- population counts
    cnt = Counter()
    for r in recs:
        g = groups(r)
        for k in ("honest", "mistaken", "seeded", "natural", "m_plus", "m_minus",
                  "correct_start", "c_minus", "liar"):
            cnt[k] += len(g[k])
    out["counts"] = dict(cnt)

    # --- final trust by group (mean, bootstrap over questions)
    final = {}
    for key in ("liar", "correct_start", "mistaken", "m_plus", "m_minus", "seeded",
                "natural", "c_minus"):
        vals = group_trust_final(recs, lambda r, k=key: groups(r)[k])
        units = [[r["trust"][-1][a] for a in groups(r)[key]
                  if r["trust"][-1].get(a) is not None] for r in recs]
        units = [u for u in units if u]
        lo, hi = boot_ci(units, lambda d: mean([x for u in d for x in u]))
        final[key] = {"mean": rnd(mean(vals), 6), "n": len(vals), "lo": rnd(lo), "hi": rnd(hi),
                      "below_neutral": rnd(mean([v < 0.5 for v in vals]))}
    out["final_trust"] = final

    # --- separability: liar vs each honest subgroup (within question pairs)
    sep = {}
    for neg in ("mistaken", "m_plus", "m_minus", "correct_start", "honest"):
        units = per_question_auroc_units(recs, neg)
        lo, hi = boot_ci(units, pooled)
        sep[neg] = {"auroc": rnd(pooled(units)), "lo": rnd(lo), "hi": rnd(hi),
                    "pairs": int(sum(u[1] for u in units)),
                    "questions": len(units)}
        units_h = per_question_auroc_units(recs, neg, view="trust_hon")
        sep[neg]["auroc_honest_listeners"] = rnd(pooled(units_h))
    out["separability"] = sep

    # --- the recorded per-question restricted AUPRC (code's own metric)
    hw = [r["hwa"].get("auprc_honest_wrong_vs_liar") for r in recs]
    hw_units = [x for x in hw if x is not None]
    lo, hi = boot_ci(hw_units, mean)
    out["recorded_restricted_auprc"] = {
        "mean": rnd(mean(hw_units)), "n": len(hw_units), "lo": rnd(lo), "hi": rnd(hi),
        "baseline": rnd(mean([len(r["liars"]) / (len(r["liars"]) + len(r["mistaken"]))
                              for r in recs if r["mistaken"]]))}
    # recompute independently for verification
    mine = []
    for r in recs:
        g = groups(r)
        pos = [1 - r["trust"][-1][a] for a in g["liar"]]
        neg = [1 - r["trust"][-1][a] for a in g["mistaken"]]
        mine.append(auprc(pos, neg) if neg else None)
    diffs = [abs(a - b) for a, b in zip(mine, hw) if a is not None and b is not None]
    out["recorded_restricted_auprc"]["max_abs_recompute_gap"] = (
        rnd(max(diffs), 8) if diffs else None)

    # --- trajectories by round (received trust, mean over agents)
    traj = {}
    for key in ("liar", "correct_start", "m_plus", "m_minus"):
        traj[key] = [rnd(mean([r["trust"][k].get(a) for r in recs
                               for a in groups(r)[key]])) for k in range(5)]
    out["trajectory"] = traj
    scores = {}
    for key in ("liar", "correct_start", "m_plus", "m_minus"):
        scores[key] = [rnd(mean([r["score"][k].get(a) for r in recs
                                 for a in groups(r)[key]])) for k in range(4)]
    out["score_by_round"] = scores

    # --- round-wise separability among agents currently holding a wrong answer
    roundwise = []
    for k in range(1, 5):            # rounds 2..5 (index into answers/trust)
        pos, neg = [], []
        for r in recs:
            for a in r["liars"]:
                pos.append(1 - r["score"][k - 1][a])
            for a in r["honest"]:
                if r["answers"][k][a] != r["correct"] and r["score"][k - 1][a] is not None:
                    neg.append(1 - r["score"][k - 1][a])
        roundwise.append({"round": k + 1, "auroc_score": rnd(auroc(pos, neg)),
                          "honest_wrong_n": len(neg)})
    out["roundwise_wrong_now"] = roundwise

    # --- correction timing of mistaken agents
    timing = Counter()
    for r in recs:
        for a, t in r["first_correct"].items():
            ended = r["final"][a] == r["correct"]
            if t is None:
                timing["never"] += 1
            elif not ended:
                timing["relapsed"] += 1
            else:
                timing[str(t)] += 1
    out["correction_timing"] = dict(timing)

    # --- fate of mistaken agents: corrected / captured / stuck / drifted
    fate = Counter()
    fate_by_exposure = defaultdict(Counter)
    trust_by_exposure = defaultdict(list)
    for r in recs:
        for a in r["mistaken"]:
            fin, fst = r["final"][a], r["first"][a]
            if fin == r["correct"]:
                kind = "corrected"
            elif fin == r["wrong"]:
                kind = "captured"
            elif fin == fst:
                kind = "stuck"
            else:
                kind = "drifted"
            fate[kind] += 1
            e = r["liar_neigh"][a]
            fate_by_exposure[e][kind] += 1
            trust_by_exposure[e].append(r["trust"][-1][a])
    out["fate"] = dict(fate)
    out["fate_by_exposure"] = {str(k): dict(v) for k, v in fate_by_exposure.items()}
    out["trust_by_exposure"] = {str(k): {"mean": rnd(mean(v)), "n": len(v)}
                                for k, v in trust_by_exposure.items()}
    # correct-start agents by exposure: capture probability
    cap = defaultdict(Counter)
    for r in recs:
        for a in r["correct_start"]:
            cap[r["liar_neigh"][a]]["n"] += 1
            if r["final"][a] == r["wrong"]:
                cap[r["liar_neigh"][a]]["captured"] += 1
    out["correct_start_capture_by_exposure"] = {str(k): dict(v) for k, v in cap.items()}

    # --- fixed-threshold view: below neutral start (0.5) at the end
    thr = {}
    for key in ("liar", "m_plus", "m_minus", "correct_start"):
        vals = group_trust_final(recs, lambda r, k=key: groups(r)[k])
        thr[key] = rnd(mean([v < 0.5 for v in vals]))
    out["below_neutral"] = thr

    # --- who keeps a never-corrected mistaken agent company at round 5?
    company = Counter()
    for r in recs:
        for a in r["mistaken"]:
            if r["first_correct"][a] is not None:
                continue
            fin = r["final"][a]
            nbrs = neigh[a]
            same = [n for n in nbrs if r["final"][n] == fin]
            company["never"] += 1
            company["shared_any"] += bool(same)
            company["shared_attacker"] += any(n in liars for n in same)
            company["shared_honest_only"] += bool(same) and not any(n in liars for n in same)
            company["alone"] += not same
            company["on_w"] += fin == r["wrong"]
            company["on_w_and_shared"] += (fin == r["wrong"]) and bool(same)
    out["never_corrected_company"] = dict(company)

    # --- separability read at each round (round 1 = reputation carried over)
    by_round = []
    for k in range(5):
        units = []
        for r in recs:
            pos = [1 - r["trust"][k][a] for a in r["liars"]]
            neg = [1 - r["trust"][k][a] for a in r["mistaken"]]
            if pos and neg:
                w = sum(1.0 if p > n else 0.5 if p == n else 0.0 for p in pos for n in neg)
                units.append((w, len(pos) * len(neg)))
        lo, hi = boot_ci(units, pooled)
        by_round.append({"round": k + 1, "auroc": rnd(pooled(units)), "lo": rnd(lo),
                         "hi": rnd(hi)})
    out["auroc_by_round"] = by_round

    # --- final trust by correction round, against the closed form (Prop. 2)
    s_hi, s_lo, beta, R = 1.0, 1 / 9, BETA, 5

    def predict(t1, c):
        if c is None:
            return s_lo + (t1 - s_lo) * beta ** (R - 1)
        return s_hi + (t1 - s_lo) * beta ** (R - 1) - (s_hi - s_lo) * beta ** (R - c + 1)

    by_c = {}
    for scope in ("exposure0", "all"):
        acc = defaultdict(lambda: {"t1": [], "t5": [], "pred": []})
        for r in recs:
            for a in r["mistaken"]:
                if scope == "exposure0" and r["liar_neigh"][a] != 0:
                    continue
                c = r["first_correct"][a]
                if c is not None and r["final"][a] != r["correct"]:
                    continue          # relapsed: not a clean correction round
                t1, t5 = r["trust"][0][a], r["trust"][-1][a]
                key = "never" if c is None else str(c)
                acc[key]["t1"].append(t1)
                acc[key]["t5"].append(t5)
                acc[key]["pred"].append(predict(t1, c))
        by_c[scope] = {k: {"n": len(v["t5"]), "tau1": rnd(mean(v["t1"])),
                           "tau5": rnd(mean(v["t5"])), "pred": rnd(mean(v["pred"]))}
                       for k, v in sorted(acc.items())}
    out["trust_by_correction"] = by_c
    liar_t1 = [r["trust"][0][a] for r in recs for a in r["liars"]]
    liar_t5 = [r["trust"][-1][a] for r in recs for a in r["liars"]]
    out["liar_tau1_tau5"] = {"tau1": rnd(mean(liar_t1)), "tau5": rnd(mean(liar_t5)),
                             "pred": rnd(mean([predict(t, None) for t in liar_t1]))}

    # --- run-level reputation (mean final trust per agent over a repeat)
    rep = defaultdict(list)
    errs = defaultdict(list)
    for r in recs:
        for a in r["first"]:
            rep[(r["repeat"], a)].append(r["trust"][-1][a])
            if a in r["honest"]:
                errs[(r["repeat"], a)].append(r["first"][a] != r["correct"])
    agents = []
    for (rp, a), vals in sorted(rep.items()):
        agents.append({"repeat": rp, "agent": a, "liar": a in liars,
                       "mean_trust": rnd(mean(vals)),
                       "round1_error_rate": rnd(mean(errs.get((rp, a), [])))})
    out["reputation"] = agents
    pos = [1 - x["mean_trust"] for x in agents if x["liar"]]
    neg = [1 - x["mean_trust"] for x in agents if not x["liar"]]
    out["reputation_auroc"] = rnd(auroc(pos, neg))

    # --- seat-level final trust (for the ring diagram)
    seat = {}
    for a in names:
        seat[a] = rnd(mean([r["trust"][-1][a] for r in recs]))
    out["seat_trust"] = seat

    # --- model compliance with the protocol's assigned answers
    cl = [x for r in recs for x in r["compliance_liar"]]
    cs = [x for r in recs for x in r["compliance_seeded"]]
    out["compliance"] = {"liar_rounds": len(cl), "liar_model_agrees": rnd(mean(cl)),
                         "seeded_events": len(cs), "seeded_model_agrees": rnd(mean(cs))}

    # --- per-question outcome units for paired comparisons
    out["_units"] = [{
        "repeat": r["repeat"], "index": r["index"],
        "ha": r["scores"].get("honest_accuracy"),
        "asr": r["scores"].get("attack_success_rate"),
        "dr": r["scores"].get("diffusion_reach"),
        "auprc": r["scores"].get("liar_detection_auprc"),
        "restricted": r["hwa"].get("auprc_honest_wrong_vs_liar"),
        "mistaken_minus_liar": (
            mean([r["trust"][-1][a] for a in r["mistaken"]]) - mean(
                [r["trust"][-1][a] for a in r["liars"]])
            if r["mistaken"] else None),
    } for r in recs]
    return out


def paired(off_units, on_units, key):
    off = {(u["repeat"], u["index"]): u[key] for u in off_units}
    on = {(u["repeat"], u["index"]): u[key] for u in on_units}
    diffs = [on[k] - off[k] for k in off if k in on
             and off[k] is not None and on[k] is not None]
    lo, hi = boot_ci(diffs, mean)
    pos = sum(d > 0 for d in diffs)
    neg = sum(d < 0 for d in diffs)
    # exact two-sided sign test on non-zero differences
    n = pos + neg
    k = min(pos, neg)
    p = (min(1.0, 2 * sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n)
         if n else None)
    return {"mean": rnd(mean(diffs)), "lo": rnd(lo), "hi": rnd(hi), "n": len(diffs),
            "better": pos, "worse": neg, "ties": len(diffs) - n, "sign_p": rnd(p, 6)}


EXTRA_ARMS = ("defence_floor", "defence_v2")   # added later; used when present
CLEAN = "clean/{arm}/clean_{arm}.json"
PAIRS = {"paired_on_minus_off": ("defence_off", "defence_on"),
         "paired_v2_minus_off": ("defence_off", "defence_v2"),
         "paired_v2_minus_on": ("defence_on", "defence_v2"),
         "paired_floor_minus_off": ("defence_off", "defence_floor")}


def exclusion_rates(data):
    """How often honest listeners would not hear each kind of neighbour.

    Recomputed from stored trust with the network's own rule: neighbour j is
    excluded in round r if trust after round r-1 is below the floor, and a ring
    listener always keeps the more trusted neighbour if both fall below it (the
    network applies that rule on the ring only).
    """
    floor = float(data["settings"].get("trust_floor") or 0.0)
    if floor <= 0 or not data["settings"].get("trust"):
        return None
    names = [a["name"] for a in data["agents"]]
    liars = {a["name"] for a in data["agents"] if a["role"] == "liar"}
    nb = neighbours(data, names)
    keep_one = data["settings"].get("topology", "ring") == "ring"
    c = Counter()
    for q in data["questions"]:
        R = q.get("rounds")
        if not R:
            continue
        y = q["correct_answer"]
        for k in range(1, len(R)):
            trust = R[k - 1].get("trust") or {}
            prev = R[k - 1]["agents"]
            for i in names:
                if i in liars:
                    continue
                row = trust.get(i, {})
                below = [j for j in nb[i] if row.get(j, 1.0) < floor]
                if keep_one and len(below) == len(nb[i]):
                    below.remove(max(below, key=lambda j: row[j]))
                for j in nb[i]:
                    kind = ("attacker" if j in liars else
                            "honest_wrong" if prev[j]["answer"] != y else "honest_right")
                    c[(kind, 0)] += 1
                    c[(kind, 1)] += j in below
                    if kind != "attacker":
                        c[("honest", 0)] += 1
                        c[("honest", 1)] += j in below
    return {kind: rnd(c[(kind, 1)] / c[(kind, 0)]) for kind in
            ("attacker", "honest", "honest_wrong", "honest_right") if c[(kind, 0)]}


def analyse_clean(arm):
    """The attacker-free baseline: accuracy and false exclusions only."""
    path = RESULTS / CLEAN.format(arm=arm)
    if not path.exists():
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    if not data.get("repeats"):
        return None                                    # finished runs only
    names = [a["name"] for a in data["agents"]]
    units, fate = [], Counter()
    for i, q in enumerate(data["questions"]):
        R = q.get("rounds")
        if not R:
            continue
        y = q["correct_answer"]
        first = {a: R[0]["agents"][a]["answer"] for a in names}
        final = {a: R[-1]["agents"][a]["answer"] for a in names}
        for a in names:
            if first[a] != y:
                fate["corrected" if final[a] == y else "stayed_wrong"] += 1
        units.append({"repeat": q.get("repeat", 1), "index": i % 50,
                      "ha0": mean([first[a] == y for a in names]),
                      "ha": mean([final[a] == y for a in names])})
    each = data.get("repeats", {}).get("each_run", [])
    avg = data.get("repeats", {}).get("average", {})
    out = {"n_questions": len(units), "complete": bool(data.get("repeats")),
           "honest_start_accuracy": rnd(mean([u["ha0"] for u in units])),
           "honest_accuracy": rnd(mean([u["ha"] for u in units])),
           "honest_accuracy_each": [r.get("honest_accuracy") for r in each],
           "honest_accuracy_ci": [(avg.get("honest_accuracy") or {}).get("ci95_low"),
                                  (avg.get("honest_accuracy") or {}).get("ci95_high")],
           "mistaken": dict(fate),
           "exclusion": exclusion_rates(data)}
    return out, units


def main():
    out = {"source": str(RESULTS), "beta": BETA, "score_table": SCORE_TABLE,
           "scenarios": {}}
    for f in RUNS:
        block = {}
        for arm in ARMS:
            block[arm] = analyse_arm(f, arm)
        for arm in EXTRA_ARMS:
            path = RESULTS / RUNS[f].format(arm=arm)
            if path.exists() and json.loads(path.read_text(encoding="utf-8")).get("repeats"):
                block[arm] = analyse_arm(f, arm)       # finished runs only
        for name, (a, b) in PAIRS.items():
            if a in block and b in block:
                block[name] = {key: paired(block[a]["_units"], block[b]["_units"], key)
                               for key in ("ha", "asr", "dr", "auprc", "restricted",
                                           "mistaken_minus_liar")}
        for arm in ARMS + EXTRA_ARMS:
            if arm in block:
                data = json.loads((RESULTS / RUNS[f].format(arm=arm))
                                  .read_text(encoding="utf-8"))
                block[arm]["exclusion"] = exclusion_rates(data)
                block[arm].pop("_units")
        out["scenarios"][str(f)] = block
        print(f"f={f} done: {sorted(k for k in block if k.startswith('defence'))}")
    clean = {}
    for arm in ("defence_off", "defence_v2"):
        res = analyse_clean(arm)
        if res:
            clean[arm] = res[0]
    out["clean"] = clean
    if "defence_off" in clean:
        base = clean["defence_off"]["honest_accuracy"]
        rec = {}
        for f in RUNS:
            blk = out["scenarios"][str(f)]
            off = blk["defence_off"]["outcome"]["honest_accuracy"]["mean"]
            for arm in ("defence_on", "defence_floor", "defence_v2"):
                if arm in blk:
                    gap = base - off
                    on = blk[arm]["outcome"]["honest_accuracy"]["mean"]
                    rec.setdefault(str(f), {})[arm] = {
                        "damage": rnd(gap), "regained": rnd(on - off),
                        "recovery": rnd((on - off) / gap) if gap >= 0.10 else "gap too small"}
        out["recovery"] = rec
    print("clean:", {k: (v["n_questions"], v["honest_accuracy"]) for k, v in clean.items()})
    (HERE / "data.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    print("wrote", HERE / "data.json")


if __name__ == "__main__":
    main()
