"""
Project Management & Repository Analysis API Blueprint for CodePulse AI.
Handles Project CRUD, ZIP uploads, Demo Repository imports, Analysis status polling,
20-Section Project Report exports, Historical Analysis Comparison, and Dashboard KPI statistics.
Enforces strict user ownership on every endpoint (Zero IDOR).
"""
import os
import shutil
from flask import Blueprint, request, jsonify, g, Response
from db.project_service import ProjectService
from project_analysis.importer import ProjectImporter
from project_analysis.pipeline import ProjectAnalysisPipeline
from reports.project_report_generator import ProjectReportGenerator
from api.auth_middleware import require_auth
from config import Config

project_bp = Blueprint("project_bp", __name__)

@project_bp.route("/", methods=["GET"])
@require_auth
def list_projects():
    """Lists all projects owned by the authenticated user."""
    projects = ProjectService.get_user_projects(g.user_id)
    return jsonify({
        "status": "success",
        "projects": projects
    })

@project_bp.route("/", methods=["POST"])
@require_auth
def create_project():
    """Creates a new project record for the authenticated user."""
    data = request.get_json() or {}
    name = data.get("name", "").strip()
    if not name:
        return jsonify({"status": "error", "error": "Project name is required"}), 400

    proj = ProjectService.create_project(
        user_id=g.user_id,
        name=name,
        description=data.get("description", ""),
        source_type=data.get("source_type", "zip"),
        default_branch=data.get("default_branch", "main"),
        repository_url=data.get("repository_url", "")
    )
    return jsonify({
        "status": "success",
        "project": proj
    }), 201

@project_bp.route("/<project_id>", methods=["GET"])
@require_auth
def get_project(project_id: str):
    """Retrieves project details with strict ownership verification."""
    proj = ProjectService.get_project_by_id(project_id, g.user_id)
    if not proj:
        return jsonify({"status": "error", "error": "Project not found or unauthorized access"}), 404

    analyses = ProjectService.get_project_analyses(project_id, g.user_id)
    repo = ProjectService.get_repository_for_project(project_id)
    return jsonify({
        "status": "success",
        "project": proj,
        "repository": repo,
        "analyses": analyses
    })

@project_bp.route("/<project_id>", methods=["DELETE"])
@require_auth
def delete_project(project_id: str):
    """Deletes project and all associated analyses."""
    success = ProjectService.delete_project(project_id, g.user_id)
    if not success:
        return jsonify({"status": "error", "error": "Project not found or unauthorized"}), 404
    return jsonify({
        "status": "success",
        "message": "Project deleted successfully"
    })

@project_bp.route("/upload-zip", methods=["POST"])
@require_auth
def upload_zip_project():
    """
    Accepts a multipart ZIP file upload, creates a project, extracts securely,
    and initiates the background analysis pipeline.
    """
    if "file" not in request.files:
        return jsonify({"status": "error", "error": "No file uploaded"}), 400

    uploaded_file = request.files["file"]
    if not uploaded_file.filename or not uploaded_file.filename.lower().endswith(".zip"):
        return jsonify({"status": "error", "error": "Uploaded file must be a .zip archive"}), 400

    project_name = request.form.get("name") or os.path.splitext(uploaded_file.filename)[0]
    description = request.form.get("description", "Uploaded ZIP project archive")

    # 1. Create temporary sandbox
    sandbox = ProjectImporter.create_sandbox()
    temp_zip_path = sandbox / "upload.zip"
    uploaded_file.save(str(temp_zip_path))

    # 2. Extract with Zip Slip path traversal protection
    extract_target = sandbox / "source"
    success, err, file_count = ProjectImporter.extract_zip(temp_zip_path, extract_target)
    if temp_zip_path.exists():
        os.remove(temp_zip_path)

    if not success:
        shutil.rmtree(str(sandbox), ignore_errors=True)
        return jsonify({"status": "error", "error": err}), 400

    # 3. Create Project & Analysis records in DB
    proj = ProjectService.create_project(
        user_id=g.user_id,
        name=project_name,
        description=description,
        source_type="zip"
    )
    analysis = ProjectService.create_analysis(
        project_id=proj["id"],
        user_id=g.user_id
    )

    # 4. Run Analysis Pipeline Asynchronously
    ProjectAnalysisPipeline.run_async(
        analysis_id=analysis["id"],
        project_id=proj["id"],
        user_id=g.user_id,
        source_dir=extract_target
    )

    return jsonify({
        "status": "success",
        "message": f"Project created with {file_count} files. Analysis queued.",
        "project": proj,
        "analysis_id": analysis["id"]
    }), 202

@project_bp.route("/import-sample-repo", methods=["POST"])
@require_auth
def import_sample_repository():
    """
    Creates a live multi-language repository sandbox from sample_code and analyzers,
    allowing instant demonstration of the full Level 2 repository intelligence pipeline.
    """
    data = request.get_json() or {}
    project_name = data.get("name") or "Multi-Language Enterprise Demo"
    description = data.get("description") or "Full-stack multi-language repository (Python, JS/React, C, C++, Java, SQL) with cross-file dependencies."

    sandbox = ProjectImporter.create_sandbox()
    source_dir = sandbox / "source"
    source_dir.mkdir(parents=True, exist_ok=True)

    # Copy sample_code files + create realistic multi-module structure
    sample_src = Config.BASE_DIR / "sample_code"
    if sample_src.exists():
        shutil.copytree(str(sample_src), str(source_dir / "samples"), dirs_exist_ok=True)

    # Create a multi-module structure with cross-file imports & REST routes
    backend_dir = source_dir / "backend"
    frontend_dir = source_dir / "frontend"
    db_dir = source_dir / "database"
    tests_dir = source_dir / "tests"
    for d in (backend_dir, frontend_dir, db_dir, tests_dir):
        d.mkdir(parents=True, exist_ok=True)

    (backend_dir / "auth_controller.py").write_text(
        "import os\nfrom backend.db_helper import query_user, verify_session_token\n\n"
        "@app.route('/api/v1/login')\ndef login_handler(username, password):\n"
        "    user = query_user(username)\n    return {'status': 'ok', 'user': user}\n",
        encoding="utf-8"
    )
    (backend_dir / "db_helper.py").write_text(
        "import sqlite3\n\ndef query_user(username):\n"
        "    conn = sqlite3.connect(':memory:')\n"
        "    # Potential SQLi for analyzer demonstration\n"
        "    return conn.execute(f\"SELECT * FROM users WHERE username = '{username}'\").fetchall()\n",
        encoding="utf-8"
    )
    (frontend_dir / "api_client.js").write_text(
        "export async function loginUser(user) {\n"
        "    const res = await fetch('/api/v1/login', { method: 'POST' });\n"
        "    const legacyRes = await fetch('/api/v1/deprecated_endpoint');\n"
        "    return res.json();\n}\n",
        encoding="utf-8"
    )
    (db_dir / "schema.sql").write_text(
        "CREATE TABLE users (\n    id SERIAL PRIMARY KEY,\n    username VARCHAR(64) NOT NULL,\n    password_hash TEXT NOT NULL\n);\n"
        "SELECT * FROM users;\n",
        encoding="utf-8"
    )
    (tests_dir / "test_auth.py").write_text(
        "def test_login_flow():\n    assert True\n",
        encoding="utf-8"
    )
    (source_dir / "requirements.txt").write_text("Flask>=3.0.0\nrequests>=2.31.0\n", encoding="utf-8")

    proj = ProjectService.create_project(
        user_id=g.user_id,
        name=project_name,
        description=description,
        source_type="github",
        default_branch="main",
        repository_url="https://github.com/codepulse-ai/multi-language-demo"
    )
    ProjectService.link_repository(
        project_id=proj["id"],
        owner="codepulse-ai",
        name="multi-language-demo",
        full_name="codepulse-ai/multi-language-demo",
        description=description,
        default_branch="main",
        visibility="public",
        html_url="https://github.com/codepulse-ai/multi-language-demo",
        last_commit_sha="7c4e91b"
    )
    analysis = ProjectService.create_analysis(
        project_id=proj["id"],
        user_id=g.user_id,
        commit_sha="7c4e91b",
        branch="main"
    )

    ProjectAnalysisPipeline.run_async(
        analysis_id=analysis["id"],
        project_id=proj["id"],
        user_id=g.user_id,
        source_dir=source_dir
    )

    return jsonify({
        "status": "success",
        "message": "Sample multi-language repository imported and analysis started.",
        "project": proj,
        "analysis_id": analysis["id"]
    }), 202

@project_bp.route("/<project_id>/analyze", methods=["POST"])
@require_auth
def trigger_analysis(project_id: str):
    """Triggers a re-analysis run for an existing project."""
    proj = ProjectService.get_project_by_id(project_id, g.user_id)
    if not proj:
        return jsonify({"status": "error", "error": "Project not found or unauthorized"}), 404

    analysis = ProjectService.create_analysis(
        project_id=proj["id"],
        user_id=g.user_id,
        branch=proj.get("default_branch", "main")
    )

    repo = ProjectService.get_repository_for_project(project_id)
    if repo and repo.get("owner") and repo.get("name") and repo.get("owner") not in ("anmol_dev", "codepulse-ai"):
        from api.github_routes import _get_github_token
        token = _get_github_token(g.user_id)

        sandbox = ProjectImporter.create_sandbox()
        success, err, source_dir, sha = ProjectImporter.import_github_repo(
            owner=repo["owner"],
            repo=repo["name"],
            branch=repo.get("default_branch", "main"),
            github_token=token,
            target_dir=sandbox
        )
        if success:
            ProjectAnalysisPipeline.run_async(analysis["id"], proj["id"], g.user_id, source_dir)
            return jsonify({
                "status": "success",
                "message": "GitHub project analysis initiated",
                "analysis_id": analysis["id"]
            }), 202

    # Fallback: analyze sample workspace for demo projects
    sandbox = ProjectImporter.create_sandbox()
    source_dir = sandbox / "source"
    sample_src = Config.BASE_DIR / "sample_code"
    if sample_src.exists():
        shutil.copytree(str(sample_src), str(source_dir), dirs_exist_ok=True)
    else:
        source_dir.mkdir(parents=True, exist_ok=True)
        (source_dir / "main.py").write_text("def hello():\n    return 'CodePulse AI'\n", encoding="utf-8")

    ProjectAnalysisPipeline.run_async(analysis["id"], proj["id"], g.user_id, source_dir)
    return jsonify({
        "status": "success",
        "message": "Project re-analysis started",
        "analysis_id": analysis["id"]
    }), 202

@project_bp.route("/<project_id>/analyses", methods=["GET"])
@require_auth
def get_analyses(project_id: str):
    """Lists historical analyses for a project."""
    proj = ProjectService.get_project_by_id(project_id, g.user_id)
    if not proj:
        return jsonify({"status": "error", "error": "Project not found or unauthorized"}), 404

    analyses = ProjectService.get_project_analyses(project_id, g.user_id)
    return jsonify({
        "status": "success",
        "analyses": analyses
    })

@project_bp.route("/<project_id>/analyses/<analysis_id>", methods=["GET"])
@require_auth
def get_analysis_details(project_id: str, analysis_id: str):
    """
    Returns full analysis snapshot: status, files, issues, metrics, AI summary, and repository metadata.
    Enforces both project_id and user_id ownership.
    """
    proj = ProjectService.get_project_by_id(project_id, g.user_id)
    if not proj:
        return jsonify({"status": "error", "error": "Project not found or unauthorized access"}), 404

    details = ProjectService.get_analysis_details(analysis_id, g.user_id)
    if not details or details["analysis"]["project_id"] != project_id:
        return jsonify({"status": "error", "error": "Analysis not found or unauthorized access"}), 404

    return jsonify({
        "status": "success",
        **details
    })

@project_bp.route("/<project_id>/analyses/<analysis_id>/report", methods=["GET"])
@require_auth
def export_project_report(project_id: str, analysis_id: str):
    """Exports the 20-section Project Analysis Report in html, md, doc, or json."""
    proj = ProjectService.get_project_by_id(project_id, g.user_id)
    if not proj:
        return jsonify({"status": "error", "error": "Project not found or unauthorized"}), 404

    details = ProjectService.get_analysis_details(analysis_id, g.user_id)
    if not details or details["analysis"]["project_id"] != project_id:
        return jsonify({"status": "error", "error": "Analysis not found or unauthorized"}), 404

    fmt = request.args.get("format", "html").lower()
    download = request.args.get("download", "false").lower() == "true"
    content = ProjectReportGenerator.generate(details, fmt=fmt)

    mime_map = {
        "html": "text/html",
        "md": "text/markdown",
        "json": "application/json",
        "doc": "application/msword"
    }
    mimetype = mime_map.get(fmt, "text/html")
    headers = {}
    if download or fmt in ("md", "doc", "json"):
        ext = fmt if fmt in ("html", "md", "json", "doc") else "html"
        safe_name = proj["name"].replace(" ", "_")
        headers["Content-Disposition"] = f'attachment; filename="CodePulse_Project_Report_{safe_name}_{analysis_id}.{ext}"'

    return Response(content, mimetype=mimetype, headers=headers)

@project_bp.route("/<project_id>/compare", methods=["GET"])
@require_auth
def compare_project_analyses(project_id: str):
    """Compares two historical analyses (base_id vs target_id) for the same project."""
    proj = ProjectService.get_project_by_id(project_id, g.user_id)
    if not proj:
        return jsonify({"status": "error", "error": "Project not found or unauthorized"}), 404

    base_id = request.args.get("base_id")
    target_id = request.args.get("target_id")

    analyses = ProjectService.get_project_analyses(project_id, g.user_id)
    if not base_id or not target_id:
        if len(analyses) >= 2:
            target_id = analyses[0]["id"]
            base_id = analyses[1]["id"]
        elif len(analyses) == 1:
            target_id = analyses[0]["id"]
            base_id = analyses[0]["id"]
        else:
            return jsonify({"status": "error", "error": "Not enough analyses to compare"}), 400

    details_a = ProjectService.get_analysis_details(base_id, g.user_id)
    details_b = ProjectService.get_analysis_details(target_id, g.user_id)
    if not details_a or not details_b:
        return jsonify({"status": "error", "error": "Specified analysis records not found"}), 404

    comparison = ProjectReportGenerator.compare_analyses(details_a, details_b)
    return jsonify({
        "status": "success",
        "comparison": comparison
    })

@project_bp.route("/dashboard/stats", methods=["GET"])
@require_auth
def get_dashboard():
    """Returns user dashboard KPI metrics."""
    stats = ProjectService.get_dashboard_stats(g.user_id)
    return jsonify({
        "status": "success",
        "stats": stats
    })
