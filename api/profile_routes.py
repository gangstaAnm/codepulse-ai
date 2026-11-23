"""
Profile API Blueprint for CodePulse AI.
Manages user profiles, connected accounts, and secure identity linking/unlinking.
"""
from flask import Blueprint, request, jsonify, g
from db.auth_service import AuthService
from db.project_service import ProjectService
from api.auth_middleware import require_auth

profile_bp = Blueprint("profile_bp", __name__)

@profile_bp.route("/", methods=["GET"])
@profile_bp.route("/accounts", methods=["GET"])
@require_auth
def get_profile():
    """Returns complete user profile and connection metadata."""
    accounts = AuthService.get_connected_accounts(g.user_id)
    stats = ProjectService.get_dashboard_stats(g.user_id)
    pwd_status = AuthService.get_password_status(g.user_id)
    return jsonify({
        "status": "success",
        "profile": g.user,
        "connected_accounts": accounts,
        "stats": stats,
        "password_status": pwd_status
    })

@profile_bp.route("/", methods=["PUT"])
@require_auth
def update_profile():
    """Updates user full name or avatar URL."""
    data = request.get_json() or {}
    updated = AuthService.update_profile(
        user_id=g.user_id,
        full_name=data.get("full_name"),
        avatar_url=data.get("avatar_url")
    )
    if not updated:
        return jsonify({"status": "error", "error": "Could not update profile"}), 400
    return jsonify({
        "status": "success",
        "message": "Profile updated successfully",
        "profile": updated
    })

@profile_bp.route("/accounts/link", methods=["POST"])
@require_auth
def link_account():
    """
    Explicitly links a second provider to current authenticated user.
    Prevents duplicate provider identities attached to multiple accounts.
    """
    data = request.get_json() or {}
    provider = data.get("provider")
    provider_user_id = data.get("provider_user_id")
    provider_email = data.get("provider_email", "")
    provider_username = data.get("provider_username", "")
    avatar_url = data.get("avatar_url", "")
    access_token = data.get("access_token", "")

    if not provider or not provider_user_id:
        return jsonify({"status": "error", "error": "Missing provider or provider_user_id"}), 400

    success, msg = AuthService.link_account(
        current_user_id=g.user_id,
        provider=provider,
        provider_user_id=provider_user_id,
        provider_email=provider_email,
        provider_username=provider_username,
        avatar_url=avatar_url,
        access_token=access_token
    )

    if not success:
        return jsonify({"status": "error", "error": msg}), 400

    accounts = AuthService.get_connected_accounts(g.user_id)
    return jsonify({
        "status": "success",
        "message": msg,
        "connected_accounts": accounts
    })

@profile_bp.route("/accounts/unlink", methods=["POST"])
@require_auth
def unlink_account():
    """Unlinks a connected account, verifying at least one provider remains."""
    data = request.get_json() or {}
    provider = data.get("provider")
    if not provider:
        return jsonify({"status": "error", "error": "Missing provider parameter"}), 400

    success, msg = AuthService.unlink_account(g.user_id, provider)
    if not success:
        return jsonify({"status": "error", "error": msg}), 400

    accounts = AuthService.get_connected_accounts(g.user_id)
    return jsonify({
        "status": "success",
        "message": msg,
        "connected_accounts": accounts
    })

@profile_bp.route("/accounts/connect-github", methods=["POST"])
@require_auth
def connect_github_direct():
    """Connects a real GitHub account using Personal Access Token or username."""
    data = request.get_json() or {}
    token_or_username = data.get("token") or data.get("username") or data.get("pat_or_username") or ""
    if not token_or_username:
        return jsonify({"status": "error", "error": "GitHub Personal Access Token or Username is required."}), 400

    success, msg, gh_data = AuthService.connect_real_github(g.user_id, token_or_username)
    if not success:
        return jsonify({"status": "error", "error": msg}), 400

    accounts = AuthService.get_connected_accounts(g.user_id)
    user = AuthService.get_user_by_id(g.user_id)
    return jsonify({
        "status": "success",
        "message": msg,
        "connected_accounts": accounts,
        "github_user": gh_data,
        "user": user
    })

@profile_bp.route("/accounts/connect-google", methods=["POST"])
@require_auth
def connect_google_direct():
    """Connects a real Google account using email and full name."""
    data = request.get_json() or {}
    email = data.get("email", "")
    full_name = data.get("full_name", "")
    if not email:
        return jsonify({"status": "error", "error": "Google email address is required."}), 400

    success, msg, g_data = AuthService.connect_real_google(g.user_id, email, full_name)
    if not success:
        return jsonify({"status": "error", "error": msg}), 400

    accounts = AuthService.get_connected_accounts(g.user_id)
    user = AuthService.get_user_by_id(g.user_id)
    return jsonify({
        "status": "success",
        "message": msg,
        "connected_accounts": accounts,
        "google_user": g_data,
        "user": user
    })

@profile_bp.route("/delete", methods=["DELETE", "POST"])
@require_auth
def delete_account():
    """
    Permanently deletes user account and all associated projects, analyses,
    credentials, and connected OAuth accounts (GitHub, Google, etc.).
    """
    user_id = g.user_id
    success, msg = AuthService.delete_user(user_id)
    if not success:
        return jsonify({"status": "error", "error": msg}), 400

    from flask import make_response
    resp = make_response(jsonify({
        "status": "success",
        "message": msg
    }))
    resp.delete_cookie("codepulse_token")
    return resp, 200


