import unittest

from app.identity.state_machine import (
    AttemptStatus, IdentityTransitionError, admin_decision, transition_attempt,
)


class IdentityStateMachineTests(unittest.TestCase):
    def test_pending_attempt_can_finish_verified(self):
        self.assertEqual(transition_attempt("pending", "verified"), "verified")

    def test_pending_attempt_can_route_to_manual_review(self):
        self.assertEqual(transition_attempt("pending", "manual_review"), "manual_review")

    def test_attempt_cannot_skip_pending(self):
        with self.assertRaises(IdentityTransitionError):
            transition_attempt("verified", "pending")

    def test_terminal_attempt_is_immutable(self):
        for status in ("verified", "rejected", "manual_review", "failed", "expired", "cancelled"):
            with self.subTest(status=status), self.assertRaises(IdentityTransitionError):
                transition_attempt(status, "failed")

    def test_provider_verified_does_not_approve_case_without_admin(self):
        with self.assertRaisesRegex(IdentityTransitionError, "IDENTITY_COUNTRY_ADMIN_REQUIRED"):
            admin_decision("manual_review", "approved", is_country_admin=False,
                           is_subject=False, verification_passed=True, documents_cleared=True)

    def test_admin_cannot_approve_self(self):
        with self.assertRaisesRegex(IdentityTransitionError, "IDENTITY_ADMIN_SELF_APPROVAL_FORBIDDEN"):
            admin_decision("manual_review", "approved", is_country_admin=True,
                           is_subject=True, verification_passed=True, documents_cleared=True)

    def test_approval_requires_verified_attempt(self):
        with self.assertRaisesRegex(IdentityTransitionError, "IDENTITY_VERIFICATION_NOT_PASSED"):
            admin_decision("verification_pending", "approved", is_country_admin=True,
                           is_subject=False, verification_passed=False, documents_cleared=True)

    def test_approval_requires_cleared_documents(self):
        with self.assertRaisesRegex(IdentityTransitionError, "IDENTITY_CASE_HAS_UNCLEARED_DOCUMENTS"):
            admin_decision("manual_review", "approved", is_country_admin=True,
                           is_subject=False, verification_passed=True, documents_cleared=False)

    def test_country_admin_can_approve_when_all_gates_pass(self):
        self.assertEqual(admin_decision("manual_review", "approved", is_country_admin=True,
                         is_subject=False, verification_passed=True, documents_cleared=True), "approved")

    def test_country_admin_can_reject_after_review(self):
        self.assertEqual(admin_decision("ministry_review", "rejected", is_country_admin=True,
                         is_subject=False, verification_passed=False, documents_cleared=True), "rejected")

    def test_cannot_decide_draft_case(self):
        with self.assertRaises(IdentityTransitionError):
            admin_decision("draft", "approved", is_country_admin=True, is_subject=False,
                           verification_passed=True, documents_cleared=True)


if __name__ == "__main__":
    unittest.main()
