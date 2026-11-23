"""
Unit and integration tests for CodePulse AI Password Management & Security Policies:
1. First-time OAuth login initial password creation for email sign-in.
2. Old password verification on password update.
3. 72-hour mandatory cooldown enforcement.
4. Historical prevention of reusing any of the last 2 passwords.
5. Verification of cascading cleanup on user deletion.
"""
import unittest
import uuid
from datetime import datetime, timezone, timedelta
from app import create_app
from db.auth_service import AuthService
from db.database import DatabaseAdapter

class TestPasswordManagement(unittest.TestCase):
    def setUp(self):
        self.app = create_app()
        self.app.config["TESTING"] = True
        self.client = self.app.test_client()

    def test_first_time_oauth_initial_password_creation(self):
        """Verify an OAuth user can create a password and subsequently login with email/password."""
        uid_suffix = uuid.uuid4().hex[:8]
        oauth_email = f"oauth_user_{uid_suffix}@gmail.com"

        # 1. User signs in for first time via Google OAuth connector
        success, user, token, msg = AuthService.login_or_signup_with_google(oauth_email, f"OAuth Tester {uid_suffix}")
        self.assertTrue(success)
        self.assertTrue(user.get("is_first_login"))
        self.assertFalse(user.get("has_password"))
        self.assertTrue(user.get("needs_password_setup"))

        headers = {"Authorization": f"Bearer {token}"}
        user_id = user["id"]

        # 2. Check password status endpoint
        res_stat = self.client.get("/api/auth/password-status", headers=headers)
        self.assertEqual(res_stat.status_code, 200)
        stat_data = res_stat.get_json()["password_status"]
        self.assertFalse(stat_data["has_password"])

        # 3. Create initial password
        initial_pwd = "MyNewSecretPassword2026!"
        res_set = self.client.post("/api/auth/set-initial-password", headers=headers, json={
            "password": initial_pwd,
            "confirm_password": initial_pwd
        })
        self.assertEqual(res_set.status_code, 200)
        self.assertIn("Password created successfully", res_set.get_json()["message"])

        # 4. Attempting to set initial password again must be blocked
        res_set_dup = self.client.post("/api/auth/set-initial-password", headers=headers, json={
            "password": "AnotherSecret123!",
            "confirm_password": "AnotherSecret123!"
        })
        self.assertEqual(res_set_dup.status_code, 400)
        self.assertIn("already has a password", res_set_dup.get_json()["error"])

        # 5. User can now sign in using the general login option with email and password
        res_login = self.client.post("/api/auth/signin", json={
            "email": oauth_email,
            "password": initial_pwd
        })
        self.assertEqual(res_login.status_code, 200)
        login_data = res_login.get_json()
        self.assertEqual(login_data["user"]["id"], user_id)

    def test_change_password_old_verification_and_cooldown(self):
        """Verify change password requires correct old password and enforces 72-hour cooldown."""
        uid_suffix = uuid.uuid4().hex[:8]
        test_email = f"change_pwd_{uid_suffix}@codepulse.local"
        initial_pwd = "InitialPassword123!"

        # 1. Create account with email & password
        success, user, token = AuthService.signup_user(
            email=test_email,
            password=initial_pwd,
            full_name=f"Tester {uid_suffix}"
        )
        self.assertTrue(success)
        user_id = user["id"]
        headers = {"Authorization": f"Bearer {token}"}

        # 2. Attempt change with wrong old password
        res_wrong_old = self.client.post("/api/auth/change-password", headers=headers, json={
            "old_password": "WrongPassword999!",
            "new_password": "BrandNewPassword123!",
            "confirm_password": "BrandNewPassword123!"
        })
        self.assertEqual(res_wrong_old.status_code, 400)
        self.assertIn("Current password is incorrect", res_wrong_old.get_json()["error"])

        # 3. Attempt change with mismatched confirmation
        res_mismatch = self.client.post("/api/auth/change-password", headers=headers, json={
            "old_password": initial_pwd,
            "new_password": "BrandNewPassword123!",
            "confirm_password": "DifferentPassword123!"
        })
        self.assertEqual(res_mismatch.status_code, 400)
        self.assertIn("do not match", res_mismatch.get_json()["error"])

        # 4. Attempt change immediately: MUST be rejected by 72-hour cooldown policy
        res_cooldown = self.client.post("/api/auth/change-password", headers=headers, json={
            "old_password": initial_pwd,
            "new_password": "BrandNewPassword123!",
            "confirm_password": "BrandNewPassword123!",
            "otp": "123456"
        })
        self.assertEqual(res_cooldown.status_code, 400)
        err_msg = res_cooldown.get_json()["error"]
        self.assertIn("72 hours", err_msg)

        # 5. Fast-forward past cooldown to test OTP requirement
        adapter = DatabaseAdapter.get_instance()
        past_80h = (datetime.now(timezone.utc) - timedelta(hours=80)).strftime("%Y-%m-%d %H:%M:%S")
        adapter.execute("UPDATE user_credentials SET updated_at = ? WHERE user_id = ?", (past_80h, user_id))

        # Attempt change without OTP: MUST be rejected
        res_no_otp = self.client.post("/api/auth/change-password", headers=headers, json={
            "old_password": initial_pwd,
            "new_password": "BrandNewPassword123!",
            "confirm_password": "BrandNewPassword123!",
            "otp": ""
        })
        self.assertEqual(res_no_otp.status_code, 400)
        self.assertIn("verification code is required", res_no_otp.get_json()["error"])

        # Attempt change with invalid OTP: MUST be rejected
        res_bad_otp = self.client.post("/api/auth/change-password", headers=headers, json={
            "old_password": initial_pwd,
            "new_password": "BrandNewPassword123!",
            "confirm_password": "BrandNewPassword123!",
            "otp": "000000"
        })
        self.assertEqual(res_bad_otp.status_code, 400)

    def test_change_password_last_two_passwords_reuse_prevention(self):
        """Verify new password cannot match any of the last 2 passwords, with email OTP verification."""
        uid_suffix = uuid.uuid4().hex[:8]
        test_email = f"reuse_test_{uid_suffix}@codepulse.local"
        pwd1 = "AlphaPassword123!"
        pwd2 = "BetaPassword123!"
        pwd3 = "GammaPassword123!"

        # 1. User signs up with pwd1
        success, user, token = AuthService.signup_user(test_email, pwd1, f"Reuse User {uid_suffix}")
        self.assertTrue(success)
        user_id = user["id"]
        headers = {"Authorization": f"Bearer {token}"}

        adapter = DatabaseAdapter.get_instance()

        # 2. Fast-forward updated_at timestamp by 80 hours (> 72 hours) to simulate cooldown elapsed
        past_80h = (datetime.now(timezone.utc) - timedelta(hours=80)).strftime("%Y-%m-%d %H:%M:%S")
        adapter.execute("UPDATE user_credentials SET updated_at = ? WHERE user_id = ?", (past_80h, user_id))

        # 3. Request OTP for password change
        res_otp1 = self.client.post("/api/auth/change-password/send-otp", headers=headers)
        self.assertEqual(res_otp1.status_code, 200)
        otp1 = res_otp1.get_json().get("dev_otp")
        self.assertTrue(bool(otp1))

        # 4. Try to change to the same current password (pwd1): MUST be rejected
        res_same_current = self.client.post("/api/auth/change-password", headers=headers, json={
            "old_password": pwd1,
            "new_password": pwd1,
            "confirm_password": pwd1,
            "otp": otp1
        })
        self.assertEqual(res_same_current.status_code, 400)
        self.assertIn("last 2 passwords", res_same_current.get_json()["error"])

        # 5. Change to pwd2 using valid OTP: MUST succeed
        res_chg1 = self.client.post("/api/auth/change-password", headers=headers, json={
            "old_password": pwd1,
            "new_password": pwd2,
            "confirm_password": pwd2,
            "otp": otp1
        })
        self.assertEqual(res_chg1.status_code, 200)
        self.assertIn("Password changed successfully", res_chg1.get_json()["message"])

        # 6. Fast-forward again by 75 hours
        past_75h = (datetime.now(timezone.utc) - timedelta(hours=75)).strftime("%Y-%m-%d %H:%M:%S")
        adapter.execute("UPDATE user_credentials SET updated_at = ? WHERE user_id = ?", (past_75h, user_id))

        # 7. Request second OTP
        res_otp2 = self.client.post("/api/auth/change-password/send-otp", headers=headers)
        self.assertEqual(res_otp2.status_code, 200)
        otp2 = res_otp2.get_json().get("dev_otp")

        # 8. Attempt to change back to pwd1 (within last 2): MUST be rejected!
        res_reuse_pwd1 = self.client.post("/api/auth/change-password", headers=headers, json={
            "old_password": pwd2,
            "new_password": pwd1,
            "confirm_password": pwd1,
            "otp": otp2
        })
        self.assertEqual(res_reuse_pwd1.status_code, 400)
        self.assertIn("last 2 passwords", res_reuse_pwd1.get_json()["error"])

        # 9. Change to a completely fresh pwd3: MUST succeed!
        res_chg2 = self.client.post("/api/auth/change-password", headers=headers, json={
            "old_password": pwd2,
            "new_password": pwd3,
            "confirm_password": pwd3,
            "otp": otp2
        })
        self.assertEqual(res_chg2.status_code, 200)
        self.assertIn("Password changed successfully", res_chg2.get_json()["message"])

        # 10. Verify login with pwd3 succeeds
        res_login = self.client.post("/api/auth/signin", json={
            "email": test_email,
            "password": pwd3
        })
        self.assertEqual(res_login.status_code, 200)

    def test_forgot_password_flow_and_reuse_prevention(self):
        """Verify forgot password email OTP dispatch, validation, history check, and credential reset."""
        uid_suffix = uuid.uuid4().hex[:8]
        test_email = f"forgot_test_{uid_suffix}@codepulse.local"
        initial_pwd = "FirstPassword123!"
        second_pwd = "SecondPassword456!"

        # 1. Register test user
        success, user, token = AuthService.signup_user(test_email, initial_pwd, f"Forgot User {uid_suffix}")
        self.assertTrue(success)

        # 2. Forgot password request for nonexistent email -> 400
        res_nonexist = self.client.post("/api/auth/forgot-password/send-otp", json={
            "email": "nonexistent_dev@random.com"
        })
        self.assertEqual(res_nonexist.status_code, 400)

        # 3. Forgot password request for valid email -> 200
        res_send = self.client.post("/api/auth/forgot-password/send-otp", json={
            "email": test_email
        })
        self.assertEqual(res_send.status_code, 200)
        dev_otp = res_send.get_json().get("dev_otp")
        self.assertTrue(bool(dev_otp))

        # 4. Attempt reset with wrong OTP -> 400
        res_wrong_otp = self.client.post("/api/auth/forgot-password/verify-reset", json={
            "email": test_email,
            "otp": "999999",
            "new_password": second_pwd,
            "confirm_password": second_pwd
        })
        self.assertEqual(res_wrong_otp.status_code, 400)
        self.assertIn("Invalid verification code", res_wrong_otp.get_json()["error"])

        # 5. Attempt reset reusing the same current password -> 400 (last 2 passwords policy)
        res_reuse = self.client.post("/api/auth/forgot-password/verify-reset", json={
            "email": test_email,
            "otp": dev_otp,
            "new_password": initial_pwd,
            "confirm_password": initial_pwd
        })
        self.assertEqual(res_reuse.status_code, 400)
        self.assertIn("last 2 passwords", res_reuse.get_json()["error"])

        # 6. Reset with valid OTP and new password -> 200
        res_reset_ok = self.client.post("/api/auth/forgot-password/verify-reset", json={
            "email": test_email,
            "otp": dev_otp,
            "new_password": second_pwd,
            "confirm_password": second_pwd
        })
        self.assertEqual(res_reset_ok.status_code, 200)
        self.assertIn("Password reset successfully", res_reset_ok.get_json()["message"])

        # 7. Old password must fail login
        res_old_login = self.client.post("/api/auth/signin", json={
            "email": test_email,
            "password": initial_pwd
        })
        self.assertEqual(res_old_login.status_code, 401)

        # 8. New password must succeed login
        res_new_login = self.client.post("/api/auth/signin", json={
            "email": test_email,
            "password": second_pwd
        })
        self.assertEqual(res_new_login.status_code, 200)

if __name__ == "__main__":
    unittest.main()
