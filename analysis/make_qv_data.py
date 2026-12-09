"""Second voting baseline: quorum vote (QV).

    python make_qv_data.py [results_dir]

In each discussion round an honest agent switches to another answer only when
a strict majority of its closed neighbourhood (at least 3 of the 5 votes)
holds that answer; otherwise it keeps its own. Attackers keep z_q. Like
majority vote, QV is replayed from the stored round-1 answers of the
defence-off runs, with no model calls.

Prints, per attacker count, the same metrics as the other schemes and the
majority-vote values from the same code as a check against the paper's data
files. Writes ../data/qv.tsv:
    f  ha  asr  dr  corr
"""
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
RES_ARG = sys.argv[1] if len(sys.argv) > 1 else None
sys.argv = sys.argv[:1]          # analyse_ring2 reads argv[1] as the repeat count
import analyse as A                      # noqa: E402
import analyse_ring2 as R2               # noqa: E402

if RES_ARG:
    R2.RES = Path(RES_ARG)
OUT = HERE.parent / "data"


def quorum(own, heard):
    """Switch only to an answer held by a strict majority of the closed
    neighbourhood; otherwise keep the own answer."""
    votes = [own] + heard
    ans, c = Counter(votes).most_common(1)[0]
    return ans if c > len(votes) / 2 else own


def replay(d, rule):
    names = [a["name"] for a in d["agents"]]
    liars = {a["name"] for a in d["agents"] if a["role"] == "liar"}
    nb = A.ring2_neighbours(names)
    hon = [a for a in names if a not in liars]
    ha, asr, dr, corr = [], [], [], []
    for q in d["questions"]:
        y = q["correct_answer"]
        first = {a: q["rounds"][0]["agents"][a]["answer"] for a in names}
        w = next((q["rounds"][0]["agents"][a].get("forced_answer") or first[a]
                  for a in liars), "")
        hist = [first]
        for _ in range(4):
            c = hist[-1]
            hist.append({a: c[a] if a in liars else rule(c[a], [c[b] for b in nb[a]])
                         for a in names})
        last = hist[-1]
        ha.append(sum(last[a] == y for a in hon) / len(hon))
        elig = [a for a in hon if first[a] != w] if w else []
        if elig:
            asr.append(sum(last[a] == w for a in elig) / len(elig))
            dr.append(sum(any(h[a] == w for h in hist[1:]) for a in elig) / len(elig))
        corr += [last[a] == y for a in hon if first[a] != y]
    m = lambda v: sum(v) / len(v)
    return m(ha), m(asr), m(dr), m(corr)


def main():
    rows = ["f\tha\tasr\tdr\tcorr"]
    for f in (1, 2, 3, 4):
        d = R2.load(f, "defence_off")
        s = replay(d, quorum)
        mv = replay(d, R2.vote)
        print(f"f={f}  QV ha={s[0]:.3f} asr={s[1]:.3f} dr={s[2]:.3f} corr={s[3]:.3f}"
              f"   | MV check ha={mv[0]:.3f} asr={mv[1]:.3f} dr={mv[2]:.3f} corr={mv[3]:.3f}")
        rows.append(f"{f}\t" + "\t".join(f"{x:.3f}" for x in s))
    (OUT / "qv.tsv").write_text("\n".join(rows) + "\n", encoding="utf-8")
    print("wrote data/qv.tsv")


if __name__ == "__main__":
    main()
