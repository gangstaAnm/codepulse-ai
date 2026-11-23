"""
Project & Repository Persistence Service for CodePulse AI.
Manages Projects, Repositories, Analyses, Analysis Files, Issues, AI Results, Metrics, and Reports.
Enforces strict user ownership and IDOR validation.
"""
import uuid
import json
import time
from typing import Dict, Any, List, Optional
from db.database import db

class ProjectService:
    # --- PROJECTS CRUD ---
    @classmethod
    def create_project(
        cls,
        user_id: str,
        name: str,
        description: str = "",
        source_type: str = "zip",
        default_branch: str = "main",
        repository_url: str = ""
    ) -> Dict[str, Any]:
        project_id = f"proj_{uuid.uuid4().hex[:10]}"
        now = time.strftime("%Y-%m-%d %H:%M:%S")
        record = {
            "id": project_id,
            "user_id": user_id,
            "name": name,
            "description": description,
            "source_type": source_type,
            "default_branch": default_branch,
            "repository_url": repository_url,
            "created_at": now,
            "updated_at": now,
            "last_analyzed_at": None
        }
        db.insert_or_update("projects", record, conflict_key="id")
        return record

    @classmethod
    def get_user_projects(cls, user_id: str) -> List[Dict[str, Any]]:
        query = """
        SELECT p.*,
               COALESCE(r.full_name, p.name) as display_name,
               COALESCE(r.visibility, 'private') as visibility,
               (SELECT COUNT(*) FROM analyses a WHERE a.project_id = p.id) as analysis_count,
               (SELECT quality_score FROM analyses a WHERE a.project_id = p.id ORDER BY a.created_at DESC LIMIT 1) as latest_quality_score,
               (SELECT status FROM analyses a WHERE a.project_id = p.id ORDER BY a.created_at DESC LIMIT 1) as latest_status
        FROM projects p
        LEFT JOIN repositories r ON r.project_id = p.id
        WHERE p.user_id = ?
        ORDER BY p.updated_at DESC
        """
        return db.fetchall(query, (user_id,))

    @classmethod
    def get_project_by_id(cls, project_id: str, user_id: str) -> Optional[Dict[str, Any]]:
        """Strict ownership verification: returns project only if owned by user_id."""
        query = "SELECT * FROM projects WHERE id = ? AND user_id = ?"
        return db.fetchone(query, (project_id, user_id))

    @classmethod
    def delete_project(cls, project_id: str, user_id: str) -> bool:
        """Strict ownership check before deletion."""
        project = cls.get_project_by_id(project_id, user_id)
        if not project:
            return False
        db.execute("DELETE FROM projects WHERE id = ? AND user_id = ?", (project_id, user_id))
        return True

    # --- REPOSITORY METADATA ---
    @classmethod
    def link_repository(
        cls,
        project_id: str,
        owner: str,
        name: str,
        full_name: str,
        description: str = "",
        default_branch: str = "main",
        visibility: str = "public",
        html_url: str = "",
        external_repo_id: str = "",
        last_commit_sha: str = ""
    ) -> Dict[str, Any]:
        repo_id = f"repo_{uuid.uuid4().hex[:10]}"
        now = time.strftime("%Y-%m-%d %H:%M:%S")
        record = {
            "id": repo_id,
            "project_id": project_id,
            "provider": "github",
            "external_repository_id": str(external_repo_id),
            "owner": owner,
            "name": name,
            "full_name": full_name,
            "description": description,
            "default_branch": default_branch,
            "visibility": visibility,
            "html_url": html_url,
            "last_imported_commit_sha": last_commit_sha,
            "created_at": now,
            "updated_at": now
        }
        db.insert_or_update("repositories", record, conflict_key="id")
        return record

    @classmethod
    def get_repository_for_project(cls, project_id: str) -> Optional[Dict[str, Any]]:
        return db.fetchone("SELECT * FROM repositories WHERE project_id = ?", (project_id,))

    # --- ANALYSES & STATUS TRACKING ---
    @classmethod
    def create_analysis(
        cls,
        project_id: str,
        user_id: str,
        commit_sha: Optional[str] = None,
        branch: Optional[str] = None
    ) -> Dict[str, Any]:
        analysis_id = f"ana_{uuid.uuid4().hex[:10]}"
        now = time.strftime("%Y-%m-%d %H:%M:%S")
        record = {
            "id": analysis_id,
            "project_id": project_id,
            "user_id": user_id,
            "status": "queued",
            "commit_sha": commit_sha or f"sha_{uuid.uuid4().hex[:7]}",
            "branch": branch or "main",
            "total_files": 0,
            "total_issues": 0,
            "quality_score": None,
            "maintainability_score": None,
            "security_score": None,
            "cyclomatic_complexity": None,
            "error_message": None,
            "started_at": now,
            "completed_at": None,
            "created_at": now
        }
        db.insert_or_update("analyses", record, conflict_key="id")
        return record

    @classmethod
    def update_analysis_status(
        cls,
        analysis_id: str,
        status: str,
        error_message: Optional[str] = None,
        total_files: Optional[int] = None,
        total_issues: Optional[int] = None,
        quality_score: Optional[float] = None,
        maintainability_score: Optional[float] = None,
        security_score: Optional[float] = None,
        cyclomatic_complexity: Optional[float] = None
    ):
        now = time.strftime("%Y-%m-%d %H:%M:%S")
        analysis = db.fetchone("SELECT * FROM analyses WHERE id = ?", (analysis_id,))
        if not analysis:
            return
        analysis["status"] = status
        if error_message is not None:
            analysis["error_message"] = error_message
        if total_files is not None:
            analysis["total_files"] = total_files
        if total_issues is not None:
            analysis["total_issues"] = total_issues
        if quality_score is not None:
            analysis["quality_score"] = quality_score
        if maintainability_score is not None:
            analysis["maintainability_score"] = maintainability_score
        if security_score is not None:
            analysis["security_score"] = security_score
        if cyclomatic_complexity is not None:
            analysis["cyclomatic_complexity"] = cyclomatic_complexity
        if status in ("completed", "failed", "cancelled"):
            analysis["completed_at"] = now
            # Also update parent project's last_analyzed_at
            db.execute("UPDATE projects SET last_analyzed_at = ?, updated_at = ? WHERE id = ?", (now, now, analysis["project_id"]))

        db.insert_or_update("analyses", analysis, conflict_key="id")

    @classmethod
    def get_analysis_by_id(cls, analysis_id: str, user_id: str) -> Optional[Dict[str, Any]]:
        """Strict ownership check."""
        query = "SELECT * FROM analyses WHERE id = ? AND user_id = ?"
        return db.fetchone(query, (analysis_id, user_id))

    @classmethod
    def get_project_analyses(cls, project_id: str, user_id: str) -> List[Dict[str, Any]]:
        query = """
        SELECT a.* FROM analyses a
        JOIN projects p ON p.id = a.project_id
        WHERE a.project_id = ? AND p.user_id = ?
        ORDER BY a.created_at DESC
        """
        return db.fetchall(query, (project_id, user_id))

    # --- ANALYSIS FILES, ISSUES, AI RESULTS & METRICS ---
    @classmethod
    def save_analysis_file(
        cls,
        analysis_id: str,
        file_path: str,
        language: str,
        file_size: int,
        lines_of_code: int,
        cyclomatic_complexity: float = 1.0,
        maintainability_index: float = 100.0,
        issue_count: int = 0,
        status: str = "analyzed"
    ) -> str:
        file_id = f"file_{uuid.uuid4().hex[:10]}"
        record = {
            "id": file_id,
            "analysis_id": analysis_id,
            "file_path": file_path,
            "language": language,
            "file_size": file_size,
            "lines_of_code": lines_of_code,
            "cyclomatic_complexity": cyclomatic_complexity,
            "maintainability_index": maintainability_index,
            "issue_count": issue_count,
            "status": status,
            "error_message": None,
            "created_at": time.strftime("%Y-%m-%d %H:%M:%S")
        }
        db.insert_or_update("analysis_files", record, conflict_key="id")
        return file_id

    @classmethod
    def save_issue(
        cls,
        analysis_id: str,
        tool: str,
        rule: str,
        severity: str,
        category: str,
        message: str,
        line: int = 1,
        column_num: int = 0,
        confidence: float = 1.0,
        source_snippet: str = "",
        suggested_fix: str = "",
        analysis_file_id: Optional[str] = None
    ) -> str:
        issue_id = f"iss_{uuid.uuid4().hex[:10]}"
        record = {
            "id": issue_id,
            "analysis_id": analysis_id,
            "analysis_file_id": analysis_file_id,
            "issue_code": f"CP-{rule.upper()[:12]}-{line}",
            "tool": tool,
            "rule": rule,
            "severity": severity,
            "category": category,
            "message": message,
            "line": line,
            "column_num": column_num,
            "confidence": confidence,
            "source_snippet": source_snippet,
            "suggested_fix": suggested_fix,
            "created_at": time.strftime("%Y-%m-%d %H:%M:%S")
        }
        db.insert_or_update("issues", record, conflict_key="id")
        return issue_id

    @classmethod
    def save_ai_result(
        cls,
        analysis_id: str,
        result_type: str,
        explanation: str,
        impact: str = "",
        priority: str = "MEDIUM",
        recommendation: str = "",
        fixed_code: str = "",
        issue_id: Optional[str] = None,
        model: str = "gemini-1.5-flash"
    ) -> str:
        ai_id = f"ai_{uuid.uuid4().hex[:10]}"
        record = {
            "id": ai_id,
            "analysis_id": analysis_id,
            "issue_id": issue_id,
            "result_type": result_type,
            "explanation": explanation,
            "impact": impact,
            "priority": priority,
            "recommendation": recommendation,
            "fixed_code": fixed_code,
            "confidence": 1.0,
            "model": model,
            "created_at": time.strftime("%Y-%m-%d %H:%M:%S")
        }
        db.insert_or_update("ai_results", record, conflict_key="id")
        return ai_id

    @classmethod
    def save_project_metrics(
        cls,
        analysis_id: str,
        metrics_data: Dict[str, Any]
    ):
        record = {
            "id": f"pm_{uuid.uuid4().hex[:10]}",
            "analysis_id": analysis_id,
            "total_files": metrics_data.get("total_files", 0),
            "total_lines": metrics_data.get("total_lines", 0),
            "language_distribution": json.dumps(metrics_data.get("language_distribution", {})),
            "critical_count": metrics_data.get("critical_count", 0),
            "high_count": metrics_data.get("high_count", 0),
            "medium_count": metrics_data.get("medium_count", 0),
            "low_count": metrics_data.get("low_count", 0),
            "security_count": metrics_data.get("security_count", 0),
            "quality_count": metrics_data.get("quality_count", 0),
            "complexity_count": metrics_data.get("complexity_count", 0),
            "test_file_count": metrics_data.get("test_file_count", 0),
            "dependency_count": metrics_data.get("dependency_count", 0),
            "circular_dependency_count": metrics_data.get("circular_dependency_count", 0),
            "quality_score": metrics_data.get("quality_score", 100.0),
            "maintainability_score": metrics_data.get("maintainability_score", 100.0),
            "security_score": metrics_data.get("security_score", 100.0),
            "cyclomatic_complexity": metrics_data.get("cyclomatic_complexity", 1.0),
            "created_at": time.strftime("%Y-%m-%d %H:%M:%S")
        }
        db.insert_or_update("project_metrics", record, conflict_key="analysis_id")

    @classmethod
    def get_analysis_details(cls, analysis_id: str, user_id: str) -> Optional[Dict[str, Any]]:
        """Retrieves full analysis snapshot with files, issues, metrics, AI summary, and repository details."""
        analysis = cls.get_analysis_by_id(analysis_id, user_id)
        if not analysis:
            return None

        project = cls.get_project_by_id(analysis["project_id"], user_id)
        repo = cls.get_repository_for_project(analysis["project_id"])
        files = db.fetchall("SELECT * FROM analysis_files WHERE analysis_id = ? ORDER BY file_path ASC", (analysis_id,))
        issues = db.fetchall("SELECT * FROM issues WHERE analysis_id = ? ORDER BY line ASC", (analysis_id,))
        ai_results = db.fetchall("SELECT * FROM ai_results WHERE analysis_id = ?", (analysis_id,))
        pm = db.fetchone("SELECT * FROM project_metrics WHERE analysis_id = ?", (analysis_id,))

        metrics_obj = {}
        if pm:
            metrics_obj = dict(pm)
            if isinstance(metrics_obj.get("language_distribution"), str):
                try:
                    metrics_obj["language_distribution"] = json.loads(metrics_obj["language_distribution"])
                except Exception:
                    metrics_obj["language_distribution"] = {}

        return {
            "analysis": analysis,
            "project": project,
            "repository": repo,
            "files": files,
            "issues": issues,
            "ai_results": ai_results,
            "metrics": metrics_obj
        }

    # --- DASHBOARD AGGREGATED STATS ---
    @classmethod
    def get_dashboard_stats(cls, user_id: str) -> Dict[str, Any]:
        projects = cls.get_user_projects(user_id)
        proj_count = len(projects)
        
        analyses = db.fetchall("SELECT * FROM analyses WHERE user_id = ? ORDER BY created_at DESC", (user_id,))
        analysis_count = len(analyses)

        reports_count = db.fetchone(
            "SELECT COUNT(*) as c FROM reports r JOIN projects p ON p.id = r.project_id WHERE p.user_id = ?",
            (user_id,)
        )["c"]

        # Calculate open issues across user's latest analyses
        latest_analyses = {}
        for a in analyses:
            p_id = a["project_id"]
            if p_id not in latest_analyses:
                latest_analyses[p_id] = a["id"]

        total_open_issues = 0
        critical_issues = 0
        for p_id, a_id in latest_analyses.items():
            iss = db.fetchall("SELECT severity FROM issues WHERE analysis_id = ?", (a_id,))
            total_open_issues += len(iss)
            critical_issues += sum(1 for i in iss if i["severity"] == "CRITICAL")

        return {
            "project_count": proj_count,
            "total_projects": proj_count,
            "analysis_count": analysis_count,
            "total_analyses": analysis_count,
            "reports_count": reports_count,
            "total_reports": reports_count,
            "open_issues": total_open_issues,
            "critical_issues": critical_issues,
            "recent_projects": projects[:5]
        }
