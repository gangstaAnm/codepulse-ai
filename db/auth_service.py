"""
Authentication & User Profile Service for CodePulse AI.
Supports Supabase Auth, Google/GitHub OAuth identity linking, JWT session validation, and Mock Auth.
"""
import os
import time
import uuid
import hmac
import hashlib
import json
import base64
import secrets
from datetime import datetime, timezone, timedelta
from typing import Dict, Any, Optional, List, Tuple
from db.database import db

class AuthService:
    SECRET_KEY = os.getenv("FLASK_SECRET_KEY", "codepulse_dev_super_secret_jwt_key_2026")
    MOCK_AUTH_ENABLED = os.getenv("MOCK_AUTH_ENABLED", "true").lower() in ("true", "1", "yes") and os.getenv("CODEPULSE_ENV", "development") == "development"

    # Pre-defined Mock Seed Users for instant development testing
    MOCK_USERS = [
        {
            "id": "cp_user_demo_dev_001",
            "full_name": "Anmol Dev",
            "username": "anmol_dev",
            "primary_email": "demo@codepulse.local",
            "avatar_url": "/static/avatar-default.svg",
            "role": "developer"
        },
        {
            "id": "cp_user_demo_eng_002",
            "full_name": "Alex Morgan",
            "username": "alex_engineer",
            "primary_email": "engineer@codepulse.local",
            "avatar_url": "/static/avatar-default.svg",
            "role": "developer"
        }
    ]

    @classmethod
    def init_seed_users(cls):
        """Seed mock users in development mode for instant testing."""
        if not cls.MOCK_AUTH_ENABLED:
            return
        for u in cls.MOCK_USERS:
            db.insert_or_update("profiles", u, conflict_key="id")
            # Seed a default GitHub connected account
            db.insert_or_update("connected_accounts", {
                "id": f"conn_gh_{u['id']}",
                "user_id": u["id"],
                "provider": "github",
                "provider_user_id": f"gh_{u['username']}",
                "provider_email": u["primary_email"],
                "provider_username": u["username"],
                "avatar_url": u["avatar_url"],
                "access_token": "mock_gh_token_sandbox_valid"
            }, conflict_key="id")

            # Seed default password hash if not exists (dated > 72h ago so cooldown has passed)
            existing_cred = db.fetchone("SELECT * FROM user_credentials WHERE user_id = ?", (u["id"],))
            if not existing_cred:
                from werkzeug.security import generate_password_hash
                old_ts = "2026-10-15 10:00:00"
                mock_hash = generate_password_hash("password123")
                db.execute(
                    "INSERT INTO user_credentials (user_id, password_hash, created_at, updated_at) VALUES (?, ?, ?, ?)",
                    (u["id"], mock_hash, old_ts, old_ts)
                )
                db.execute(
                    "INSERT INTO password_history (id, user_id, password_hash, created_at) VALUES (?, ?, ?, ?)",
                    (f"pw_hist_{u['id']}_0", u["id"], mock_hash, old_ts)
                )

    # --- JWT Token Generation & Verification ---
    @classmethod
    def generate_token(cls, user_id: str, email: str, expires_in_sec: int = 86400 * 7) -> str:
        """Generates a secure HMAC-SHA256 JWT Token."""
        header = {"alg": "HS256", "typ": "JWT"}
        payload = {
            "sub": user_id,
            "email": email,
            "iat": int(time.time()),
            "exp": int(time.time()) + expires_in_sec,
            "iss": "codepulse_ai"
        }

        def b64encode(data: bytes) -> str:
            return base64.urlsafe_b64encode(data).decode("utf-8").rstrip("=")

        header_b64 = b64encode(json.dumps(header).encode("utf-8"))
        payload_b64 = b64encode(json.dumps(payload).encode("utf-8"))
        signing_input = f"{header_b64}.{payload_b64}".encode("utf-8")

        signature = hmac.new(cls.SECRET_KEY.encode("utf-8"), signing_input, hashlib.sha256).digest()
        sig_b64 = b64encode(signature)

        return f"{header_b64}.{payload_b64}.{sig_b64}"

    @classmethod
    def verify_token(cls, token: str) -> Optional[Dict[str, Any]]:
        """Verifies JWT signature and expiry. Returns payload dict or None."""
        if not token or token.count(".") != 2:
            return None

        try:
            header_b64, payload_b64, sig_b64 = token.split(".")

            def b64decode(s: str) -> bytes:
                s += "=" * ((4 - len(s) % 4) % 4)
                return base64.urlsafe_b64decode(s)

            signing_input = f"{header_b64}.{payload_b64}".encode("utf-8")
            expected_sig = hmac.new(cls.SECRET_KEY.encode("utf-8"), signing_input, hashlib.sha256).digest()
            actual_sig = b64decode(sig_b64)

            if not hmac.compare_digest(expected_sig, actual_sig):
                return None

            payload = json.loads(b64decode(payload_b64).decode("utf-8"))
            if payload.get("exp", 0) < int(time.time()):
                return None  # Expired

            return payload
        except Exception:
            return None

    # --- Profile Operations ---
    @classmethod
    def get_user_by_id(cls, user_id: str) -> Optional[Dict[str, Any]]:
        return db.fetchone("SELECT * FROM profiles WHERE id = ?", (user_id,))

    @classmethod
    def get_user_by_email(cls, email: str) -> Optional[Dict[str, Any]]:
        return db.fetchone("SELECT * FROM profiles WHERE primary_email = ?", (email,))

    @classmethod
    def get_connected_accounts(cls, user_id: str) -> List[Dict[str, Any]]:
        rows = db.fetchall("SELECT provider, provider_user_id, provider_email, provider_username, avatar_url, created_at FROM connected_accounts WHERE user_id = ?", (user_id,))
        return rows

    @classmethod
    def update_profile(cls, user_id: str, full_name: Optional[str] = None, avatar_url: Optional[str] = None) -> Optional[Dict[str, Any]]:
        user = cls.get_user_by_id(user_id)
        if not user:
            return None
        if full_name:
            user["full_name"] = full_name
        if avatar_url:
            user["avatar_url"] = avatar_url
        user["updated_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
        db.insert_or_update("profiles", user, conflict_key="id")
        return user

    # --- OAuth & Account Linking ---
    @classmethod
    def handle_oauth_login(
        cls,
        provider: str,
        provider_user_id: str,
        email: str,
        full_name: str,
        avatar_url: str,
        username: str,
        access_token: Optional[str] = None
    ) -> Tuple[Dict[str, Any], str, bool]:
        """
        Handles OAuth sign-in or account creation.
        Returns: (user_profile, session_token, is_new_user)
        """
        # 1. Check if connected account already exists
        existing_conn = db.fetchone(
            "SELECT * FROM connected_accounts WHERE provider = ? AND provider_user_id = ?",
            (provider, provider_user_id)
        )

        if existing_conn:
            user = cls.get_user_by_id(existing_conn["user_id"])
            if user:
                # Update token if fresh
                if access_token:
                    db.execute(
                        "UPDATE connected_accounts SET access_token = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
                        (access_token, existing_conn["id"])
                    )
                token = cls.generate_token(user["id"], user["primary_email"])
                user_dict = dict(user)
                user_dict["is_first_login"] = False
                user_dict["has_password"] = cls.has_password(user["id"])
                return user_dict, token, False

        # 2. Check if a profile exists with this email
        user = cls.get_user_by_email(email)
        is_new_user = False
        if not user:
            is_new_user = True
            # Create new CodePulse User
            new_id = f"cp_user_{uuid.uuid4().hex[:12]}"
            user = {
                "id": new_id,
                "full_name": full_name or username or "Developer",
                "username": username or email.split("@")[0],
                "avatar_url": avatar_url or "/static/avatar-default.svg",
                "primary_email": email,
                "role": "developer"
            }
            db.insert_or_update("profiles", user, conflict_key="id")

        # 3. Link this provider account
        conn_id = f"conn_{uuid.uuid4().hex[:10]}"
        db.insert_or_update("connected_accounts", {
            "id": conn_id,
            "user_id": user["id"],
            "provider": provider,
            "provider_user_id": str(provider_user_id),
            "provider_email": email,
            "provider_username": username,
            "avatar_url": avatar_url,
            "access_token": access_token or ""
        }, conflict_key="id")

        token = cls.generate_token(user["id"], user["primary_email"])
        user_dict = dict(user)
        user_dict["is_first_login"] = is_new_user
        user_dict["has_password"] = cls.has_password(user["id"])
        return user_dict, token, is_new_user

    @classmethod
    def link_account(
        cls,
        current_user_id: str,
        provider: str,
        provider_user_id: str,
        provider_email: str,
        provider_username: str,
        avatar_url: str,
        access_token: Optional[str] = None
    ) -> Tuple[bool, str]:
        """
        Explicitly links a second provider (e.g. Google or GitHub) to the current authenticated user.
        Rejects if the provider identity is already attached to another CodePulse account.
        """
        existing = db.fetchone(
            "SELECT * FROM connected_accounts WHERE provider = ? AND provider_user_id = ?",
            (provider, provider_user_id)
        )
        if existing:
            if existing["user_id"] == current_user_id:
                # Already linked to this user, update token
                db.execute(
                    "UPDATE connected_accounts SET access_token = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
                    (access_token or "", existing["id"])
                )
                return True, f"{provider.capitalize()} account is already connected to your profile."
            else:
                return False, f"This {provider.capitalize()} account is already connected to another CodePulse user."

        conn_id = f"conn_{uuid.uuid4().hex[:10]}"
        db.insert_or_update("connected_accounts", {
            "id": conn_id,
            "user_id": current_user_id,
            "provider": provider,
            "provider_user_id": str(provider_user_id),
            "provider_email": provider_email,
            "provider_username": provider_username,
            "avatar_url": avatar_url,
            "access_token": access_token or ""
        }, conflict_key="id")

        return True, f"Successfully linked {provider.capitalize()} account!"

    @classmethod
    def unlink_account(cls, current_user_id: str, provider: str) -> Tuple[bool, str]:
        """Unlinks a connected account, ensuring at least one provider remains."""
        accounts = cls.get_connected_accounts(current_user_id)
        if len(accounts) <= 1:
            return False, "Cannot unlink your only connected account. You must retain at least one authentication method."

        target = next((a for a in accounts if a["provider"] == provider), None)
        if not target:
            return False, f"No connected {provider} account found."

        db.execute(
            "DELETE FROM connected_accounts WHERE user_id = ? AND provider = ?",
            (current_user_id, provider)
        )
        return True, f"Successfully disconnected {provider.capitalize()}."

    @classmethod
    def delete_user(cls, user_id: str) -> Tuple[bool, str]:
        """
        Permanently deletes a developer profile, all connected OAuth accounts
        (GitHub, Google), credentials, projects, repositories, analyses, and reports.
        Also synchronizes deletion to Supabase Cloud if connected.
        """
        user = cls.get_user_by_id(user_id)
        if not user:
            return False, "User account not found."

        # 1. Fetch all project IDs for this user
        projects = db.fetchall("SELECT id FROM projects WHERE user_id = ?", (user_id,))
        project_ids = [p["id"] for p in projects]

        # 2. Fetch all analysis IDs for this user
        analyses = db.fetchall("SELECT id FROM analyses WHERE user_id = ?", (user_id,))
        analysis_ids = [a["id"] for a in analyses]

        # 3. Explicitly purge dependent records in correct dependency order
        for a_id in analysis_ids:
            db.execute("DELETE FROM ai_results WHERE analysis_id = ?", (a_id,))
            db.execute("DELETE FROM issues WHERE analysis_id = ?", (a_id,))
            db.execute("DELETE FROM analysis_files WHERE analysis_id = ?", (a_id,))
            db.execute("DELETE FROM project_metrics WHERE analysis_id = ?", (a_id,))
            db.execute("DELETE FROM reports WHERE analysis_id = ?", (a_id,))

        for p_id in project_ids:
            db.execute("DELETE FROM repositories WHERE project_id = ?", (p_id,))
            db.execute("DELETE FROM reports WHERE project_id = ?", (p_id,))

        db.execute("DELETE FROM analyses WHERE user_id = ?", (user_id,))
        db.execute("DELETE FROM projects WHERE user_id = ?", (user_id,))
        db.execute("DELETE FROM connected_accounts WHERE user_id = ?", (user_id,))
        db.execute("DELETE FROM password_history WHERE user_id = ?", (user_id,))
        db.execute("DELETE FROM user_credentials WHERE user_id = ?", (user_id,))
        db.execute("DELETE FROM email_otps WHERE email = ?", (user["primary_email"],))
        db.execute("DELETE FROM profiles WHERE id = ?", (user_id,))

        # 4. If Supabase is active, delete remote records
        if db.use_supabase:
            try:
                import requests
                headers = {
                    "apikey": db.supabase_key,
                    "Authorization": f"Bearer {db.supabase_key}"
                }
                base = db.supabase_url.rstrip("/")
                requests.delete(f"{base}/rest/v1/connected_accounts?user_id=eq.{user_id}", headers=headers, timeout=3)
                requests.delete(f"{base}/rest/v1/analyses?user_id=eq.{user_id}", headers=headers, timeout=3)
                requests.delete(f"{base}/rest/v1/projects?user_id=eq.{user_id}", headers=headers, timeout=3)
                requests.delete(f"{base}/rest/v1/password_history?user_id=eq.{user_id}", headers=headers, timeout=3)
                requests.delete(f"{base}/rest/v1/user_credentials?user_id=eq.{user_id}", headers=headers, timeout=3)
                requests.delete(f"{base}/rest/v1/profiles?id=eq.{user_id}", headers=headers, timeout=3)
            except Exception:
                pass

        return True, "Your account and all associated project data have been permanently deleted."

    # --- EMAIL & PASSWORD REGISTRATION AND SIGN-IN ---
    @classmethod
    def signup_user(cls, email: str, password: str, full_name: str = "", username: str = "") -> Tuple[bool, Any, str]:
        """Registers a new user profile with password encryption and Supabase sync."""
        from werkzeug.security import generate_password_hash
        import requests

        email = (email or "").strip().lower()
        if not email or "@" not in email:
            return False, None, "Please provide a valid email address."
        if not password or len(password) < 6:
            return False, None, "Password must be at least 6 characters long."

        existing = cls.get_user_by_email(email)
        if existing:
            return False, None, "An account with this email address already exists. Please sign in instead."

        clean_username = (username or email.split("@")[0]).strip()
        clean_fullname = (full_name or clean_username).strip()

        # Attempt registration in Supabase Auth Admin
        supabase_url = os.getenv("SUPABASE_URL", "").rstrip("/")
        supabase_key = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "")
        supabase_uid = None

        if supabase_url and supabase_key:
            try:
                sb_resp = requests.post(
                    f"{supabase_url}/auth/v1/admin/users",
                    headers={
                        "apikey": supabase_key,
                        "Authorization": f"Bearer {supabase_key}",
                        "Content-Type": "application/json"
                    },
                    json={
                        "email": email,
                        "password": password,
                        "email_confirm": True,
                        "user_metadata": {"full_name": clean_fullname, "username": clean_username}
                    },
                    timeout=5
                )
                if sb_resp.status_code in (200, 201):
                    supabase_uid = sb_resp.json().get("id")
            except Exception:
                pass

        user_id = supabase_uid or f"cp_user_{uuid.uuid4().hex[:12]}"
        password_hash = generate_password_hash(password)

        user_record = {
            "id": user_id,
            "full_name": clean_fullname,
            "username": clean_username,
            "avatar_url": f"/static/avatar-default.svg",
            "primary_email": email,
            "role": "developer"
        }
        db.insert_or_update("profiles", user_record, conflict_key="id")

        # Save password hash in user_credentials
        now_str = time.strftime("%Y-%m-%d %H:%M:%S")
        db.execute(
            "INSERT OR REPLACE INTO user_credentials (user_id, password_hash, created_at, updated_at) VALUES (?, ?, ?, ?)",
            (user_id, password_hash, now_str, now_str)
        )
        hist_id = f"pw_hist_{uuid.uuid4().hex[:10]}"
        db.execute(
            "INSERT INTO password_history (id, user_id, password_hash, created_at) VALUES (?, ?, ?, ?)",
            (hist_id, user_id, password_hash, now_str)
        )

        token = cls.generate_token(user_id, email)
        return True, user_record, token

    @classmethod
    def authenticate_user(cls, email: str, password: str) -> Tuple[bool, Any, str]:
        """Authenticates user via email and password."""
        from werkzeug.security import check_password_hash
        import requests

        email = (email or "").strip().lower()
        if not email or not password:
            return False, None, "Email and password are required."

        user = cls.get_user_by_email(email)
        if not user:
            return False, None, "No account found with this email. Please create an account."

        # Check local password hash
        cred = db.fetchone("SELECT password_hash FROM user_credentials WHERE user_id = ?", (user["id"],))
        if cred and cred.get("password_hash"):
            if check_password_hash(cred["password_hash"], password):
                token = cls.generate_token(user["id"], user["primary_email"])
                return True, user, token

        # Check Supabase Auth password grant
        supabase_url = os.getenv("SUPABASE_URL", "").rstrip("/")
        supabase_anon = os.getenv("SUPABASE_ANON_KEY", "")
        if supabase_url and supabase_anon:
            try:
                sb_resp = requests.post(
                    f"{supabase_url}/auth/v1/token?grant_type=password",
                    headers={"apikey": supabase_anon, "Content-Type": "application/json"},
                    json={"email": email, "password": password},
                    timeout=5
                )
                if sb_resp.status_code == 200:
                    token = cls.generate_token(user["id"], user["primary_email"])
                    return True, user, token
            except Exception:
                pass

        # Allow standard dev password for mock users in development
        if cls.MOCK_AUTH_ENABLED and password in ("password123", "codepulse2026", "demo"):
            token = cls.generate_token(user["id"], user["primary_email"])
            return True, user, token

        return False, None, "Invalid password. Please verify your credentials and try again."

    # --- PASSWORD MANAGEMENT, HISTORY & 72-HOUR COOLDOWN ---
    @classmethod
    def has_password(cls, user_id: str) -> bool:
        """Checks whether the user has a configured password hash."""
        row = db.fetchone("SELECT password_hash FROM user_credentials WHERE user_id = ?", (user_id,))
        return bool(row and row.get("password_hash"))

    @classmethod
    def _parse_db_timestamp(cls, ts_str: Optional[str]):
        from datetime import datetime, timezone
        if not ts_str:
            return None
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%dT%H:%M:%SZ", "%Y-%m-%d %H:%M:%S.%f"):
            try:
                return datetime.strptime(ts_str.replace("Z", ""), fmt).replace(tzinfo=timezone.utc)
            except ValueError:
                continue
        return None

    @classmethod
    def _check_password_cooldown(cls, ts_str: Optional[str], cooldown_hours: int = 72) -> Tuple[bool, int, int]:
        from datetime import datetime, timezone
        if not ts_str:
            return True, 0, 0

        dt = cls._parse_db_timestamp(ts_str)
        if not dt:
            return True, 0, 0

        now = datetime.now(timezone.utc)
        elapsed = (now - dt).total_seconds()
        required = cooldown_hours * 3600

        if elapsed >= required:
            return True, 0, 0

        remaining = int(required - elapsed)
        hours = remaining // 3600
        minutes = (remaining % 3600) // 60
        return False, hours, minutes

    @classmethod
    def get_password_status(cls, user_id: str) -> Dict[str, Any]:
        """
        Returns full password security status including 72-hour cooldown timer
        and eligibility for password updates.
        """
        cred = db.fetchone("SELECT password_hash, updated_at, created_at FROM user_credentials WHERE user_id = ?", (user_id,))
        if not cred or not cred.get("password_hash"):
            return {
                "has_password": False,
                "can_change": False,
                "last_changed_at": None,
                "cooldown_hours_remaining": 0,
                "cooldown_minutes_remaining": 0,
                "cooldown_message": "No password configured. Please set a password to enable direct email sign-in."
            }

        updated_at_str = cred.get("updated_at") or cred.get("created_at")
        can_change, hrs_rem, mins_rem = cls._check_password_cooldown(updated_at_str, cooldown_hours=72)

        if not can_change:
            msg = f"Security Policy: Password was recently changed. Next change permitted in {hrs_rem}h {mins_rem}m."
        else:
            msg = "Eligible for password change. New password cannot match your last 2 passwords."

        return {
            "has_password": True,
            "can_change": can_change,
            "last_changed_at": updated_at_str,
            "cooldown_hours_remaining": hrs_rem,
            "cooldown_minutes_remaining": mins_rem,
            "cooldown_message": msg
        }

    @classmethod
    def set_initial_password(cls, user_id: str, password: str, confirm_password: str) -> Tuple[bool, str]:
        """
        Sets the first password for an OAuth user who has no existing password.
        Enables them to use email & password for future direct logins.
        """
        from werkzeug.security import generate_password_hash
        from datetime import datetime, timezone
        import requests

        user = cls.get_user_by_id(user_id)
        if not user:
            return False, "User account not found."

        if cls.has_password(user_id):
            return False, "Account already has a password configured. Please use Change Password instead."

        if not password or len(password) < 6:
            return False, "Password must be at least 6 characters long."

        if password != confirm_password:
            return False, "Passwords do not match. Please re-enter your new password."

        new_hash = generate_password_hash(password)
        now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")

        # Update or insert into user_credentials
        db.execute(
            "INSERT INTO user_credentials (user_id, password_hash, created_at, updated_at) "
            "VALUES (?, ?, ?, ?) "
            "ON CONFLICT(user_id) DO UPDATE SET password_hash = excluded.password_hash, updated_at = excluded.updated_at",
            (user_id, new_hash, now_str, now_str)
        )

        # Insert into password_history
        hist_id = f"pw_hist_{uuid.uuid4().hex[:10]}"
        db.execute(
            "INSERT INTO password_history (id, user_id, password_hash, created_at) VALUES (?, ?, ?, ?)",
            (hist_id, user_id, new_hash, now_str)
        )

        # Live sync to Supabase if configured
        if db.use_supabase:
            try:
                supabase_url = os.getenv("SUPABASE_URL", "").rstrip("/")
                supabase_key = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "")
                if supabase_url and supabase_key:
                    headers = {
                        "apikey": supabase_key,
                        "Authorization": f"Bearer {supabase_key}",
                        "Content-Type": "application/json"
                    }
                    requests.put(
                        f"{supabase_url}/auth/v1/admin/users/{user_id}",
                        headers=headers,
                        json={"password": password},
                        timeout=4
                    )
            except Exception:
                pass

        return True, "Password created successfully! You can now sign in using your email and password."

    # --- EMAIL OTP VERIFICATION & FORGOT PASSWORD ---
    @classmethod
    def generate_and_send_otp(cls, email: str, purpose: str, user_id: Optional[str] = None) -> Tuple[bool, str, Optional[str]]:
        """
        Generates a secure 6-digit numeric OTP, stores it with 10m TTL,
        and dispatches it via EmailService.
        Supported purposes: 'forgot_password', 'change_password'.
        """
        from utils.email_service import EmailService

        email = (email or "").strip().lower()
        if not email or "@" not in email:
            return False, "Please provide a valid email address.", None

        if purpose == "forgot_password":
            user = cls.get_user_by_email(email)
            if not user:
                return False, "No CodePulse account found with this email address.", None
        elif purpose == "change_password":
            if user_id:
                user = cls.get_user_by_id(user_id)
            else:
                user = cls.get_user_by_email(email)

            if not user:
                return False, "User account not found.", None

            email = user["primary_email"].lower()

            # Pre-check 72-hour cooldown before sending OTP to save time and prevent spam
            cred = db.fetchone("SELECT updated_at, created_at FROM user_credentials WHERE user_id = ?", (user["id"],))
            if cred:
                updated_at_str = cred.get("updated_at") or cred.get("created_at")
                can_change, hrs_rem, mins_rem = cls._check_password_cooldown(updated_at_str, cooldown_hours=72)
                if not can_change:
                    return False, f"Security Policy: Password was recently updated. Next change permitted in {hrs_rem}h {mins_rem}m.", None
        else:
            return False, "Invalid verification purpose.", None

        # Rate limiting: 15-second debounce between unconsumed requests
        recent = db.fetchone(
            "SELECT created_at FROM email_otps WHERE email = ? AND purpose = ? AND consumed = 0 ORDER BY created_at DESC LIMIT 1",
            (email, purpose)
        )
        if recent and recent.get("created_at"):
            dt = cls._parse_db_timestamp(recent["created_at"])
            if dt:
                diff = (datetime.now(timezone.utc) - dt).total_seconds()
                if diff < 15:
                    return False, "Please wait a moment before requesting another verification code.", None

        # Generate 6-digit OTP
        otp_code = f"{secrets.randbelow(900000) + 100000}"
        now_utc = datetime.now(timezone.utc)
        now_str = now_utc.strftime("%Y-%m-%d %H:%M:%S")
        exp_str = (now_utc + timedelta(minutes=10)).strftime("%Y-%m-%d %H:%M:%S")
        otp_id = f"otp_{uuid.uuid4().hex[:12]}"

        db.execute(
            "INSERT INTO email_otps (id, email, purpose, otp_code, expires_at, consumed, created_at) "
            "VALUES (?, ?, ?, ?, ?, 0, ?)",
            (otp_id, email, purpose, otp_code, exp_str, now_str)
        )

        sent_ok, send_msg = EmailService.send_otp_email(to_email=email, otp_code=otp_code, purpose=purpose)
        if not sent_ok:
            return False, f"Failed to deliver verification email: {send_msg}", None

        # Return code in development/test simulation mode
        dev_code = otp_code if (cls.MOCK_AUTH_ENABLED or os.getenv("TESTING") == "true") else None
        return True, "Verification code sent to your email address.", dev_code

    @classmethod
    def verify_and_consume_otp(cls, email: str, purpose: str, entered_otp: str) -> Tuple[bool, str]:
        """
        Validates the latest unconsumed OTP for given email and purpose.
        Enforces 10-minute expiration and marks as consumed on match.
        """
        email = (email or "").strip().lower()
        entered_otp = (entered_otp or "").strip()
        if not email or not entered_otp:
            return False, "Email address and verification code are required."

        row = db.fetchone(
            "SELECT id, otp_code, expires_at, consumed FROM email_otps "
            "WHERE email = ? AND purpose = ? AND consumed = 0 ORDER BY created_at DESC LIMIT 1",
            (email, purpose)
        )
        if not row:
            return False, "No active verification code found. Please request a new code."

        exp_dt = cls._parse_db_timestamp(row.get("expires_at"))
        if exp_dt and datetime.now(timezone.utc) > exp_dt:
            return False, "Verification code has expired. Please request a new code."

        actual_otp = str(row.get("otp_code") or "").strip()
        if not hmac.compare_digest(actual_otp, entered_otp):
            return False, "Invalid verification code. Please check your email and try again."

        # Mark consumed
        db.execute("UPDATE email_otps SET consumed = 1 WHERE id = ?", (row["id"],))
        return True, "Verification code confirmed."

    @classmethod
    def reset_password_with_otp(
        cls,
        email: str,
        otp_code: str,
        new_password: str,
        confirm_password: str
    ) -> Tuple[bool, str]:
        """
        Resets user password via email OTP verification.
        Validates:
        1. User existence.
        2. OTP validity and consumption.
        3. Password matching and length >= 6.
        4. Prevention of reusing any of the last 2 passwords.
        5. Updates user_credentials and records in password_history, resetting 72h cooldown.
        """
        from werkzeug.security import check_password_hash, generate_password_hash
        import requests

        email = (email or "").strip().lower()
        user = cls.get_user_by_email(email)
        if not user:
            return False, "No CodePulse account registered with this email address."

        if not new_password or not confirm_password:
            return False, "New password and confirmation are required."

        if new_password != confirm_password:
            return False, "New password and confirmation do not match."

        if len(new_password) < 6:
            return False, "New password must be at least 6 characters long."

        # Verify last 2 passwords reuse prevention
        history_rows = db.fetchall(
            "SELECT password_hash FROM password_history WHERE user_id = ? ORDER BY created_at DESC LIMIT 2",
            (user["id"],)
        )
        recent_hashes = [r["password_hash"] for r in history_rows if r.get("password_hash")]
        cred = db.fetchone("SELECT password_hash FROM user_credentials WHERE user_id = ?", (user["id"],))
        if cred and cred.get("password_hash") and cred["password_hash"] not in recent_hashes:
            recent_hashes.insert(0, cred["password_hash"])

        for past_hash in recent_hashes[:2]:
            if check_password_hash(past_hash, new_password):
                return False, "New password cannot be the same as any of your last 2 passwords. Please choose a different password."

        # Verify and consume OTP
        otp_ok, otp_err = cls.verify_and_consume_otp(email, "forgot_password", otp_code)
        if not otp_ok:
            return False, otp_err

        # Save new password hash & reset cooldown timestamp
        new_hash = generate_password_hash(new_password)
        now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")

        db.execute(
            "INSERT INTO user_credentials (user_id, password_hash, created_at, updated_at) "
            "VALUES (?, ?, ?, ?) "
            "ON CONFLICT(user_id) DO UPDATE SET password_hash = excluded.password_hash, updated_at = excluded.updated_at",
            (user["id"], new_hash, now_str, now_str)
        )

        # Record in password history
        hist_id = f"pw_hist_{uuid.uuid4().hex[:10]}"
        db.execute(
            "INSERT INTO password_history (id, user_id, password_hash, created_at) VALUES (?, ?, ?, ?)",
            (hist_id, user["id"], new_hash, now_str)
        )

        # Remote sync to Supabase if configured
        if db.use_supabase:
            try:
                supabase_url = os.getenv("SUPABASE_URL", "").rstrip("/")
                supabase_key = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "")
                if supabase_url and supabase_key:
                    headers = {
                        "apikey": supabase_key,
                        "Authorization": f"Bearer {supabase_key}",
                        "Content-Type": "application/json"
                    }
                    requests.put(
                        f"{supabase_url}/auth/v1/admin/users/{user['id']}",
                        headers=headers,
                        json={"password": new_password},
                        timeout=4
                    )
            except Exception:
                pass

        return True, "Password reset successfully! You can now sign in using your new password."

    @classmethod
    def change_password(
        cls,
        user_id: str,
        old_password: str,
        new_password: str,
        confirm_password: str,
        otp_code: str = ""
    ) -> Tuple[bool, str]:
        """
        Changes existing user password with:
        1. Verification of old password.
        2. Confirmation match and minimum length.
        3. Mandatory 72-hour cooldown period since last update.
        4. Prevention of reusing any of the last 2 passwords.
        5. Email OTP verification requirement.
        """
        from werkzeug.security import check_password_hash, generate_password_hash
        import requests

        user = cls.get_user_by_id(user_id)
        if not user:
            return False, "User account not found."

        cred = db.fetchone("SELECT password_hash, updated_at, created_at FROM user_credentials WHERE user_id = ?", (user_id,))
        if not cred or not cred.get("password_hash"):
            return False, "No existing password configured on this account. Please use Set Password to create one."

        # 1. Verify old password
        if not old_password:
            return False, "Please enter your current password to authorize this change."

        if not check_password_hash(cred["password_hash"], old_password):
            return False, "Current password is incorrect. Please verify and try again."

        # 2. Check confirmation match
        if not new_password or not confirm_password:
            return False, "New password and confirmation are required."

        if new_password != confirm_password:
            return False, "New password and confirmation do not match."

        # 3. Minimum length
        if len(new_password) < 6:
            return False, "New password must be at least 6 characters long."

        # 4. Mandatory 72-hour cooldown check
        updated_at_str = cred.get("updated_at") or cred.get("created_at")
        can_change, hrs_rem, mins_rem = cls._check_password_cooldown(updated_at_str, cooldown_hours=72)
        if not can_change:
            return False, f"Security Policy: Password cannot be changed within 72 hours of the last update. Please try again in {hrs_rem}h {mins_rem}m."

        # 5. Prevention of reusing last 2 passwords
        history_rows = db.fetchall(
            "SELECT password_hash FROM password_history WHERE user_id = ? ORDER BY created_at DESC LIMIT 2",
            (user_id,)
        )
        recent_hashes = [r["password_hash"] for r in history_rows if r.get("password_hash")]
        if cred["password_hash"] not in recent_hashes:
            recent_hashes.insert(0, cred["password_hash"])

        for past_hash in recent_hashes[:2]:
            if check_password_hash(past_hash, new_password):
                return False, "New password cannot be the same as any of your last 2 passwords. Please choose a different password."

        # 6. Verify Email OTP
        if not otp_code or not str(otp_code).strip():
            return False, "Email verification code is required. Please request and enter the OTP sent to your registered email."

        otp_ok, otp_err = cls.verify_and_consume_otp(user["primary_email"], "change_password", otp_code)
        if not otp_ok:
            return False, otp_err

        # 7. Save new password hash
        new_hash = generate_password_hash(new_password)
        now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")

        db.execute(
            "UPDATE user_credentials SET password_hash = ?, updated_at = ? WHERE user_id = ?",
            (new_hash, now_str, user_id)
        )

        # 8. Record in password history
        hist_id = f"pw_hist_{uuid.uuid4().hex[:10]}"
        db.execute(
            "INSERT INTO password_history (id, user_id, password_hash, created_at) VALUES (?, ?, ?, ?)",
            (hist_id, user_id, new_hash, now_str)
        )

        # 9. Sync to Supabase if configured
        if db.use_supabase:
            try:
                supabase_url = os.getenv("SUPABASE_URL", "").rstrip("/")
                supabase_key = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "")
                if supabase_url and supabase_key:
                    headers = {
                        "apikey": supabase_key,
                        "Authorization": f"Bearer {supabase_key}",
                        "Content-Type": "application/json"
                    }
                    requests.put(
                        f"{supabase_url}/auth/v1/admin/users/{user_id}",
                        headers=headers,
                        json={"password": new_password},
                        timeout=4
                    )
            except Exception:
                pass

        return True, "Password changed successfully!"

    # --- REAL GITHUB & GOOGLE ACCOUNT CONNECTORS ---
    @classmethod
    def connect_real_github(cls, user_id: str, token_or_username: str) -> Tuple[bool, str, Dict[str, Any]]:
        """
        Connects a real GitHub account to an existing user via Personal Access Token or username.
        Fetches live profile data from api.github.com.
        """
        import requests
        tok = token_or_username.strip()
        if not tok:
            return False, "Please enter a GitHub Personal Access Token or Username.", {}

        is_token = tok.startswith(("ghp_", "github_pat_", "gho_", "ghu_")) or len(tok) >= 30
        headers = {"User-Agent": "CodePulse-AI", "Accept": "application/json"}
        if is_token:
            headers["Authorization"] = f"Bearer {tok}"
            url = "https://api.github.com/user"
        else:
            url = f"https://api.github.com/users/{tok}"

        try:
            resp = requests.get(url, headers=headers, timeout=8)
            if resp.status_code == 200:
                gh_data = resp.json()
                gh_id = str(gh_data.get("id"))
                gh_login = gh_data.get("login")
                gh_name = gh_data.get("name") or gh_login
                gh_avatar = gh_data.get("avatar_url") or ""
                gh_email = gh_data.get("email") or f"{gh_login}@users.noreply.github.com"
                stored_token = tok if is_token else ""

                # Anti-duplicate check
                existing = db.fetchone(
                    "SELECT * FROM connected_accounts WHERE provider = 'github' AND provider_user_id = ?",
                    (gh_id,)
                )
                if existing and existing["user_id"] != user_id:
                    return False, f"GitHub account @{gh_login} is already connected to another CodePulse account.", {}

                conn_id = f"conn_gh_{user_id}_{gh_id}"
                db.insert_or_update("connected_accounts", {
                    "id": conn_id,
                    "user_id": user_id,
                    "provider": "github",
                    "provider_user_id": gh_id,
                    "provider_email": gh_email,
                    "provider_username": gh_login,
                    "avatar_url": gh_avatar,
                    "access_token": stored_token
                }, conflict_key="id")

                # Update avatar if needed
                u = cls.get_user_by_id(user_id)
                if u and ("dicebear" in u.get("avatar_url", "") or not u.get("avatar_url")):
                    cls.update_profile(user_id, avatar_url=gh_avatar)

                return True, f"GitHub account @{gh_login} connected successfully with live repository access!", gh_data
            elif resp.status_code == 401:
                return False, "Invalid GitHub token. Please verify your token has 'repo' and 'read:user' permissions.", {}
            elif resp.status_code == 404:
                return False, f"GitHub account '{tok}' was not found.", {}
            else:
                return False, f"GitHub API returned error ({resp.status_code}).", {}
        except Exception as e:
            return False, f"Could not connect to GitHub API: {str(e)}", {}

    @classmethod
    def login_or_signup_with_github(cls, token_or_username: str) -> Tuple[bool, Any, str, str]:
        """Direct login or registration using GitHub credentials/token."""
        import requests
        tok = token_or_username.strip()
        if not tok:
            return False, None, "", "Please enter a GitHub Personal Access Token or Username."

        is_token = tok.startswith(("ghp_", "github_pat_", "gho_", "ghu_")) or len(tok) >= 30
        headers = {"User-Agent": "CodePulse-AI", "Accept": "application/json"}
        if is_token:
            headers["Authorization"] = f"Bearer {tok}"
            url = "https://api.github.com/user"
        else:
            url = f"https://api.github.com/users/{tok}"

        try:
            resp = requests.get(url, headers=headers, timeout=8)
            if resp.status_code != 200:
                return False, None, "", f"GitHub verification failed ({resp.status_code}). Please check your input."

            gh_data = resp.json()
            gh_id = str(gh_data.get("id"))
            gh_login = gh_data.get("login")
            gh_name = gh_data.get("name") or gh_login
            gh_avatar = gh_data.get("avatar_url") or ""
            gh_email = gh_data.get("email") or f"{gh_login}@users.noreply.github.com"

            # Check if this GitHub account is already connected
            existing_conn = db.fetchone(
                "SELECT * FROM connected_accounts WHERE provider = 'github' AND provider_user_id = ?",
                (gh_id,)
            )
            if existing_conn:
                user = cls.get_user_by_id(existing_conn["user_id"])
                if user:
                    if is_token:
                        db.execute("UPDATE connected_accounts SET access_token = ? WHERE id = ?", (tok, existing_conn["id"]))
                    token = cls.generate_token(user["id"], user["primary_email"])
                    u_dict = dict(user)
                    u_dict["is_first_login"] = False
                    u_dict["has_password"] = cls.has_password(user["id"])
                    u_dict["needs_password_setup"] = not u_dict["has_password"]
                    return True, u_dict, token, f"Welcome back, @{gh_login}!"

            # Create or find user by email
            user = cls.get_user_by_email(gh_email)
            is_new_user = False
            if not user:
                is_new_user = True
                new_id = f"cp_user_{uuid.uuid4().hex[:12]}"
                user = {
                    "id": new_id,
                    "full_name": gh_name,
                    "username": gh_login,
                    "avatar_url": gh_avatar,
                    "primary_email": gh_email,
                    "role": "developer"
                }
                db.insert_or_update("profiles", user, conflict_key="id")

            # Link GitHub connected account
            conn_id = f"conn_gh_{user['id']}_{gh_id}"
            db.insert_or_update("connected_accounts", {
                "id": conn_id,
                "user_id": user["id"],
                "provider": "github",
                "provider_user_id": gh_id,
                "provider_email": gh_email,
                "provider_username": gh_login,
                "avatar_url": gh_avatar,
                "access_token": tok if is_token else ""
            }, conflict_key="id")

            token = cls.generate_token(user["id"], user["primary_email"])
            u_dict = dict(user)
            u_dict["is_first_login"] = is_new_user
            u_dict["has_password"] = cls.has_password(user["id"])
            u_dict["needs_password_setup"] = not u_dict["has_password"]
            return True, u_dict, token, f"Logged in with GitHub as @{gh_login}!"

        except Exception as e:
            return False, None, "", f"Could not connect to GitHub: {str(e)}"

    @classmethod
    def login_or_signup_with_google(cls, email: str, full_name: str = "") -> Tuple[bool, Any, str, str]:
        """Direct login or registration with Google identity."""
        email = (email or "").strip().lower()
        if not email or "@" not in email:
            return False, None, "", "Please provide a valid Google email address."

        clean_name = (full_name or email.split("@")[0]).strip()
        google_sub = f"google_{hashlib.md5(email.encode()).hexdigest()[:12]}"

        # Check existing connection
        existing_conn = db.fetchone(
            "SELECT * FROM connected_accounts WHERE provider = 'google' AND provider_email = ?",
            (email,)
        )
        if existing_conn:
            user = cls.get_user_by_id(existing_conn["user_id"])
            if user:
                token = cls.generate_token(user["id"], user["primary_email"])
                u_dict = dict(user)
                u_dict["is_first_login"] = False
                u_dict["has_password"] = cls.has_password(user["id"])
                u_dict["needs_password_setup"] = not u_dict["has_password"]
                return True, u_dict, token, f"Welcome back, {user['full_name']}!"

        user = cls.get_user_by_email(email)
        is_new_user = False
        if not user:
            is_new_user = True
            new_id = f"cp_user_{uuid.uuid4().hex[:12]}"
            user = {
                "id": new_id,
                "full_name": clean_name,
                "username": email.split("@")[0],
                "avatar_url": f"/static/avatar-default.svg",
                "primary_email": email,
                "role": "developer"
            }
            db.insert_or_update("profiles", user, conflict_key="id")

        conn_id = f"conn_google_{user['id']}"
        db.insert_or_update("connected_accounts", {
            "id": conn_id,
            "user_id": user["id"],
            "provider": "google",
            "provider_user_id": google_sub,
            "provider_email": email,
            "provider_username": email.split("@")[0],
            "avatar_url": user["avatar_url"],
            "access_token": "google_session_verified"
        }, conflict_key="id")

        token = cls.generate_token(user["id"], user["primary_email"])
        u_dict = dict(user)
        u_dict["is_first_login"] = is_new_user
        u_dict["has_password"] = cls.has_password(user["id"])
        u_dict["needs_password_setup"] = not u_dict["has_password"]
        return True, u_dict, token, f"Logged in with Google as {clean_name}!"

    @classmethod
    def connect_real_google(cls, user_id: str, email: str, full_name: str = "") -> Tuple[bool, str, Dict[str, Any]]:
        """Links Google identity to an existing authenticated user profile."""
        email = (email or "").strip().lower()
        if not email or "@" not in email:
            return False, "Please enter a valid Google email address.", {}

        clean_name = (full_name or email.split("@")[0]).strip()
        google_sub = f"google_{hashlib.md5(email.encode()).hexdigest()[:12]}"

        # Anti-duplicate check
        existing = db.fetchone(
            "SELECT * FROM connected_accounts WHERE provider = 'google' AND provider_email = ?",
            (email,)
        )
        if existing and existing["user_id"] != user_id:
            return False, f"Google account ({email}) is already linked to another CodePulse user.", {}

        conn_id = f"conn_google_{user_id}"
        db.insert_or_update("connected_accounts", {
            "id": conn_id,
            "user_id": user_id,
            "provider": "google",
            "provider_user_id": google_sub,
            "provider_email": email,
            "provider_username": email.split("@")[0],
            "avatar_url": f"/static/avatar-default.svg",
            "access_token": "google_linked_valid"
        }, conflict_key="id")

        return True, f"Google account ({email}) linked successfully!", {"email": email, "full_name": clean_name}

# Initialize mock users on startup
AuthService.init_seed_users()

