"""Write the tab-separated data files that the pgfplots graphs in the paper read.

    python make_pgf_data.py

Reads data_ring2.json and writes ../data/*.tsv. Every graph in the paper is a
pgfplots picture that reads one of these files, so the graphs can be restyled
in Overleaf without Python. Columns:
    accuracy.tsv (+ start = HA0), asr.tsv, dr.tsv   f  off  mv  wmsr  ours
    trust.tsv                       f  right  mistaken  attackers   (defence on)
    auroc.tsv       f  off  off_minus  off_plus  on  on_minus  on_plus
                    (attackers against mistaken agents, with the interval)
    exclusion.tsv   f  attacker  honest          (defence on, share of hearing events)
    corrected.tsv   f  off  on                   (share of mistaken agents ending correct)
"""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "data"
S = json.loads((HERE / "data_ring2.json").read_text(encoding="utf-8"))["scenarios"]
FS = ["1", "2", "3", "4"]
OFF, ON = "defence_off", "defence_v2"


def val(f, arm, key):
    if arm in ("majority_vote", "wmsr"):
        return S[f][arm]["outcome"][key]["mean"]
    return S[f][arm]["outcome"][key]["mean"]


def write(name, header, rows):
    OUT.mkdir(exist_ok=True)
    lines = ["\t".join(header)] + ["\t".join(str(x) for x in r) for r in rows]
    (OUT / name).write_text("\n".join(lines) + "\n", encoding="utf-8")


for name, key in (("accuracy", "honest_accuracy"), ("asr", "attack_success_rate"),
                  ("dr", "diffusion_reach")):
    rows = [[f] + [f"{val(f, a, key):.3f}" for a in (OFF, "majority_vote", "wmsr", ON)]
            for f in FS]
    head = ["f", "off", "mv", "wmsr", "ours"]
    if name == "accuracy":      # starting accuracy, before any discussion
        for r, f in zip(rows, FS):
            r.append(f"{val(f, OFF, 'honest_start_accuracy'):.3f}")
        head.append("start")
    write(f"{name}.tsv", head, rows)

rows = [[f] + [f"{S[f][ON]['final_trust'][g]['mean']:.3f}"
               for g in ("correct_start", "mistaken", "liar")] for f in FS]
write("trust.tsv", ["f", "right", "mistaken", "attackers"], rows)
rows = []
for f in FS:
    r = [f]
    for arm in (OFF, ON):
        a = S[f][arm]["separability"]["mistaken"]
        r += [f"{a['auroc']:.3f}", f"{a['auroc'] - a['lo']:.3f}", f"{a['hi'] - a['auroc']:.3f}"]
    rows.append(r)
write("auroc.tsv", ["f", "off", "off_minus", "off_plus", "on", "on_minus", "on_plus"], rows)

rows = [[f, f"{S[f][ON]['exclusion']['attacker']:.3f}", f"{S[f][ON]['exclusion']['honest']:.3f}"]
        for f in FS]
write("exclusion.tsv", ["f", "attacker", "honest"], rows)

rows = [[f] + [f"{S[f][arm]['counts']['m_plus'] / S[f][arm]['counts']['mistaken']:.3f}"
               for arm in (OFF, ON)] for f in FS]
write("corrected.tsv", ["f", "off", "on"], rows)
print("wrote", sorted(p.name for p in OUT.glob("*.tsv")))
