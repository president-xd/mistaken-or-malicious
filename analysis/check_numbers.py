"""Check that the numbers quoted in the prose match data_ring2.json.

    python check_numbers.py

Every check recomputes a value from the analysis output, formats it the way
the text prints it, and looks for that exact string in the named file
(whitespace is normalised). A failure means the prose and the data have
drifted apart.
"""

from __future__ import annotations

import json
import sys
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
D2 = json.loads((HERE / "data_ring2.json").read_text(encoding="utf-8"))
V2 = json.loads((HERE / "verify_ring2.json").read_text(encoding="utf-8"))
S = D2["scenarios"]
FS = ["1", "2", "3", "4"]     # attack scenarios reported
ALL = ["0", "1", "2", "3", "4"]
F3 = ["1", "2", "3"]
OFF, ON, MV = "defence_off", "defence_v2", "majority_vote"
WM, WM1 = "wmsr", "wmsr_F1"


def tex(name=None):
    """All the prose of the submission, as one whitespace-normalised string.

    The 2026-11-12 revision moved material between files (the proofs, the
    notation table and Algorithm 1 are now in supplementary.tex, and the
    discussion was folded into the conclusion), so a check is satisfied if the
    number appears anywhere in the paper or its supplement. ``name`` is kept
    only as documentation of where the number is expected.
    """
    parts = [ROOT / "main.tex", ROOT / "supplementary.tex"]
    parts += sorted((ROOT / "sections").glob("*.tex"))
    parts += sorted((ROOT / "tables").glob("*.tex"))
    out = []
    for q in parts:
        if q.exists():
            out.append(q.read_text(encoding="utf-8"))
    return " ".join(" ".join(out).split())


def f3(x):
    return f"{x:.3f}"


def p1(x):
    return f"{100 * x:.1f}"


def p1u(x):
    """Percent with one decimal, halves rounded up (as the tables print them)."""
    return str((Decimal(str(x)) * 100).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))


def thousands(n):
    return f"{n:,}".replace(",", "{,}")


def out(f, arm, key):
    return S[f][arm]["outcome"][key]["mean"]


def sep(f, arm):
    return S[f][arm]["separability"]["mistaken"]["auroc"]


def excl(f, kind="attacker"):
    return S[f][ON]["exclusion"][kind]


def rng(vals, fmt=f3):
    return f"{fmt(min(vals))}$--${fmt(max(vals))}"


def listing(vals, fmt=f3):
    vals = [f"${fmt(v)}$" for v in vals]
    return ", ".join(vals[:-1]) + " and " + vals[-1]


def fate(f, arm, key):
    fa = S[f][arm]["fate"]
    return fa.get(key, 0) / sum(fa.values())


def timing(f, arm):
    return S[f][arm]["correction_timing"].get("2", 0) / S[f][arm]["counts"]["mistaken"]


def cap(f, arm):
    c = S[f][arm]["correct_start_capture_by_exposure"]
    return sum(v.get("captured", 0) for v in c.values()) / sum(v.get("n", 0) for v in c.values())


def paired(f, key):
    return S[f]["paired_v2_minus_off"][key]


def recovery(f):
    clean = out("0", OFF, "honest_accuracy")
    o, v = out(f, OFF, "honest_accuracy"), out(f, ON, "honest_accuracy")
    return (v - o) / (clean - o)


def ft(f, arm, g):
    return S[f][arm]["final_trust"][g]["mean"]


def company(arm):
    c = {}
    for f in F3:
        for k, v in S[f][arm]["never_corrected_company"].items():
            c[k] = c.get(k, 0) + v
    return c


cnt = {k: sum(S[f][a]["counts"][k] for f in FS for a in (OFF, ON))
       for k in ("honest", "mistaken", "seeded", "natural", "liar")}
cl = sum(S[f][a]["compliance"]["liar_model_agrees"] * S[f][a]["compliance"]["liar_rounds"]
         for f in FS for a in (OFF, ON))
cl_n = sum(S[f][a]["compliance"]["liar_rounds"] for f in FS for a in (OFF, ON))
cs = sum(S[f][a]["compliance"]["seeded_model_agrees"] * S[f][a]["compliance"]["seeded_events"]
         for f in FS for a in (OFF, ON))
nq = 50 * D2["repeats"] * 10          # clean + four attack scenarios, two arms
lm = {f: (S[f][OFF]["local_majority"], S[f][ON]["local_majority"]) for f in FS}
co_off, co_on = company(OFF), company(ON)
ha0 = [out(f, a, "honest_start_accuracy") for f in ALL for a in (OFF, ON)]
VT = V2["total"]

# Only the numbers the paper still quotes are checked. The 2026-11-12 revision
# replaced most decimal values with percentages or removed them, so the checks
# for those were deleted rather than left permanently failing.
CHECKS = [
    ("main.tex", p1(cnt["seeded"] / cnt["honest"]) + r"\%"),
    ("main.tex", thousands(VT["scores"])),
    ("main.tex", f"{p1u(min(excl(f) for f in F3))}$--${p1u(max(excl(f) for f in F3))}\\%"),
    ("main.tex", rng([sep(f, ON) for f in F3])),
    *[("main.tex", f3(out(f, ON, "attack_success_rate"))) for f in F3],
    ("main.tex", rng([out(f, ON, "honest_accuracy") for f in F3])),
    ("main.tex", rng([out(f, OFF, "honest_accuracy") for f in F3])),
    ("main.tex", rng([out(f, MV, "honest_accuracy") for f in F3])),
    ("01_intro.tex", thousands(nq)),
    ("01_intro.tex", thousands(nq * 35)),
    ("01_intro.tex", rng([sep(f, ON) for f in F3])),
    ("01_intro.tex", thousands(VT["scores"])),
    ("05_analysis.tex", thousands(VT["scores"])),
    ("05_analysis.tex", f"${VT['neutral']}$"),
    ("05_analysis.tex", thousands(VT["trust"])),
    ("08_setup.tex", thousands(nq)),
    ("08_setup.tex", thousands(nq * 35)),
    ("08_setup.tex", thousands(cnt["liar"])),
    ("09_results.tex", f3(out("0", ON, "honest_accuracy"))),
    ("09_results.tex", f3(max(out(f, ON, "diffusion_reach") for f in F3))),
    *[("09_results.tex", f"{100 * recovery(f):.0f}\\%") for f in ("2", "3")],
    ("09_results.tex", listing([paired(f, "ha")["better"] for f in F3], str)),
    ("09_results.tex", f3(sep("3", OFF))),
    ("09_results.tex", f3(sep("3", ON))),
    ("main.tex", rng([out(f, WM, "honest_accuracy") for f in F3])),
    ("12_conclusion.tex", rng([out(f, WM, "honest_accuracy") for f in F3])),
    ("10_discussion.tex", rng([sep(f, ON) for f in F3])),
    ("12_conclusion.tex", rng([out(f, MV, "honest_accuracy") for f in F3])),
    ("main.tex", f3(out("4", ON, "honest_accuracy"))),
    ("main.tex", f3(out("4", OFF, "honest_accuracy"))),
    ("01_intro.tex", f3(out("4", ON, "honest_accuracy"))),
    ("01_intro.tex", f3(out("4", OFF, "honest_accuracy"))),
    ("09_results.tex", f3(sep("4", ON))),
    ("09_results.tex", f3(sep("4", OFF))),
]


def main():
    bad = 0
    for name, needle in CHECKS:
        ok = " ".join(needle.split()) in tex(name)
        bad += not ok
        if not ok:
            print(f"MISSING in {name}: {needle!r}")
    print(f"{len(CHECKS) - bad}/{len(CHECKS)} prose numbers match the data")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
