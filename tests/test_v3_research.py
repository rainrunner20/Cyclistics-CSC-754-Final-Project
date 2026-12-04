import unittest
from cyclistics.v3_research import scenario, counts, execute, design, summarize
from cyclistics.v3_lab import Job, run

class ResearchTests(unittest.TestCase):
    def test_design(self):
        cases=list(design(3))
        self.assertEqual(len(cases),len(set(cases)))
        self.assertEqual(sum(c[0]=="sensitivity" for c in cases),144)
    def test_observation_no_future(self):
        arr=[True]*60+[False]*300
        self.assertEqual(counts(arr)[0]["count"],60)
        self.assertEqual(counts(arr,"delay30")[0]["tick"],90)
        self.assertEqual(counts(arr,"under20")[0]["count"],48)
        self.assertEqual(counts(arr,"none"),[])
    def test_ablation_and_pairs(self):
        rows=[execute("ablation",900,60,s,"surge",mode,mode)
              for s in (754,755,756) for mode in ("wait_fifo","wait_priority")]
        for r in rows:
            self.assertEqual(r["detours"],0)
        sums=summarize(rows)
        self.assertTrue(all(r["n"]==3 for r in sums))
        self.assertTrue(all(r["paired_delta"]==0 for r in sums if r["treatment"]=="wait_fifo"))
    def test_lookahead_parameter(self):
        arrivals,jobs=scenario(754,900,60)
        for h in (15,120):
            p=run("adaptive",arrivals,jobs,900,754,lookahead_s=h,research=True,trace=False)
            self.assertTrue(p["decisions"])
            self.assertEqual(len(p["decisions"][0]["scores"]),4)
    def test_robustness_paired(self):
        a=execute("robustness",900,60,754,"surge","exact","adaptive","exact")
        b=execute("robustness",900,60,754,"surge","missing","adaptive","missing")
        self.assertEqual(a["arrived"],b["arrived"])

if __name__ == "__main__":
    unittest.main()
