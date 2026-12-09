"""Write ../data/mistaken.tsv: the fate of mistaken honest agents under all four
schemes (no defence, majority vote, W-MSR, proposed LDT).

    python make_mistaken_data.py

Columns, for f = 1..4 attackers:
    corr_*  share of mistaken honest agents that end the question on y_q
    dr_*    diffusion reach among mistaken agents: share that held z_q in any
            discussion round (Eq. (dr) with X = H^-)
    n       number of mistaken agent-questions (defence-off arm)

No defence and LDT are read from the stored runs; majority vote and W-MSR are
replayed from the round-1 answers of the defence-off runs with the same rules
as analyse_ring2.py (W-MSR with F = most attackers any honest agent hears).
"""
from pathlib import Path

import analyse as A
import analyse_ring2 as R2

OUT = Path(__file__).resolve().parent.parent / "data"


def fate(d, rule, F=1):
    names = [a["name"] for a in d["agents"]]
    liars = {a["name"] for a in d["agents"] if a["role"] == "liar"}
    nb = A.ring2_neighbours(names)
    hon = [a for a in names if a not in liars]
    out, dr_q = [], []
    for q in d["questions"]:
        y = q["correct_answer"]
        first = {a: q["rounds"][0]["agents"][a]["answer"] for a in names}
        w = next((q["rounds"][0]["agents"][a].get("forced_answer") or first[a]
                  for a in liars), "")
        if rule == "stored":
            hist = [{a: r["agents"][a]["answer"] for a in names} for r in q["rounds"]]
        elif rule == "mv":
            hist = [first]
            for _ in range(4):
                c = hist[-1]
                hist.append({a: c[a] if a in liars else R2.vote(c[a], [c[b] for b in nb[a]])
                             for a in names})
        else:
            opts = sorted((set(first.values()) | {y, w}) - {""})
            x = {a: {o: 1.0 if first[a] == o else 0.0 for o in opts} for a in names}
            hist = [first]
            for _ in range(4):
                x = R2.wmsr_step(x, names, liars, nb, F)
                c = hist[-1]
                hist.append({a: c[a] if a in liars else R2.wmsr_readout(x[a], c[a])
                             for a in names})
        for a in hon:
            if first[a] != y:
                out.append((hist[-1][a] == y, any(h[a] == w for h in hist[1:])))
        # diffusion reach over every honest agent that did not open on z_q,
        # the population of the attack success rate; averaged per question
        elig = [a for a in hon if first[a] != w]
        if elig and w:
            dr_q.append(sum(any(h[a] == w for h in hist[1:]) for a in elig) / len(elig))
    n = len(out)
    fate.dr_all = sum(dr_q) / len(dr_q)
    return n, sum(o[0] for o in out) / n, sum(o[1] for o in out) / n


def main():
    rows = ["f\tn\tcorr_off\tcorr_mv\tcorr_wmsr\tcorr_ours\tdr_off\tdr_mv\tdr_wmsr\tdr_ours"]
    rows_all = ["f\toff\tmv\twmsr\tours"]
    for f in (1, 2, 3, 4):
        off, on = R2.load(f, "defence_off"), R2.load(f, "defence_v2")
        names = [a["name"] for a in off["agents"]]
        ls = {a["name"] for a in off["agents"] if a["role"] == "liar"}
        nb = A.ring2_neighbours(names)
        F = max(sum(j in ls for j in nb[i]) for i in names if i not in ls)
        k = ("off", "mv", "wmsr", "ours")
        args = {"off": (off, "stored"), "mv": (off, "mv"), "wmsr": (off, "wmsr", F),
                "ours": (on, "stored")}
        r, dra = {}, {}
        for s in k:
            r[s] = fate(*args[s])
            dra[s] = fate.dr_all
        rows.append("\t".join([str(f), str(r["off"][0])]
                              + [f"{r[s][1]:.3f}" for s in k] + [f"{r[s][2]:.3f}" for s in k]))
        rows_all.append("\t".join([str(f)] + [f"{dra[s]:.3f}" for s in k]))
    OUT.mkdir(exist_ok=True)
    (OUT / "mistaken.tsv").write_text("\n".join(rows) + "\n", encoding="utf-8")
    (OUT / "dr_all.tsv").write_text("\n".join(rows_all) + "\n", encoding="utf-8")
    print("\n".join(rows)); print("\n".join(rows_all))


if __name__ == "__main__":
    main()
