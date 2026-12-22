"""Pure scheduling and timed simulation tests; no ML or DB dependency."""
import sys
import unittest
from pathlib import Path
from dataclasses import replace
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.services.queue_policy import QueueCase, choose, displaced_indices
from app.services.queue_simulation import replay, simulate, generate_trace, summarize


class QueuePolicyTests(unittest.TestCase):
    def test_empty(self):
        self.assertEqual(choose([], 0, "vigil", 2, 600), (-1,"empty"))

    def test_age_barrier(self):
        p = [QueueCase("old",0,False), QueueCase("flag",500,True)]
        self.assertEqual(choose(p,599,"vigil",2,600),(1,"flagged"))
        self.assertEqual(choose(p,600,"vigil",2,600),(0,"waiting_time"))

    def test_bypass_barrier(self):
        p=[QueueCase("old",0,False,bypasses=2),QueueCase("flag",1,True)]
        self.assertEqual(choose(p,2,"vigil",2,600),(0,"bypass"))
        self.assertEqual(choose(p,2,"flags",2,600),(1,"flagged"))

    def test_emergency_precedence_no_bypass(self):
        p=[QueueCase("old",0,False,bypasses=2),QueueCase("em",1,False,emergency=True)]
        for policy in ("fifo","flags","vigil"):
            idx,reason=choose(p,1000,policy,2,600)
            self.assertEqual((idx,reason),(1,"emergency"))
            self.assertEqual(displaced_indices(p,idx,reason),[])

    def test_manual_review_not_promoted(self):
        p=[QueueCase("old",0,False), QueueCase("manual",1,True,manual_review=True)]
        self.assertEqual(choose(p,2,"vigil",2,600),(0,"fifo"))

    def test_truth_not_used(self):
        p=[QueueCase("a",0,False,positive=True),QueueCase("b",1,True,positive=False)]
        q=[replace(c,positive=not c.positive) for c in p]
        self.assertEqual(choose(p,2,"vigil",2,600),choose(q,2,"vigil",2,600))

    def test_cap_zero_fifo(self):
        trace=generate_trace(3,40,30,120)
        f=replay(trace,"fifo",0,600)
        v=replay(trace,"vigil",0,600)
        self.assertEqual(f,v)

    def test_arrivals_and_idle(self):
        trace=[QueueCase("a",0,False,service=10),QueueCase("b",20,True,service=10)]
        r=replay(trace,"vigil",2,600)["rows"]
        self.assertEqual([x["start_seconds"] for x in r],[0,20])
        self.assertEqual([x["wait_seconds"] for x in r],[0,0])

    def test_many_traces_no_violations_paired_inputs(self):
        for seed in range(30):
            trace=generate_trace(seed,100,20,120)
            old=[replace(c) for c in trace]
            for cap in (0,1,2,4):
                r=replay(trace,"vigil",cap,600)
                self.assertEqual(len(r["rows"]),100)
                self.assertEqual(r["protection_violations"],0)
                self.assertLessEqual(max(x["bypasses"] for x in r["rows"]),cap)
                self.assertTrue(all(x["start_seconds"]>=x["arrival_seconds"] for x in r["rows"]))
            self.assertEqual(trace,old)

    def test_paired_reproducible_metrics(self):
        r=simulate(seed=42,count=60,repeats=5)
        self.assertEqual(r,simulate(seed=42,count=60,repeats=5))
        self.assertEqual({p["completed"] for p in r["policies"]},{300})
        self.assertEqual({p["positive_count"] for p in r["policies"]},{r["policies"][0]["positive_count"]})
        self.assertEqual({p["missed_positive_count"] for p in r["policies"]},{r["policies"][0]["missed_positive_count"]})
        trace_sets=[{(x["case_code"],x["arrival_seconds"],x["service_seconds"]) for x in p["first_run"]} for p in r["policies"]]
        self.assertEqual(trace_sets[0],trace_sets[1])
        self.assertEqual(trace_sets[0],trace_sets[2])

    def test_metrics_correct(self):
        rows=replay([QueueCase("a",0,False,service=10,positive=True),
                     QueueCase("b",0,True,service=10,positive=True)],"fifo",2,600)["rows"]
        stats=summarize(rows)
        self.assertEqual(stats["mean_wait_seconds"],5)
        self.assertEqual(stats["p95_wait_seconds"],10)
        self.assertEqual(stats["missed_positive_mean_wait_seconds"],0)

if __name__ == "__main__":
    unittest.main()
