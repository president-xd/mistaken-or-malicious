"""The ring2 topology: each peer hears the two peers on each side."""

import unittest

from p2p.topology import available, build


class TestRing2(unittest.TestCase):

    def setUp(self):
        self.names = [f"Agent_{c}" for c in "ABCDEFG"]
        self.adj = build("ring2", self.names)

    def test_registered(self):
        self.assertIn("ring2", available())

    def test_four_neighbours_each(self):
        for node, peers in self.adj.items():
            self.assertEqual(len(peers), 4, node)
            self.assertNotIn(node, peers)

    def test_offsets_one_and_two(self):
        self.assertEqual(set(self.adj["Agent_A"]),
                         {"Agent_F", "Agent_G", "Agent_B", "Agent_C"})

    def test_symmetric(self):
        for node, peers in self.adj.items():
            for p in peers:
                self.assertIn(node, self.adj[p])

    def test_spread_attackers_leave_every_honest_agent_two_honest_peers(self):
        attackers = {"Agent_A", "Agent_C", "Agent_E"}       # seats 0, 2, 4
        for node, peers in self.adj.items():
            if node in attackers:
                continue
            self.assertEqual(sum(p in attackers for p in peers), 2, node)


if __name__ == "__main__":
    unittest.main()
