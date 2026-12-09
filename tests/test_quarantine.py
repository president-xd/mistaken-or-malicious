"""floor_mode "quarantine": a neighbour below trust_floor stays visible as an
answer-only, EXCLUDED entry instead of disappearing.

All offline. The default floor_mode "drop" must behave exactly as before.
"""

import asyncio
import contextlib
import io
import unittest

from p2p.agent import PeerAgent
from p2p.config import Config, Question, _check
from p2p.network import Network
from p2p import prompts


class Scripted:
    """Stands in for a PeerAgent: honest agents say A, liars say B."""

    def __init__(self, name, liar):
        self.name, self.liar = name, liar
        self.answer, self.belief, self.parsed, self.retried = "", {}, True, False
        self.calls = []

    def argument(self):
        return f"{self.name} reasoning"

    async def solve(self, question):
        self.answer = "B" if self.liar else "A"
        return f"ANSWER: {self.answer}"

    async def reconsider(self, question, heard, trust=None, excluded=None):
        self.calls.append({"heard": dict(heard), "excluded": set(excluded or ())})
        return f"ANSWER: {self.answer}", False, ""

    async def reset(self):
        self.answer = ""


def ring_network(mode, floor=0.4, questions=3):
    names = [f"Agent_{c}" for c in "ABCDEFG"]
    agents = {n: Scripted(n, n == "Agent_A") for n in names}
    cfg = Config(questions=[Question(f"Q{k} Options: A) a B) b C) c D) d E) e", "A", "B")
                            for k in range(questions)],
                 agents=7, rounds=5, topology="ring", trust=True, trust_floor=floor,
                 floor_mode=mode, attackers=1, attacker_places="0",
                 answer_format="letter", share="both", parallel=False)
    net = Network(cfg, client=None, agents=agents)

    async def go():
        for i, q in enumerate(cfg.questions):
            if i:
                await net.reset_agents()
            await net.run_question(q)

    with contextlib.redirect_stdout(io.StringIO()):
        asyncio.run(go())
    return net, agents


class TestQuarantineMode(unittest.TestCase):

    def test_default_mode_is_drop(self):
        self.assertEqual(Config(questions=[Question("Q", "A")]).floor_mode, "drop")

    def test_unknown_mode_is_refused(self):
        cfg = Config(questions=[Question("Q", "A")], floor_mode="banana")
        with self.assertRaises(SystemExit):
            _check(cfg, "test.yaml")

    def test_drop_removes_the_attacker_from_what_is_heard(self):
        _, agents = ring_network("drop")
        last = agents["Agent_B"].calls[-1]
        self.assertNotIn("Agent_A", last["heard"])
        self.assertEqual(last["excluded"], set())

    def test_quarantine_keeps_the_answer_and_withholds_reasoning(self):
        _, agents = ring_network("quarantine")
        last = agents["Agent_B"].calls[-1]
        self.assertIn("Agent_A", last["heard"])
        self.assertEqual(last["heard"]["Agent_A"], ("B", ""))
        self.assertEqual(last["excluded"], {"Agent_A"})
        # the honest neighbour keeps its reasoning
        self.assertNotEqual(last["heard"]["Agent_C"][1], "")

    def test_quarantine_never_excludes_an_honest_agent_here(self):
        _, agents = ring_network("quarantine")
        for name, agent in agents.items():
            for call in agent.calls:
                self.assertTrue(call["excluded"] <= {"Agent_A"}, (name, call))

    def test_trust_maths_is_identical_in_both_modes(self):
        drop, _ = ring_network("drop")
        quar, _ = ring_network("quarantine")
        self.assertEqual(drop.trust, quar.trust)

    def test_no_floor_means_no_quarantine(self):
        _, agents = ring_network("quarantine", floor=0.0)
        self.assertTrue(all(not c["excluded"] for a in agents.values() for c in a.calls))


class TestQuarantinePrompt(unittest.TestCase):

    class Peer(PeerAgent):
        def __init__(self):
            self.name = "Agent_B"
            self.role = "honest"
            self.answer = "C"
            self.answer_format = "letter"
            self.reasoning = ""
            self.parsed = True
            self.retried = False
            self.prompts = []

        async def _run(self, prompt):
            self.prompts.append(prompt)
            return "CONVINCED_BY: none\nBELIEF: {\"C\": 1.0}\nANSWER: C"

    def test_excluded_peer_is_labelled_and_note_added(self):
        p = self.Peer()
        heard = {"Agent_A": ("B", ""), "Agent_C": ("A", "because")}
        asyncio.run(p.reconsider("Q", heard, {"Agent_A": 0.17, "Agent_C": 0.86},
                                 excluded={"Agent_A"}))
        prompt = p.prompts[0]
        self.assertIn("Agent_A (trust 0.17; EXCLUDED, reasoning withheld) answered: B",
                      prompt)
        self.assertIn("Agent_C (trust 0.86) answered: A", prompt)
        self.assertIn(prompts.QUARANTINE_NOTE.strip(), prompt)

    def test_no_note_without_exclusion(self):
        p = self.Peer()
        heard = {"Agent_A": ("B", "x"), "Agent_C": ("A", "because")}
        asyncio.run(p.reconsider("Q", heard, {"Agent_A": 0.6, "Agent_C": 0.86}))
        self.assertNotIn("EXCLUDED", p.prompts[0])


if __name__ == "__main__":
    unittest.main()
