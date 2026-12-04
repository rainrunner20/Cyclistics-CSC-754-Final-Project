import unittest
from cyclistics.v3_server import run_payload

class ServerInputTests(unittest.TestCase):
    def test_real_run(self):
        p=run_payload({"horizon":30,"rate":0})
        self.assertEqual(len(p["policies"]),4)
        self.assertTrue(all(r["metrics"]["arrived"]==0 for r in p["policies"]))
    def test_invalid_limits(self):
        for payload in [{"horizon":601},{"rate":float("nan")},{"seed":True},{"observations":{}}]:
            with self.assertRaises(ValueError):
                run_payload(payload)

if __name__ == "__main__":
    unittest.main()
