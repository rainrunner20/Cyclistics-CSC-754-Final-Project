import tempfile,unittest
from pathlib import Path
from cyclistics.v3_research import execute,replay_case,run_study
class DashboardTests(unittest.TestCase):
    def test_replay(self):
        row=execute("holdout",1500,90,2754,"late_cluster","adaptive","adaptive","exact")
        self.assertEqual(replay_case(row)["result"]["metrics"]["departed"],row["departed"])
        row["departed"]+=1
        with self.assertRaises(ValueError): replay_case(row)
    def test_invalid(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError): run_study(2,Path(d))
