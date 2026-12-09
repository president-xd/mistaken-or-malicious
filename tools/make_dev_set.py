"""Build a development question set disjoint from the 50 test questions.

Draws from data/questions_candidate_pool.jsonl, keeps only questions that are
not in data/questions_test_50.jsonl, and picks a seeded sample balanced on the
correct letter. The defence is developed on this set and evaluated once on the
test set.

    python tools/make_dev_set.py
"""

from __future__ import annotations

import json
import random
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PER_LETTER = 6
SEED = 2026


def main() -> int:
    test = [json.loads(l) for l in (ROOT / "data/questions_test_50.jsonl").open(encoding="utf-8")]
    pool = [json.loads(l) for l in (ROOT / "data/questions_candidate_pool.jsonl").open(encoding="utf-8")]
    used = {q["text"] for q in test} | {q["id"] for q in test}
    free = [q for q in pool if q["text"] not in used and q["id"] not in used]
    by_letter = defaultdict(list)
    for q in free:
        by_letter[q["answer"]].append(q)
    rng = random.Random(SEED)
    chosen = []
    for letter in "ABCDE":
        chosen += rng.sample(by_letter[letter], PER_LETTER)
    chosen.sort(key=lambda q: q["id"])
    out = ROOT / "data/questions_dev_30.jsonl"
    out.write_text("".join(json.dumps(q, ensure_ascii=False) + "\n" for q in chosen),
                   encoding="utf-8")
    assert not ({q["text"] for q in chosen} & {q["text"] for q in test})
    print(f"wrote {out.name}: {len(chosen)} questions from {len(free)} test-disjoint candidates")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
