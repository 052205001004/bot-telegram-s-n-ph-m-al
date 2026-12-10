import tempfile
import unittest
from pathlib import Path

from refund_approval import RefundApprovals
from shop import Shop


class RefundApprovalTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "refund-approval.sqlite"
        self.shop = Shop(self.path)
        self.shop.seed()
        self.approvals = RefundApprovals(self.shop)
        self.order_id, _ = self.shop.checkout(71, 1, 1)

    def request(self, *, owner=71, key="customer:71:order:1", reason="Item not working"):
        return self.approvals.request(owner, self.order_id, reason, idempotency_key=key)

    def transition(self, request, state, key, **kwargs):
        return self.approvals.transition(
            request["id"], state, actor_id=900, actor_is_admin=True,
            idempotency_key=key, **kwargs,
        )

    def test_customer_opens_owned_order_and_duplicate_request_is_idempotent(self):
        first = self.request()
        replay = self.request()
        self.assertEqual(first["id"], replay["id"])
        self.assertEqual(first["state"], "REQUESTED")
        self.assertEqual(self.approvals.for_order(self.order_id)["owner"], 71)
        history = self.approvals.history(first["id"])
        self.assertEqual([event["to_state"] for event in history], ["REQUESTED"])
        self.assertEqual(history[0]["actor_id"], 71)
        self.assertEqual(history[0]["actor_is_admin"], 0)

    def test_customer_cannot_open_another_users_order_or_duplicate_under_new_key(self):
        with self.assertRaises(ValueError):
            self.request(owner=72)
        self.request()
        with self.assertRaises(ValueError):
            self.request(key="another-request")

    def test_admin_approval_and_rejection_are_audited(self):
        approval = self.request()
        self.transition(approval, "UNDER_REVIEW", "review:1", note="Checking evidence")
        result = self.transition(approval, "APPROVED", "decision:1", note="Approve original refund")
        self.assertEqual(result["state"], "APPROVED")
        events = self.approvals.history(approval["id"])
        self.assertEqual([(e["from_state"], e["to_state"]) for e in events], [
            (None, "REQUESTED"), ("REQUESTED", "UNDER_REVIEW"), ("UNDER_REVIEW", "APPROVED")
        ])
        self.assertEqual(events[-1]["actor_id"], 900)
        self.assertEqual(events[-1]["note"], "Approve original refund")

        rejected = self.shop.checkout(71, 1, 1)[0]
        request = self.approvals.request(71, rejected, "Different issue", idempotency_key="r2")
        result = self.transition(request, "REJECTED", "decision:2", note="No fault reproduced")
        self.assertEqual(result["state"], "REJECTED")

    def test_non_admin_cannot_decide_or_transition(self):
        request = self.request()
        with self.assertRaises(PermissionError):
            self.approvals.transition(request["id"], "APPROVED", actor_id=71,
                                      actor_is_admin=False, idempotency_key="customer-approve")
        with self.assertRaises(TypeError):
            self.approvals.transition(request["id"], "APPROVED", actor_id=900,
                                      idempotency_key="missing-auth")
        self.assertEqual(self.approvals.get(request["id"])["state"], "REQUESTED")

    def test_invalid_transition_and_terminal_state_are_rejected(self):
        request = self.request()
        with self.assertRaises(ValueError):
            self.transition(request, "REFUNDED", "skip-review")
        self.transition(request, "REJECTED", "reject")
        with self.assertRaises(ValueError):
            self.transition(request, "APPROVED", "approve-after-reject")

    def test_transition_retry_is_idempotent_and_key_reuse_with_different_facts_fails(self):
        request = self.request()
        first = self.transition(request, "UNDER_REVIEW", "review:retry", note="Inspect")
        replay = self.transition(request, "UNDER_REVIEW", "review:retry", note="Inspect")
        self.assertEqual(first["updated_at"], replay["updated_at"])
        self.assertEqual(len(self.approvals.history(request["id"])), 2)
        with self.assertRaises(ValueError):
            self.transition(request, "APPROVED", "review:retry", note="Changed")

    def test_explicit_stars_processing_and_credit_compensation_states_are_distinct(self):
        request = self.request()
        self.transition(request, "APPROVED", "approved")
        self.transition(request, "REFUND_PROCESSING", "stars-start")
        self.transition(request, "NEEDS_RECONCILIATION", "stars-unknown")
        self.transition(request, "REFUNDED", "stars-confirmed")
        self.assertEqual(self.approvals.get(request["id"])["state"], "REFUNDED")

        compensation_order = self.shop.checkout(71, 1, 1)[0]
        compensation = self.approvals.request(
            71, compensation_order, "Compensation approved", idempotency_key="compensation-request",
        )
        self.transition(compensation, "APPROVED", "compensation-approved")
        self.transition(compensation, "CREDIT_COMPENSATED", "compensation-ledger-recorded")
        self.assertEqual(self.approvals.get(compensation["id"])["state"], "CREDIT_COMPENSATED")
        self.assertFalse(self.shop.financial_ledger.events_for_order(self.order_id))

    def test_request_and_audit_survive_reopening_database(self):
        request = self.request()
        self.transition(request, "UNDER_REVIEW", "review-before-restart", note="Evidence pending")
        reopened = RefundApprovals(Shop(self.path))
        self.assertEqual(reopened.get(request["id"])["state"], "UNDER_REVIEW")
        self.assertEqual(len(reopened.history(request["id"])), 2)

    def test_request_idempotency_key_cannot_be_reused_with_different_facts(self):
        self.request()
        with self.assertRaises(ValueError):
            self.request(reason="Different reason")


if __name__ == "__main__":
    unittest.main()
