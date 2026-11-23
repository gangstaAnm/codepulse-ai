"""
Development Seed Data Generator for CodePulse AI.
Populates realistic multi-language projects, repositories, commit-aware analyses,
files, issues, dependency metrics, and AI project intelligence for development/demo accounts.
Strictly guarded so it only runs in development mode.
"""
import os
import json
import time
from db.database import db
from db.auth_service import AuthService

class SeedDataManager:
    @classmethod
    def ensure_seeded(cls):
        """Seeds initial demo projects and analyses if not already present."""
        if os.getenv("CODEPULSE_ENV", "development") != "development":
            return

        AuthService.init_seed_users()

        # Check if demo projects already exist for User 1
        user1_id = "cp_user_demo_dev_001"
        user2_id = "cp_user_demo_eng_002"

        existing = db.fetchall("SELECT id FROM projects WHERE user_id = ?", (user1_id,))
        if len(existing) > 0:
            return

        now = time.strftime("%Y-%m-%d %H:%M:%S")

        # --- USER 1 PROJECTS (Anmol Dev) ---
        projects_u1 = [
            {
                "id": "proj_codepulse_core",
                "user_id": user1_id,
                "name": "CodePulse AI Platform",
                "description": "Multi-language static analysis, sandbox execution, and repository intelligence engine.",
                "source_type": "github",
                "default_branch": "main",
                "repository_url": "https://github.com/anmol_dev/codepulse-ai",
                "created_at": "2026-09-25 10:00:00",
                "updated_at": now,
                "last_analyzed_at": now
            },
            {
                "id": "proj_fintech_api",
                "user_id": user1_id,
                "name": "FinTech Payment Microservice",
                "description": "Python Flask & PostgreSQL payment gateway with React dashboard.",
                "source_type": "github",
                "default_branch": "develop",
                "repository_url": "https://github.com/anmol_dev/fintech-gateway",
                "created_at": "2026-09-20 14:30:00",
                "updated_at": "2026-09-29 18:15:00",
                "last_analyzed_at": "2026-09-29 18:15:00"
            },
            {
                "id": "proj_iot_firmware",
                "user_id": user1_id,
                "name": "Embedded C/C++ Telemetry SDK",
                "description": "Low-latency C/C++ edge sensor driver and packet serializer.",
                "source_type": "zip",
                "default_branch": "main",
                "repository_url": "",
                "created_at": "2026-09-15 09:00:00",
                "updated_at": "2026-09-27 11:20:00",
                "last_analyzed_at": "2026-09-27 11:20:00"
            }
        ]

        for p in projects_u1:
            db.insert_or_update("projects", p, conflict_key="id")

        # --- USER 2 PROJECT (Alex Morgan - Used for IDOR isolation verification) ---
        db.insert_or_update("projects", {
            "id": "proj_alex_private_001",
            "user_id": user2_id,
            "name": "Alex Private Enterprise Vault",
            "description": "Confidential security infrastructure owned by User 2.",
            "source_type": "github",
            "default_branch": "main",
            "repository_url": "https://github.com/alex_engineer/enterprise-vault",
            "created_at": now,
            "updated_at": now,
            "last_analyzed_at": now
        }, conflict_key="id")

        # --- REPOSITORIES ---
        db.insert_or_update("repositories", {
            "id": "repo_cp_001",
            "project_id": "proj_codepulse_core",
            "provider": "github",
            "external_repository_id": "90123456",
            "owner": "anmol_dev",
            "name": "codepulse-ai",
            "full_name": "anmol_dev/codepulse-ai",
            "description": "Multi-language AI code quality & repository intelligence platform",
            "default_branch": "main",
            "visibility": "private",
            "html_url": "https://github.com/anmol_dev/codepulse-ai",
            "last_imported_commit_sha": "a81f42c"
        }, conflict_key="id")

        db.insert_or_update("repositories", {
            "id": "repo_fin_002",
            "project_id": "proj_fintech_api",
            "provider": "github",
            "external_repository_id": "90123999",
            "owner": "anmol_dev",
            "name": "fintech-gateway",
            "full_name": "anmol_dev/fintech-gateway",
            "description": "Payment gateway backend and SQL ledger",
            "default_branch": "develop",
            "visibility": "private",
            "html_url": "https://github.com/anmol_dev/fintech-gateway",
            "last_imported_commit_sha": "8f29ca1"
        }, conflict_key="id")

        # --- ANALYSES FOR PROJECT 1 (2 Historical Runs for Comparison) ---
        analyses_data = [
            {
                "id": "ana_cp_latest",
                "project_id": "proj_codepulse_core",
                "user_id": user1_id,
                "status": "completed",
                "commit_sha": "a81f42c",
                "branch": "main",
                "total_files": 12,
                "total_issues": 6,
                "quality_score": 84.0,
                "maintainability_score": 88.5,
                "security_score": 85.0,
                "cyclomatic_complexity": 3.4,
                "started_at": now,
                "completed_at": now,
                "created_at": now
            },
            {
                "id": "ana_cp_prev",
                "project_id": "proj_codepulse_core",
                "user_id": user1_id,
                "status": "completed",
                "commit_sha": "91ab21e",
                "branch": "main",
                "total_files": 11,
                "total_issues": 11,
                "quality_score": 68.0,
                "maintainability_score": 76.0,
                "security_score": 65.0,
                "cyclomatic_complexity": 4.8,
                "started_at": "2026-09-27 15:10:00",
                "completed_at": "2026-09-27 15:11:00",
                "created_at": "2026-09-27 15:11:00"
            },
            {
                "id": "ana_fin_latest",
                "project_id": "proj_fintech_api",
                "user_id": user1_id,
                "status": "completed",
                "commit_sha": "8f29ca1",
                "branch": "develop",
                "total_files": 8,
                "total_issues": 5,
                "quality_score": 76.0,
                "maintainability_score": 82.0,
                "security_score": 70.0,
                "cyclomatic_complexity": 4.1,
                "started_at": "2026-09-29 18:14:00",
                "completed_at": "2026-09-29 18:15:00",
                "created_at": "2026-09-29 18:15:00"
            }
        ]

        for a in analyses_data:
            db.insert_or_update("analyses", a, conflict_key="id")

        # --- SEED FILES FOR ana_cp_latest ---
        sample_files = [
            ("file_cp_1", "app.py", "python", 2450, 78, 2.5, 92.0, 0),
            ("file_cp_2", "api/routes.py", "python", 14200, 340, 5.2, 81.4, 2),
            ("file_cp_3", "core/orchestrator.py", "python", 9800, 220, 4.6, 85.0, 1),
            ("file_cp_4", "utils/code_executor.py", "python", 18400, 490, 6.1, 79.5, 1),
            ("file_cp_5", "frontend/static/js/app.js", "javascript", 48000, 1120, 4.8, 84.0, 1),
            ("file_cp_6", "supabase/migrations/001_initial_schema.sql", "sql", 5600, 165, 1.2, 95.0, 0),
            ("file_cp_7", "analyzers/c/analyzer.py", "python", 3950, 96, 3.1, 89.0, 1),
            ("file_cp_8", "tests/test_api.py", "python", 4100, 110, 1.8, 94.0, 0)
        ]

        for fid, fpath, lang, fsize, loc, cc, mi, icount in sample_files:
            db.insert_or_update("analysis_files", {
                "id": fid,
                "analysis_id": "ana_cp_latest",
                "file_path": fpath,
                "language": lang,
                "file_size": fsize,
                "lines_of_code": loc,
                "cyclomatic_complexity": cc,
                "maintainability_index": mi,
                "issue_count": icount,
                "status": "analyzed"
            }, conflict_key="id")

        # --- SEED ISSUES FOR ana_cp_latest ---
        seed_issues = [
            {
                "id": "iss_seed_1",
                "analysis_id": "ana_cp_latest",
                "analysis_file_id": "file_cp_4",
                "issue_code": "CP-SUBPROCESS-115",
                "tool": "Bandit-Security",
                "rule": "B603-subprocess-without-shell-equals-true",
                "severity": "MEDIUM",
                "category": "security",
                "message": "Subprocess execution detected. Ensure command array arguments are strictly validated against injection.",
                "line": 115,
                "column_num": 12,
                "confidence": 0.92,
                "source_snippet": "proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, shell=False)",
                "suggested_fix": "Continue enforcing shell=False and sanitize environment variables via _sanitize_env()."
            },
            {
                "id": "iss_seed_2",
                "analysis_id": "ana_cp_latest",
                "analysis_file_id": "file_cp_2",
                "issue_code": "CP-COMPLEXITY-182",
                "tool": "Radon-CC",
                "rule": "high-cyclomatic-complexity",
                "severity": "MEDIUM",
                "category": "complexity",
                "message": "Route handler 'analyze_and_run' has moderate branching complexity (CC = 8). Consider extracting validation helpers.",
                "line": 182,
                "column_num": 0,
                "confidence": 1.0,
                "source_snippet": "def analyze_and_run(): ...",
                "suggested_fix": "Extract request payload parsing into a dedicated schema validator helper."
            },
            {
                "id": "iss_seed_3",
                "analysis_id": "ana_cp_latest",
                "analysis_file_id": "file_cp_2",
                "issue_code": "CP-BROAD-EXCEPT-214",
                "tool": "AST-Python",
                "rule": "broad-exception-caught",
                "severity": "LOW",
                "category": "bug-risk",
                "message": "Catching broad 'Exception' can mask unexpected system errors unless logged properly.",
                "line": 214,
                "column_num": 8,
                "confidence": 0.95,
                "source_snippet": "except Exception as e:",
                "suggested_fix": "Catch specific ValueError/RuntimeError exceptions or log full traceback."
            },
            {
                "id": "iss_seed_4",
                "analysis_id": "ana_cp_latest",
                "analysis_file_id": "file_cp_5",
                "issue_code": "CP-DOM-XSS-410",
                "tool": "ESLint-Security",
                "rule": "no-unsanitized-innerhtml",
                "severity": "HIGH",
                "category": "security",
                "message": "Direct assignment to innerHTML detected. Ensure dynamic values are passed through escapeHtml().",
                "line": 410,
                "column_num": 16,
                "confidence": 0.9,
                "source_snippet": "card.innerHTML = `<div class=\"issue-body\">${this.escapeHtml(issue.message)}</div>`;",
                "suggested_fix": "Verify all interpolated fields inside innerHTML template literals are wrapped in escapeHtml()."
            },
            {
                "id": "iss_seed_5",
                "analysis_id": "ana_cp_latest",
                "analysis_file_id": "file_cp_3",
                "issue_code": "CP-INTEGRATION-45",
                "tool": "CodePulse-CrossFile",
                "rule": "integration-interface-check",
                "severity": "LOW",
                "category": "integration",
                "message": "Cross-module dependency: 'core/orchestrator.py' couples 6 language analyzers and ML predictor. Ensure interface contracts remain backward-compatible.",
                "line": 45,
                "column_num": 0,
                "confidence": 0.88,
                "source_snippet": "from analyzers.python.analyzer import PythonAnalyzer",
                "suggested_fix": "Maintain BaseAnalyzer interface contract across all language analyzer implementations."
            },
            {
                "id": "iss_seed_6",
                "analysis_id": "ana_cp_latest",
                "analysis_file_id": "file_cp_7",
                "issue_code": "CP-REGEX-PERF-26",
                "tool": "Pylint-Quality",
                "rule": "precompile-regex-patterns",
                "severity": "LOW",
                "category": "performance",
                "message": "Repeated re.search() calls inside line iteration loop can be optimized by pre-compiling regex patterns at class level.",
                "line": 26,
                "column_num": 12,
                "confidence": 0.9,
                "source_snippet": "if re.search(r'\\bgets\\s*\\(', stripped):",
                "suggested_fix": "Compile regex patterns once in __init__ for faster large-file scanning."
            }
        ]

        for iss in seed_issues:
            db.insert_or_update("issues", iss, conflict_key="id")

        # --- SEED PROJECT METRICS FOR ana_cp_latest ---
        lang_dist = {
            "python": {"file_count": 6, "lines_of_code": 1334, "percentage": 51.0, "bytes": 52900},
            "javascript": {"file_count": 1, "lines_of_code": 1120, "percentage": 42.8, "bytes": 48000},
            "sql": {"file_count": 1, "lines_of_code": 165, "percentage": 6.2, "bytes": 5600}
        }
        db.insert_or_update("project_metrics", {
            "id": "pm_cp_latest",
            "analysis_id": "ana_cp_latest",
            "total_files": 12,
            "total_lines": 2619,
            "language_distribution": json.dumps(lang_dist),
            "critical_count": 0,
            "high_count": 1,
            "medium_count": 2,
            "low_count": 3,
            "security_count": 2,
            "quality_count": 3,
            "complexity_count": 1,
            "test_file_count": 5,
            "dependency_count": 24,
            "circular_dependency_count": 0,
            "quality_score": 84.0,
            "maintainability_score": 88.5,
            "security_score": 85.0,
            "cyclomatic_complexity": 3.4
        }, conflict_key="analysis_id")

        # --- SEED AI RESULTS FOR ana_cp_latest ---
        db.insert_or_update("ai_results", {
            "id": "ai_cp_sum_1",
            "analysis_id": "ana_cp_latest",
            "result_type": "project_summary",
            "explanation": "CodePulse AI Platform is a well-structured multi-language static analysis and dynamic sandboxed execution system built with Python (Flask) on the backend, JavaScript on the frontend, and PostgreSQL/SQLite persistence. Static evidence shows clean separation between language analyzers, core orchestration, ML vulnerability classification, and REST API blueprints.",
            "recommendation": "1. Ensure all dynamic DOM rendering in frontend/static/js/app.js uses strict HTML escaping.\n2. Refactor large route controllers in api/routes.py into modular sub-functions.\n3. Pre-compile frequent regular expressions in C/C++/Java lexical analyzers for higher throughput on large repositories."
        }, conflict_key="id")

        db.insert_or_update("ai_results", {
            "id": "ai_cp_arch_2",
            "analysis_id": "ana_cp_latest",
            "result_type": "architecture_analysis",
            "explanation": "Zero circular dependencies detected across 24 module imports.\nPrimary coupling hub is 'core/orchestrator.py' (in-degree: 3, out-degree: 9), which acts as the central mediator between analyzers, deduplicator, and risk scorer.\nDatabase access is cleanly encapsulated behind 'db/database.py' and 'db/project_service.py'."
        }, conflict_key="id")

        db.insert_or_update("ai_results", {
            "id": "ai_cp_integ_3",
            "analysis_id": "ana_cp_latest",
            "result_type": "integration_analysis",
            "explanation": "Cross-language boundary verified statically between Frontend JS fetch() calls and Flask REST blueprints (/api/analyze, /api/projects, /api/auth, /api/profile, /api/github).\nAll internal Python module imports resolved to existing symbols."
        }, conflict_key="id")

        # --- SEED REPORT RECORD ---
        db.insert_or_update("reports", {
            "id": "rep_cp_001",
            "project_id": "proj_codepulse_core",
            "analysis_id": "ana_cp_latest",
            "report_type": "project",
            "storage_path": "/api/projects/proj_codepulse_core/analyses/ana_cp_latest/report",
            "format": "html"
        }, conflict_key="id")
