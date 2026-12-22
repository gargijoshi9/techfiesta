"""Pure priority state and scheduling tests; no medical predictions or DB."""
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.services.clinical_priority import (PriorityState, change_priority, acknowledge_emergency,
                                            effective_level, review_advisories)
from app.services.queue_policy import QueueCase, choose, displaced_indices

NOW = datetime(2026, 1, 1, tzinfo=timezone.utc)


class ClinicalPriorityTests(unittest.TestCase):
    def test_fresh_unassigned(self):
        self.assertEqual(PriorityState().level, "unassigned")
        self.assertIsNone(PriorityState().acknowledged_at)

    def test_assignment_records_reason(self):
        state = change_priority(PriorityState(), "urgent", "  Demo operator rationale  ", NOW, 0)
        self.assertEqual((state.level, state.reason, state.version), ("urgent", "Demo operator rationale", 1))

    def test_invalid_reason_level_and_noop(self):
        for level, reason in [("unknown", "demo"), ("urgent", "  "), ("urgent", "x"*501), ("unassigned","demo")]:
            with self.assertRaises(ValueError):
                change_priority(PriorityState(), level, reason, NOW, 0)

    def test_stale_version_rejected(self):
        with self.assertRaises(ValueError):
            change_priority(PriorityState(version=2), "urgent", "demo", NOW, 1)

    def test_ack_does_not_lower_emergency(self):
        emergency = change_priority(PriorityState(), "emergency", "demo", NOW, 0)
        ack = acknowledge_emergency(emergency, NOW, 1)
        self.assertEqual(ack.level, "emergency")
        self.assertEqual(ack.acknowledged_at, NOW)
        self.assertEqual(ack.version, 2)
        with self.assertRaises(ValueError):
            acknowledge_emergency(ack, NOW, 2)

    def test_ack_non_emergency_rejected(self):
        with self.assertRaises(ValueError):
            acknowledge_emergency(PriorityState(level="urgent"), NOW, 0)

    def test_deescalation_and_reescalation_reset_ack(self):
        e = acknowledge_emergency(change_priority(PriorityState(), "emergency", "demo", NOW, 0), NOW, 1)
        routine = change_priority(e, "routine", "operator reassessment", NOW, 2)
        fresh = change_priority(routine, "emergency", "new operator decision", NOW, 3)
        self.assertIsNone(fresh.acknowledged_at)
        self.assertEqual(fresh.version, 4)

    def test_legacy_flag_preserved(self):
        self.assertEqual(effective_level("unassigned", True), "emergency")
        self.assertEqual(effective_level("urgent", False), "urgent")
        self.assertEqual(effective_level(None, False), "unassigned")

    def test_emergency_urgent_protected_all_policies(self):
        cases = [QueueCase("old",0,False,bypasses=2), QueueCase("urgent",1,False,urgent=True),
                 QueueCase("emergency",2,False,emergency=True,manual_review=True)]
        for policy in ("fifo","flags","vigil"):
            idx, reason = choose(cases, 1000, policy, 2, 600)
            self.assertEqual((idx,reason),(2,"emergency"))
            self.assertEqual(displaced_indices(cases,idx,reason),[])
            idx, reason = choose(cases[:2],1000,policy,2,600)
            self.assertEqual((idx,reason),(1,"urgent"))
            self.assertEqual(displaced_indices(cases[:2],idx,reason),[])

    def test_equal_priority_arrival_order(self):
        cases = [QueueCase("earlier",1,False,urgent=True),QueueCase("later",2,False,urgent=True)]
        self.assertEqual(choose(cases,10,"vigil",2,600),(0,"urgent"))

    def test_multi_finding_reliability_advisories(self):
        prediction = SimpleNamespace(status="available", model_evidence={"review_reasons": [
            "Edema: disagreement", "Pleural Effusion: insufficient models"]},
            stability_label="Stable", shift_status="Reference data insufficient")
        reasons = review_advisories(prediction, [], False)
        self.assertIn("Edema: disagreement", reasons)
        self.assertIn("Pleural Effusion: insufficient models", reasons)
        self.assertIn("Reference distribution check requires review", reasons)
        self.assertEqual(PriorityState().level, "unassigned")

    def test_missing_prediction_advisory(self):
        self.assertIn("Model prediction unavailable", review_advisories(None, [], False))

if __name__ == "__main__":
    unittest.main()
