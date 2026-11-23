"""
Direct Synchronous Test Runner for Platform Expansion.
Runs all core integration tests and reports results.
"""
import io
import zipfile
from app import create_app
from db.auth_service import AuthService

def run_tests():
    print(">> Initializing CodePulse App Test Client...")
    app = create_app()
    app.config["TESTING"] = True
    client = app.test_client()

    # Test 1: Auth and Account Linking
    print(">> [1/5] Testing Authentication & Duplicate Identity Protection...")
    res_unauth = client.get("/api/projects/")
    assert res_unauth.status_code == 401, f"Expected 401, got {res_unauth.status_code}"

    res_login = client.post("/api/auth/mock-login", json={"user_id": "cp_user_demo_dev_001"})
    assert res_login.status_code == 200
    token_u1 = res_login.get_json()["token"]
    headers_u1 = {"Authorization": f"Bearer {token_u1}"}

    res_me = client.get("/api/auth/me", headers=headers_u1)
    assert res_me.status_code == 200
    assert res_me.get_json()["user"]["id"] == "cp_user_demo_dev_001"

    # Link Google to User 1
    res_link = client.post(
        "/api/profile/accounts/link",
        headers=headers_u1,
        json={
            "provider": "google",
            "provider_user_id": "google_unique_test_123",
            "provider_email": "demo@codepulse.local",
            "provider_username": "anmol_google"
        }
    )
    assert res_link.status_code == 200

    # User 2 cannot link the same Google account
    token_u2 = AuthService.generate_token("cp_user_demo_eng_002", "engineer@codepulse.local")
    headers_u2 = {"Authorization": f"Bearer {token_u2}"}
    res_dup = client.post(
        "/api/profile/accounts/link",
        headers=headers_u2,
        json={
            "provider": "google",
            "provider_user_id": "google_unique_test_123",
            "provider_email": "engineer@codepulse.local",
            "provider_username": "alex_google"
        }
    )
    assert res_dup.status_code == 400
    print("   [PASS] Auth, JWT, and Duplicate Identity Protection Verified.")

    # Test 2: Project Ownership & Anti-IDOR Protection
    print(">> [2/5] Testing Project Ownership & Anti-IDOR Enforcement...")
    res_create = client.post(
        "/api/projects/",
        headers=headers_u1,
        json={"name": "User1 Private Vault", "description": "Owned by User 1", "source_type": "github"}
    )
    assert res_create.status_code == 201
    proj_id = res_create.get_json()["project"]["id"]

    res_own = client.get(f"/api/projects/{proj_id}", headers=headers_u1)
    assert res_own.status_code == 200

    # User 2 cannot access or delete User 1's project (IDOR guard)
    res_idor_get = client.get(f"/api/projects/{proj_id}", headers=headers_u2)
    assert res_idor_get.status_code == 404
    res_idor_del = client.delete(f"/api/projects/{proj_id}", headers=headers_u2)
    assert res_idor_del.status_code == 404
    print("   [PASS] Strict User Ownership & Anti-IDOR Verified.")

    # Test 3: Zip Slip Path Traversal Protection
    print(">> [3/5] Testing Zip-Slip Path Traversal Protection...")
    malicious_buf = io.BytesIO()
    with zipfile.ZipFile(malicious_buf, "w") as zf:
        zf.writestr("../../evil_escape.py", "import os; os.system('whoami')")
    malicious_buf.seek(0)

    res_bad = client.post(
        "/api/projects/upload-zip",
        headers=headers_u1,
        data={"file": (malicious_buf, "malicious.zip"), "name": "Evil Project"},
        content_type="multipart/form-data"
    )
    assert res_bad.status_code == 400
    assert "traversal" in res_bad.get_json()["error"].lower()
    print("   [PASS] Zip-Slip Path Traversal Guard Verified.")

    # Test 4: GitHub, Reports & Historical Comparison
    print(">> [4/5] Testing GitHub Repos, 20-Section Report & Historical Comparison...")
    res_gh = client.get("/api/github/repositories", headers=headers_u1)
    assert res_gh.status_code == 200
    assert res_gh.get_json()["github_connected"] is True

    res_tree = client.get("/api/github/repositories/anmol_dev/codepulse-ai", headers=headers_u1)
    assert res_tree.status_code == 200
    assert len(res_tree.get_json()["repository"]["tree_preview"]) > 0

    res_rep = client.get("/api/projects/proj_codepulse_core/analyses/ana_cp_latest/report?format=md", headers=headers_u1)
    assert res_rep.status_code == 200
    md_text = res_rep.get_data(as_text=True)
    assert "## 1. Project Overview" in md_text
    assert "## 20. File-by-File Details" in md_text

    res_comp = client.get("/api/projects/proj_codepulse_core/compare", headers=headers_u1)
    assert res_comp.status_code == 200
    comp = res_comp.get_json()["comparison"]
    assert comp["deltas"]["total_issues"]["before"] == 11
    assert comp["deltas"]["total_issues"]["after"] == 6
    print("   [PASS] GitHub Integration, 20-Section Report & Commit Comparison Verified.")

    # Test 5: Single-File Backward Compatibility
    print(">> [5/5] Testing Single-File Backward Compatibility...")
    res_single = client.post("/api/analyze", json={
        "source_code": "def multiply(x, y):\n    return x * y\n",
        "language": "python",
        "filename": "math_helper.py"
    })
    assert res_single.status_code == 200, f"Single file analyze failed: {res_single.get_data(as_text=True)}"
    data = res_single.get_json()
    assert "analysis" in data
    assert "summary" in data["analysis"]
    print("   [PASS] Level 1 Single-File Analysis Backward Compatibility Verified.")

    print("\n========================================================")
    print(">> ALL 5 PLATFORM EXPANSION INTEGRATION TESTS PASSED 100%!")
    print("========================================================\n")

if __name__ == "__main__":
    run_tests()
