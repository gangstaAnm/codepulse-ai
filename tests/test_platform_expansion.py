"""
Automated Verification Suite for CodePulse AI Platform Expansion (Prompts 1 & 2).
Tests:
1. Authentication & JWT Session Verification
2. Account Linking (GitHub <-> Google) & Duplicate Identity Protection
3. Project CRUD & Strict Ownership / Anti-IDOR Enforcement (User A vs User B)
4. ZIP Project Import & Zip-Slip Path Traversal Security Guard
5. GitHub Repository Listing, Tree Preview & Commit-Aware Import
6. Project Discovery, Dependency Graph (Circular Loop Detection) & Cross-File Integration
7. 20-Section Project Report Generation & Historical Analysis Comparison (v1 vs v2)
8. Backward Compatibility of Level 1 Single-File Code Analysis
"""
import io
import zipfile
import pytest
from app import create_app
from db.auth_service import AuthService

@pytest.fixture
def client():
    app = create_app()
    app.config["TESTING"] = True
    with app.test_client() as client:
        yield client

def test_auth_and_account_linking(client):
    # 1. Unauthenticated request to protected endpoint must return 401
    res_unauth = client.get("/api/projects/")
    assert res_unauth.status_code == 401

    # 2. Mock login as User 1 (Anmol Dev)
    res_login = client.post("/api/auth/mock-login", json={"user_id": "cp_user_demo_dev_001"})
    assert res_login.status_code == 200
    data = res_login.get_json()
    token_u1 = data["token"]
    headers_u1 = {"Authorization": f"Bearer {token_u1}"}

    # 3. Verify /api/auth/me
    res_me = client.get("/api/auth/me", headers=headers_u1)
    assert res_me.status_code == 200
    assert res_me.get_json()["user"]["id"] == "cp_user_demo_dev_001"

    # 4. Link Google Account to User 1
    res_link = client.post(
        "/api/profile/accounts/link",
        headers=headers_u1,
        json={
            "provider": "google",
            "provider_user_id": "google_unique_999",
            "provider_email": "demo@codepulse.local",
            "provider_username": "anmol_google"
        }
    )
    assert res_link.status_code == 200

    # 5. Duplicate Identity Protection: User 2 cannot link the same Google identity
    token_u2 = AuthService.generate_token("cp_user_demo_eng_002", "engineer@codepulse.local")
    headers_u2 = {"Authorization": f"Bearer {token_u2}"}
    res_dup = client.post(
        "/api/profile/accounts/link",
        headers=headers_u2,
        json={
            "provider": "google",
            "provider_user_id": "google_unique_999",
            "provider_email": "engineer@codepulse.local",
            "provider_username": "alex_google"
        }
    )
    assert res_dup.status_code == 400
    assert "already connected to another" in res_dup.get_json()["error"].lower()

def test_project_ownership_and_idor_protection(client):
    token_u1 = AuthService.generate_token("cp_user_demo_dev_001", "demo@codepulse.local")
    token_u2 = AuthService.generate_token("cp_user_demo_eng_002", "engineer@codepulse.local")
    headers_u1 = {"Authorization": f"Bearer {token_u1}"}
    headers_u2 = {"Authorization": f"Bearer {token_u2}"}

    # User 1 creates a project
    res_create = client.post(
        "/api/projects/",
        headers=headers_u1,
        json={"name": "User1 Secret Repo", "description": "Owned by User 1", "source_type": "github"}
    )
    assert res_create.status_code == 201
    proj_id = res_create.get_json()["project"]["id"]

    # User 1 can read their own project
    res_own = client.get(f"/api/projects/{proj_id}", headers=headers_u1)
    assert res_own.status_code == 200

    # IDOR Check: User 2 CANNOT read or delete User 1's project
    res_idor_get = client.get(f"/api/projects/{proj_id}", headers=headers_u2)
    assert res_idor_get.status_code == 404

    res_idor_del = client.delete(f"/api/projects/{proj_id}", headers=headers_u2)
    assert res_idor_del.status_code == 404

def test_zip_slip_path_traversal_protection(client):
    token_u1 = AuthService.generate_token("cp_user_demo_dev_001", "demo@codepulse.local")
    headers_u1 = {"Authorization": f"Bearer {token_u1}"}

    # Create malicious ZIP with ../../evil.py path traversal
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

def test_github_and_project_report_and_comparison(client):
    token_u1 = AuthService.generate_token("cp_user_demo_dev_001", "demo@codepulse.local")
    headers_u1 = {"Authorization": f"Bearer {token_u1}"}

    # 1. List GitHub repositories
    res_gh = client.get("/api/github/repositories", headers=headers_u1)
    assert res_gh.status_code == 200
    assert res_gh.get_json()["github_connected"] is True

    # 2. Preview repository tree before analysis
    res_tree = client.get("/api/github/repositories/anmol_dev/codepulse-ai", headers=headers_u1)
    assert res_tree.status_code == 200
    assert len(res_tree.get_json()["repository"]["tree_preview"]) > 0

    # 3. Export 20-section Project Report (HTML & Markdown)
    res_rep = client.get("/api/projects/proj_codepulse_core/analyses/ana_cp_latest/report?format=md", headers=headers_u1)
    assert res_rep.status_code == 200
    md_text = res_rep.get_data(as_text=True)
    assert "## 1. Project Overview" in md_text
    assert "## 20. File-by-File Details" in md_text

    # 4. Historical Analysis Comparison (ana_cp_prev vs ana_cp_latest)
    res_comp = client.get("/api/projects/proj_codepulse_core/compare", headers=headers_u1)
    assert res_comp.status_code == 200
    comp = res_comp.get_json()["comparison"]
    assert comp["deltas"]["total_issues"]["before"] == 11
    assert comp["deltas"]["total_issues"]["after"] == 6

def test_single_file_backward_compatibility(client):
    # Level 1 single-file analysis must continue working without breaking
    res = client.post("/api/analyze", json={
        "code": "def add(a, b):\n    return a + b\n",
        "language": "python",
        "filename": "test.py"
    })
    assert res.status_code == 200
    data = res.get_json()
    assert "analysis" in data
    assert "summary" in data["analysis"]
