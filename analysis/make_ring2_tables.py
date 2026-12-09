"""Write the one data table of the paper from data_ring2.json.

    python make_ring2_tables.py

tab_compare  honest accuracy, attack success and diffusion reach of no defence,
             majority vote, W-MSR and the trust defence, one to four attackers.


The other tables of the earlier version (scenarios, verification, seat-by-seat
majority check) were removed: the placements are drawn in Fig. 3, the
verification counts are in Section V-F, and the seat-by-seat rates are quoted
in Section IX-D.
"""

from __future__ import annotations

import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "tables"
D2 = json.loads((HERE / "data_ring2.json").read_text(encoding="utf-8"))
S2 = D2["scenarios"]
REP = D2["repeats"]


def n3(x):
    return "--" if x is None else f"{x:.3f}"


def write(name, body):
    (OUT / f"{name}.tex").write_text(body, encoding="utf-8")
    print("wrote", name)


METHODS = [("defence_off", "No defence"), ("majority_vote", "Majority vote"),
           ("wmsr", "W-MSR"), ("defence_v2", "Proposed LDT framework")]


def tab_compare():
    blocks = [("attack_success_rate", False), ("diffusion_reach", False)]
    keys = [("honest_accuracy", True), ("attack_success_rate", False),
            ("diffusion_reach", False)]
    val = {(a, f, k): S2[str(f)][a]["outcome"][k]["mean"]
           for a, _ in METHODS for f in range(1, 5) for k, _ in keys}
    rows = []
    for a, name in METHODS:
        cells = []
        for k, high in keys:
            for f in range(1, 5):
                v = val[(a, f, k)]
                col = [round(val[(b, f, k)], 3) for b, _ in METHODS]
                best = max(col) if high else min(col)
                t = n3(v)
                cells.append(r"\textbf{%s}" % t if round(v, 3) == best else t)
        rows.append(" & ".join([name] + cells) + r" \\")
    body = r"""\begin{table*}[!t]
\caption{\textbf{The proposed LDT framework against the benchmark schemes.}\\ Final honest
accuracy (HA, higher is better), attack success (ASR) and diffusion reach (DR)
(both lower is better) for $f=1,\dots,4$ attackers; means of %d repeats of fifty
questions; bold marks the best scheme in a column. Majority vote and W-MSR are
replayed from the round-1 answers of the defence-off runs; W-MSR trims
$F=1,2,2,3$ neighbours, the largest number of attackers one honest agent hears.
At $f=4$ the attackers outnumber the honest agents.}
\label{tab:compare}
\centering
\footnotesize
\setlength{\tabcolsep}{5pt}
\begin{tabular}{@{}l *{12}{c}@{}}
\toprule
 & \multicolumn{4}{c}{HA} & \multicolumn{4}{c}{ASR} & \multicolumn{4}{c}{DR} \\
\cmidrule(lr){2-5}\cmidrule(lr){6-9}\cmidrule(lr){10-13}
$f$ & 1 & 2 & 3 & 4 & 1 & 2 & 3 & 4 & 1 & 2 & 3 & 4 \\
\midrule
%s
\bottomrule
\end{tabular}
\end{table*}
""" % (REP, "\n".join(rows))
    write("tab_compare", body)


if __name__ == "__main__":
    tab_compare()
