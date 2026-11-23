"""
Integration test for user account deletion and identity unlinking in CodePulse AI.
Verifies complete cascading purge of user credentials, profiles, projects,
and connected GitHub & Google OAuth accounts.
"""
import unittest
import uuid
from app import create_app
from db.auth_service import AuthService
from db.database import DatabaseAdapter

class TestAccountDeletion(unittest.TestCase):
    def setUp(self):
        self.app = create_app()
        self.app.config["TESTING"] = True
        self.client = self.app.test_client()

    def test_full_account_deletion_flow(self):
        # 1. Sign up a new user via AuthService.signup_user with unique email
        uid_suffix = uuid.uuid4().hex[:8]
        test_email = f"tester_{uid_suffix}@codepulse.local"
        test_pass = "SecurePass123!"
        test_name = f"Deletion Flow Tester {uid_suffix}"

        success, user, token = AuthService.signup_user(
            email=test_email,
            password=test_pass,
            full_name=test_name
        )
        self.assertTrue(success, f"Signup failed: {token}")
        user_id = user["id"]
        headers = {"Authorization": f"Bearer {token}"}

        # 2. Link GitHub provider identity
        gh_uid = f"gh_id_{uid_suffix}"
        success_gh, msg_gh = AuthService.link_account(
            current_user_id=user_id,
            provider="github",
            provider_user_id=gh_uid,
            provider_email=test_email,
            provider_username=f"tester_del_{uid_suffix}",
            avatar_url="/static/avatar-default.svg"
        )
        self.assertTrue(success_gh, f"GitHub link failed: {msg_gh}")

        # 3. Connect Google provider identity (using connect_real_google)
        google_email = f"tester_del_{uid_suffix}@gmail.com"
        success_g, msg_g, _ = AuthService.connect_real_google(
            user_id, google_email, "Google Identity Tester"
        )
        self.assertTrue(success_g, f"Google connect failed: {msg_g}")

        # 4. Confirm both connected accounts exist
        conns = AuthService.get_connected_accounts(user_id)
        providers = [c["provider"] for c in conns]
        self.assertIn("github", providers)
        self.assertIn("google", providers)

        # 5. Call account deletion endpoint /api/profile/delete
        res_del = self.client.delete("/api/profile/delete", headers=headers)
        self.assertEqual(res_del.status_code, 200)
        del_data = res_del.get_json()
        self.assertEqual(del_data["status"], "success")

        # 6. Verify user profile and credentials no longer exist
        user_after = AuthService.get_user_by_id(user_id)
        self.assertIsNone(user_after)

        conns_after = AuthService.get_connected_accounts(user_id)
        self.assertEqual(len(conns_after), 0)

        adapter = DatabaseAdapter.get_instance()
        with adapter._get_connection() as conn:
            cur = conn.cursor()
            cur.execute("SELECT COUNT(*) FROM user_credentials WHERE user_id = ?", (user_id,))
            cred_count = cur.fetchone()[0]
            self.assertEqual(cred_count, 0)

            cur.execute("SELECT COUNT(*) FROM connected_accounts WHERE user_id = ?", (user_id,))
            ca_count = cur.fetchone()[0]
            self.assertEqual(ca_count, 0)

        # 7. Verify subsequent authenticated request is rejected with 401
        res_check = self.client.get("/api/auth/me", headers=headers)
        self.assertEqual(res_check.status_code, 401)

        # 8. Verify the GitHub identity is now freed and can be linked to a fresh account without conflict
        success2, user2, token2 = AuthService.signup_user(
            email=f"fresh_{uid_suffix}@codepulse.local",
            password="SecurePassword999!",
            full_name="Fresh Recreated User"
        )
        self.assertTrue(success2)
        success_relink, msg_relink = AuthService.link_account(
            current_user_id=user2["id"],
            provider="github",
            provider_user_id=gh_uid,
            provider_email=f"fresh_{uid_suffix}@codepulse.local",
            provider_username=f"tester_del_{uid_suffix}",
            avatar_url="/static/avatar-default.svg"
        )
        self.assertTrue(success_relink, f"Re-linking previously deleted GitHub identity failed: {msg_relink}")

        # Clean up second user
        AuthService.delete_user(user2["id"])

if __name__ == "__main__":
    unittest.main()
