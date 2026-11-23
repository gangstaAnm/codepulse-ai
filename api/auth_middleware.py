"""
Authentication & Authorization Middleware for CodePulse AI.
Verifies Supabase JWT session tokens and enforces strict ownership.
"""
from functools import wraps
from flask import request, jsonify, g
from db.auth_service import AuthService

def require_auth(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        token = None
        # 1. Check Authorization header: Bearer <token>
        auth_header = request.headers.get("Authorization", "")
        if auth_header.startswith("Bearer "):
            token = auth_header.split(" ", 1)[1].strip()

        # 2. Check Cookie
        if not token:
            token = request.cookies.get("codepulse_token", "")

        # 3. Check Query parameter for direct downloads/exports
        if not token:
            token = request.args.get("token", "")

        if not token:
            return jsonify({
                "status": "error",
                "error": "Authentication required",
                "message": "Missing authentication token. Please log in to access this resource."
            }), 401

        payload = AuthService.verify_token(token)
        if not payload:
            return jsonify({
                "status": "error",
                "error": "Invalid or expired token",
                "message": "Session has expired or token signature is invalid. Please log in again."
            }), 401

        user_id = payload.get("sub")
        user = AuthService.get_user_by_id(user_id)
        if not user:
            return jsonify({
                "status": "error",
                "error": "User not found",
                "message": "Authenticated user profile does not exist in the database."
            }), 401

        g.user = user
        g.user_id = user["id"]
        return f(*args, **kwargs)
    return decorated_function

def optional_auth(f):
    """Allows unauthenticated access (guest mode) while recognizing logged-in users."""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        token = None
        auth_header = request.headers.get("Authorization", "")
        if auth_header.startswith("Bearer "):
            token = auth_header.split(" ", 1)[1].strip()
        if not token:
            token = request.cookies.get("codepulse_token", "")
        if not token:
            token = request.args.get("token", "")

        g.user = None
        g.user_id = None
        if token:
            payload = AuthService.verify_token(token)
            if payload:
                user = AuthService.get_user_by_id(payload.get("sub"))
                if user:
                    g.user = user
                    g.user_id = user["id"]
        return f(*args, **kwargs)
    return decorated_function
