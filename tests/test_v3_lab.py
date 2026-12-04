import unittest
from cyclistics.v3_lab import Job, State, advance, choose_job, compare, run, lookahead

class V3Tests(unittest.TestCase):
    def test_paired_reproducible(self):
        a = compare(horizon=90)
        self.assertEqual(a, compare(horizon=90))
        self.assertEqual(len({p["metrics"]["arrived"] for p in a["policies"]}), 1)
        for p in a["policies"]:
            for f in p["frames"]:
                self.assertEqual(f["arrived"], f["departed"] + f["pending"] + len(f["riders"]))
                self.assertEqual(len(f["riders"]), len(set(map(tuple, f["riders"]))))

    def test_crew_nonpreemptive(self):
        s = State()
        jobs = [Job("a", 5, 0, 3), Job("b", 11, 1, 2)]
        for _ in range(5):
            advance(s, jobs, False, "detour_priority", record=True)
        self.assertEqual([e["job"] for e in s.events if e["event"] == "clearance_complete"], ["a", "b"])
        self.assertFalse(s.blocked)

    def test_priority_uses_queue(self):
        s = State(tick=20, riders={1:(9,0),2:(10,0)},
                  blocked={"a":Job("a",5,0,5),"b":Job("b",11,1,5)})
        self.assertEqual(choose_job(s, False).id, "a")
        self.assertEqual(choose_job(s, True).id, "b")

    def test_observation_update(self):
        p = run("adaptive", [False]*60, [], 600, 1,
                [{"tick":30,"count":10,"interval_s":30,"source":"synthetic"}], .5)
        self.assertEqual(p["updates"][0]["after"], 900)
        self.assertEqual(p["frames"][28]["estimate"], 600)

    def test_no_mutation_in_lookahead(self):
        s = State()
        self.assertEqual(lookahead(s, 900, 754), lookahead(s, 900, 754))
        self.assertEqual(s, State())

    def test_detour(self):
        jobs = [Job("a",5,0,50)]
        wait = run("wait_fifo", [True]+[False]*39, jobs, 0, 1)
        detour = run("detour_fifo", [True]+[False]*39, jobs, 0, 1)
        self.assertEqual(wait["metrics"]["departed"], 0)
        self.assertEqual(detour["metrics"]["departed"], 1)

    def test_bad_job(self):
        with self.assertRaises(ValueError):
            compare(horizon=60, jobs=[Job("bad",3,0,5)])

if __name__ == "__main__":
    unittest.main()
