"""Runs the page's own imposter picking (pickImposters/nextStreak in index.html) under Node."""

import json
import re
import shutil
import subprocess
import unittest
from pathlib import Path

PAGE = (Path(__file__).resolve().parent.parent / "index.html").read_text(encoding="utf-8")


def picking_source():
    return PAGE[PAGE.index("const rand="):PAGE.index("function newGame")]


def simulate(players, rounds, count_of_round):
    """Play `rounds` rounds with the page's picker. Returns per-player imposter counts and the
    longest run of consecutive imposter rounds any player had."""
    node = shutil.which("node")
    if not node:
        raise RuntimeError("Node.js is needed to run the picking tests")
    script = picking_source() + """
const players=%s, rounds=%d, countOf=%s;
let streak={}, longest=0; const times=Object.fromEntries(players.map(p=>[p,0]));
for(let r=0;r<rounds;r++){
  const imps=pickImposters(players,countOf(r),streak);
  imps.forEach(i=>times[players[i]]++);
  streak=nextStreak(players,imps,streak);
  longest=Math.max(longest,...Object.values(streak));
}
console.log(JSON.stringify({times,longest}));""" % (json.dumps(players), rounds, count_of_round)
    out = subprocess.run([node, "-e", script], capture_output=True, text=True, check=True)
    return json.loads(out.stdout)


class ImposterStreak(unittest.TestCase):
    def test_nobody_is_imposter_three_rounds_in_a_row(self):
        for players, count in [(["A", "B", "C"], "r=>1"), (["A", "B", "C", "D", "E"], "r=>1"),
                               (["A", "B", "C", "D", "E", "F", "G"], "r=>2"),
                               (list("ABCDEFGHI"), "r=>1+Math.floor(Math.random()*4)")]:
            with self.subTest(players=len(players), count=count):
                result = simulate(players, 20000, count)
                self.assertLessEqual(result["longest"], 2)

    def test_twice_in_a_row_still_happens(self):
        # The limit is two in a row, so a repeat imposter must still be possible.
        self.assertEqual(simulate(["A", "B", "C", "D", "E"], 5000, "r=>1")["longest"], 2)

    def test_picks_stay_even_across_players(self):
        times = simulate(["A", "B", "C", "D", "E"], 20000, "r=>1")["times"]
        for name, n in times.items():
            self.assertAlmostEqual(n / 20000, 0.2, delta=0.02, msg=name)

    def test_new_game_uses_the_limit_and_saves_the_streak(self):
        game = PAGE[PAGE.index("function newGame"):PAGE.index("function dealCard")]
        self.assertIn("pickImposters(S.players,count,S.streak)", game)
        self.assertIn("S.streak=nextStreak(", game)
        self.assertIn('"streak"])store.set', PAGE)


if __name__ == "__main__":
    unittest.main()
