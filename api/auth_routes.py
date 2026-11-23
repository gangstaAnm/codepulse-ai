"""
Authentication API Blueprint for CodePulse AI.
Handles OAuth endpoints (GitHub, Google), JWT session management, and development Mock Auth.
"""
import os
import requests
from flask import Blueprint, request, jsonify, g, redirect, make_response
from db.auth_service import AuthService
from api.auth_middleware import require_auth, optional_auth

auth_bp = Blueprint("auth_bp", __name__)

@auth_bp.route("/me", methods=["GET"])
@require_auth
def get_current_user():
    """Returns profile and connected accounts for authenticated user."""
    accounts = AuthService.get_connected_accounts(g.user_id)
    pwd_status = AuthService.get_password_status(g.user_id)
    return jsonify({
        "status": "success",
        "user": g.user,
        "connected_accounts": accounts,
        "password_status": pwd_status
    })

@auth_bp.route("/mock-login", methods=["POST"])
def mock_login():
    """
    Development-only Mock Login for instant UI testing without requiring OAuth keys.
    Strictly disabled when CODEPULSE_ENV != 'development' or MOCK_AUTH_ENABLED is false.
    """
    if not AuthService.MOCK_AUTH_ENABLED:
        return jsonify({
            "status": "error",
            "error": "Mock authentication disabled in this environment."
        }), 403

    data = request.get_json() or {}
    user_id = data.get("user_id", "cp_user_demo_dev_001")

    # Find matching mock user
    user = AuthService.get_user_by_id(user_id)
    if not user:
        # Re-initialize seed users if needed
        AuthService.init_seed_users()
        user = AuthService.get_user_by_id(user_id)

    if not user:
        return jsonify({"status": "error", "error": "Mock user not found."}), 404

    token = AuthService.generate_token(user["id"], user["primary_email"])
    resp = make_response(jsonify({
        "status": "success",
        "message": f"Logged in as {user['full_name']}",
        "token": token,
        "user": user
    }))
    resp.set_cookie("codepulse_token", token, httponly=False, samesite="Lax", max_age=86400*7)
    return resp

@auth_bp.route("/logout", methods=["POST"])
def logout():
    """Invalidates session cookie."""
    resp = make_response(jsonify({
        "status": "success",
        "message": "Logged out successfully"
    }))
    resp.delete_cookie("codepulse_token")
    return resp

# --- EMAIL & PASSWORD REGISTRATION & SIGN-IN ---
@auth_bp.route("/signup", methods=["POST"])
def signup():
    """Registers a brand-new user with email and password."""
    data = request.get_json() or {}
    email = data.get("email", "")
    password = data.get("password", "")
    full_name = data.get("full_name", "")
    username = data.get("username", "")

    success, user, token_or_err = AuthService.signup_user(
        email=email,
        password=password,
        full_name=full_name,
        username=username
    )
    if not success:
        return jsonify({"status": "error", "error": token_or_err}), 400

    resp = make_response(jsonify({
        "status": "success",
        "message": f"Welcome to CodePulse AI, {user['full_name']}!",
        "token": token_or_err,
        "user": user
    }), 201)
    resp.set_cookie("codepulse_token", token_or_err, httponly=False, samesite="Lax", max_age=86400*7)
    return resp

@auth_bp.route("/signin", methods=["POST"])
@auth_bp.route("/login", methods=["POST"])
def signin():
    """Authenticates existing user with email and password."""
    data = request.get_json() or {}
    email = data.get("email", "")
    password = data.get("password", "")

    success, user, token_or_err = AuthService.authenticate_user(email=email, password=password)
    if not success:
        return jsonify({"status": "error", "error": token_or_err}), 401

    resp = make_response(jsonify({
        "status": "success",
        "message": f"Welcome back, {user['full_name']}!",
        "token": token_or_err,
        "user": user
    }), 200)
    resp.set_cookie("codepulse_token", token_or_err, httponly=False, samesite="Lax", max_age=86400*7)
    return resp

# --- PASSWORD MANAGEMENT & SECURITY POLICY ---
@auth_bp.route("/password-status", methods=["GET"])
@require_auth
def password_status_endpoint():
    """Returns password configuration status and 72-hour cooldown timer."""
    status = AuthService.get_password_status(g.user_id)
    return jsonify({
        "status": "success",
        "password_status": status
    })

@auth_bp.route("/set-initial-password", methods=["POST"])
@require_auth
def set_initial_password_endpoint():
    """Sets initial password for OAuth users to enable direct email sign-in."""
    data = request.get_json() or {}
    password = data.get("password", "")
    confirm_password = data.get("confirm_password", "")

    success, msg = AuthService.set_initial_password(g.user_id, password, confirm_password)
    if not success:
        return jsonify({"status": "error", "error": msg}), 400

    status = AuthService.get_password_status(g.user_id)
    return jsonify({
        "status": "success",
        "message": msg,
        "password_status": status
    })

@auth_bp.route("/forgot-password/send-otp", methods=["POST"])
def forgot_password_send_otp():
    """Sends a 6-digit verification code to the registered email for password recovery."""
    data = request.get_json() or {}
    email = data.get("email", "").strip()

    if not email:
        return jsonify({"status": "error", "error": "Email address is required."}), 400

    success, msg, dev_code = AuthService.generate_and_send_otp(email=email, purpose="forgot_password")
    if not success:
        return jsonify({"status": "error", "error": msg}), 400

    payload = {"status": "success", "message": msg}
    if dev_code:
        payload["dev_otp"] = dev_code
    return jsonify(payload), 200

@auth_bp.route("/forgot-password/verify-reset", methods=["POST"])
def forgot_password_verify_reset():
    """Verifies OTP and resets user password with history reuse validation."""
    data = request.get_json() or {}
    email = data.get("email", "").strip()
    otp = data.get("otp", "").strip()
    new_password = data.get("new_password", "")
    confirm_password = data.get("confirm_password", "")

    success, msg = AuthService.reset_password_with_otp(
        email=email,
        otp_code=otp,
        new_password=new_password,
        confirm_password=confirm_password
    )
    if not success:
        return jsonify({"status": "error", "error": msg}), 400

    return jsonify({"status": "success", "message": msg}), 200

@auth_bp.route("/change-password/send-otp", methods=["POST"])
@require_auth
def change_password_send_otp():
    """Dispatches a 6-digit OTP to the authenticated user's email before password modification."""
    user = AuthService.get_user_by_id(g.user_id)
    if not user:
        return jsonify({"status": "error", "error": "User account not found."}), 404

    success, msg, dev_code = AuthService.generate_and_send_otp(
        email=user["primary_email"],
        purpose="change_password",
        user_id=g.user_id
    )
    if not success:
        return jsonify({"status": "error", "error": msg}), 400

    payload = {"status": "success", "message": msg}
    if dev_code:
        payload["dev_otp"] = dev_code
    return jsonify(payload), 200

@auth_bp.route("/change-password", methods=["POST"])
@require_auth
def change_password_endpoint():
    """
    Changes password with old password verification, OTP verification, 72-hour cooldown enforcement,
    and prevention of reusing any of the last 2 passwords.
    """
    data = request.get_json() or {}
    old_password = data.get("old_password", "")
    new_password = data.get("new_password", "")
    confirm_password = data.get("confirm_password", "")
    otp = data.get("otp") or data.get("otp_code") or ""

    success, msg = AuthService.change_password(
        g.user_id,
        old_password,
        new_password,
        confirm_password,
        otp_code=otp
    )
    if not success:
        return jsonify({"status": "error", "error": msg}), 400

    status = AuthService.get_password_status(g.user_id)
    return jsonify({
        "status": "success",
        "message": msg,
        "password_status": status
    })

# --- REAL GITHUB & GOOGLE CONNECTORS (Direct Token / Username) ---
@auth_bp.route("/connect-github", methods=["POST"])
@optional_auth
def connect_github():
    """
    Connects a real GitHub account.
    If authenticated: links GitHub to current profile.
    If unauthenticated: logs in or signs up with GitHub.
    """
    data = request.get_json() or {}
    token_or_username = data.get("token") or data.get("username") or data.get("pat_or_username") or ""

    if not token_or_username:
        return jsonify({"status": "error", "error": "GitHub Personal Access Token or Username is required."}), 400

    if g.user_id:
        # Link to authenticated user
        success, msg, gh_data = AuthService.connect_real_github(g.user_id, token_or_username)
        if not success:
            return jsonify({"status": "error", "error": msg}), 400
        accounts = AuthService.get_connected_accounts(g.user_id)
        return jsonify({
            "status": "success",
            "message": msg,
            "connected_accounts": accounts,
            "github_user": gh_data
        })
    else:
        # Login or Signup via GitHub
        success, user, token, msg = AuthService.login_or_signup_with_github(token_or_username)
        if not success:
            return jsonify({"status": "error", "error": msg}), 400
        is_first = user.get("is_first_login", False) if isinstance(user, dict) else False
        needs_setup = user.get("needs_password_setup", True) if isinstance(user, dict) else True
        resp = make_response(jsonify({
            "status": "success",
            "message": msg,
            "token": token,
            "user": user,
            "is_first_login": is_first,
            "needs_password_setup": needs_setup
        }))
        resp.set_cookie("codepulse_token", token, httponly=False, samesite="Lax", max_age=86400*7)
        return resp

@auth_bp.route("/connect-google", methods=["POST"])
@optional_auth
def connect_google():
    """
    Connects a real Google account.
    If authenticated: links Google to current profile.
    If unauthenticated: logs in or signs up with Google email.
    """
    data = request.get_json() or {}
    email = data.get("email", "")
    full_name = data.get("full_name", "")

    if not email:
        return jsonify({"status": "error", "error": "Google email address is required."}), 400

    if g.user_id:
        success, msg, g_data = AuthService.connect_real_google(g.user_id, email, full_name)
        if not success:
            return jsonify({"status": "error", "error": msg}), 400
        accounts = AuthService.get_connected_accounts(g.user_id)
        return jsonify({
            "status": "success",
            "message": msg,
            "connected_accounts": accounts,
            "google_user": g_data
        })
    else:
        success, user, token, msg = AuthService.login_or_signup_with_google(email, full_name)
        if not success:
            return jsonify({"status": "error", "error": msg}), 400
        is_first = user.get("is_first_login", False) if isinstance(user, dict) else False
        needs_setup = user.get("needs_password_setup", True) if isinstance(user, dict) else True
        resp = make_response(jsonify({
            "status": "success",
            "message": msg,
            "token": token,
            "user": user,
            "is_first_login": is_first,
            "needs_password_setup": needs_setup
        }))
        resp.set_cookie("codepulse_token", token, httponly=False, samesite="Lax", max_age=86400*7)
        return resp

# --- GITHUB OAUTH ---
@auth_bp.route("/github", methods=["GET"])
def github_auth_init():
    """Initiates GitHub OAuth flow or opens GitHub connect helper."""
    client_id = os.getenv("GITHUB_CLIENT_ID", "").strip()
    redirect_uri = os.getenv("GITHUB_REDIRECT_URI", "http://localhost:5000/api/auth/github/callback")
    if not client_id:
        return redirect("/login?open=github_connect")

    scope = "read:user user:email repo"
    github_url = f"https://github.com/login/oauth/authorize?client_id={client_id}&redirect_uri={redirect_uri}&scope={scope}&state=codepulse_gh_oauth"
    return redirect(github_url)

@auth_bp.route("/github/callback", methods=["GET"])
def github_auth_callback():
    """Handles GitHub OAuth callback, retrieves user profile, creates session."""
    code = request.args.get("code")
    if not code:
        return redirect("/login?error=missing_code")

    client_id = os.getenv("GITHUB_CLIENT_ID", "")
    client_secret = os.getenv("GITHUB_CLIENT_SECRET", "")
    if not client_id or not client_secret:
        return redirect("/login?error=oauth_not_configured")

    try:
        # 1. Exchange code for access token
        token_resp = requests.post(
            "https://github.com/login/oauth/access_token",
            headers={"Accept": "application/json"},
            data={
                "client_id": client_id,
                "client_secret": client_secret,
                "code": code
            },
            timeout=10
        )
        token_data = token_resp.json()
        access_token = token_data.get("access_token")
        if not access_token:
            return redirect("/login?error=invalid_token")

        # 2. Get GitHub user profile
        user_resp = requests.get(
            "https://api.github.com/user",
            headers={"Authorization": f"Bearer {access_token}", "User-Agent": "CodePulse-AI"},
            timeout=10
        )
        gh_user = user_resp.json()

        # 3. Get primary verified email if private
        email = gh_user.get("email")
        if not email:
            emails_resp = requests.get(
                "https://api.github.com/user/emails",
                headers={"Authorization": f"Bearer {access_token}", "User-Agent": "CodePulse-AI"},
                timeout=10
            )
            for e in emails_resp.json():
                if e.get("primary") and e.get("verified"):
                    email = e.get("email")
                    break
        email = email or f"{gh_user.get('login')}@github.users.codepulse.local"

        user, token, is_new_user = AuthService.handle_oauth_login(
            provider="github",
            provider_user_id=str(gh_user.get("id")),
            email=email,
            full_name=gh_user.get("name") or gh_user.get("login"),
            avatar_url=gh_user.get("avatar_url") or "",
            username=gh_user.get("login") or "",
            access_token=access_token
        )

        target_url = "/dashboard?first_login=true" if is_new_user else "/dashboard"
        resp = make_response(redirect(target_url))
        resp.set_cookie("codepulse_token", token, httponly=False, samesite="Lax", max_age=86400*7)
        return resp

    except Exception as e:
        return redirect(f"/login?error={str(e)}")

# --- GOOGLE OAUTH ---
@auth_bp.route("/google", methods=["GET"])
def google_auth_init():
    """Initiates Google OAuth 2.0 flow."""
    client_id = os.getenv("GOOGLE_CLIENT_ID", "").strip()
    redirect_uri = os.getenv("GOOGLE_REDIRECT_URI", "http://localhost:5000/api/auth/google/callback")
    if not client_id:
        return redirect("/login?open=google_connect")

    scope = "openid email profile"
    google_url = f"https://accounts.google.com/o/oauth2/v2/auth?client_id={client_id}&redirect_uri={redirect_uri}&response_type=code&scope={scope}&state=codepulse_google_oauth"
    return redirect(google_url)

@auth_bp.route("/google/callback", methods=["GET"])
def google_auth_callback():
    """Handles Google OAuth callback."""
    code = request.args.get("code")
    if not code:
        return redirect("/login?error=missing_code")

    client_id = os.getenv("GOOGLE_CLIENT_ID", "")
    client_secret = os.getenv("GOOGLE_CLIENT_SECRET", "")
    redirect_uri = os.getenv("GOOGLE_REDIRECT_URI", "http://localhost:5000/api/auth/google/callback")

    try:
        # Exchange code for token
        token_resp = requests.post(
            "https://oauth2.googleapis.com/token",
            data={
                "client_id": client_id,
                "client_secret": client_secret,
                "code": code,
                "grant_type": "authorization_code",
                "redirect_uri": redirect_uri
            },
            timeout=10
        )
        token_data = token_resp.json()
        access_token = token_data.get("access_token")

        userinfo_resp = requests.get(
            "https://www.googleapis.com/oauth2/v3/userinfo",
            headers={"Authorization": f"Bearer {access_token}"},
            timeout=10
        )
        g_user = userinfo_resp.json()

        user, token, is_new_user = AuthService.handle_oauth_login(
            provider="google",
            provider_user_id=str(g_user.get("sub")),
            email=g_user.get("email"),
            full_name=g_user.get("name", "Google User"),
            avatar_url=g_user.get("picture", ""),
            username=g_user.get("email", "").split("@")[0],
            access_token=access_token
        )

        target_url = "/dashboard?first_login=true" if is_new_user else "/dashboard"
        resp = make_response(redirect(target_url))
        resp.set_cookie("codepulse_token", token, httponly=False, samesite="Lax", max_age=86400*7)
        return resp

    except Exception as e:
        return redirect(f"/login?error={str(e)}")
