"""
Project Analysis Pipeline Orchestrator for CodePulse AI.
Executes the full Level 2 multi-language repository intelligence pipeline:
Discovery -> File Analysis -> Dependency Graph -> Cross-File Analysis -> ML Prediction -> AI Summary -> DB Persistence.
"""
import os
import shutil
import threading
from pathlib import Path
from typing import Dict, Any, List
from db.project_service import ProjectService
from project_analysis.discovery import ProjectDiscovery
from project_analysis.dependency_graph import DependencyGraphBuilder
from project_analysis.cross_file_analyzer import CrossFileAnalyzer
from project_analysis.project_ai import ProjectAIEngine

# Existing Analyzers
from analyzers.python.analyzer import PythonAnalyzer
from analyzers.javascript.analyzer import JavaScriptAnalyzer
from analyzers.c.analyzer import CAnalyzer
from analyzers.cpp.analyzer import CppAnalyzer
from analyzers.java.analyzer import JavaAnalyzer
from analyzers.sql.analyzer import SQLAnalyzer
from ml.predictor import MLVulnerabilityPredictor

class ProjectAnalysisPipeline:
    _analyzers = {
        "python": PythonAnalyzer(),
        "javascript": JavaScriptAnalyzer(),
        "c": CAnalyzer(),
        "cpp": CppAnalyzer(),
        "java": JavaAnalyzer(),
        "sql": SQLAnalyzer()
    }
    _ml_predictor = MLVulnerabilityPredictor()

    @classmethod
    def run_async(cls, analysis_id: str, project_id: str, user_id: str, source_dir: Path):
        """Spawns background thread to execute pipeline asynchronously."""
        thread = threading.Thread(
            target=cls.run_pipeline,
            args=(analysis_id, project_id, user_id, source_dir),
            daemon=True
        )
        thread.start()

    @classmethod
    def run_pipeline(cls, analysis_id: str, project_id: str, user_id: str, source_dir: Path):
        source_dir = Path(source_dir).resolve()
        try:
            # Step 1: Discovery
            ProjectService.update_analysis_status(analysis_id, "discovering")
            discovery = ProjectDiscovery.discover(source_dir)
            files = discovery["files"]
            total_files = len(files)

            # Step 2: File-Level Analysis
            ProjectService.update_analysis_status(analysis_id, "analyzing", total_files=total_files)
            all_issues: List[Dict[str, Any]] = []
            all_file_records: List[Dict[str, Any]] = []
            complexity_scores: List[float] = []
            maintainability_scores: List[float] = []

            for f in files:
                rel_path = f["file_path"]
                abs_path = f["absolute_path"]
                lang = f["language"]

                analyzer = cls._analyzers.get(lang)
                file_issues = []
                cc = 1.0
                mi = 100.0

                if analyzer and os.path.exists(abs_path):
                    try:
                        with open(abs_path, "r", encoding="utf-8", errors="ignore") as fo:
                            content = fo.read()
                        res_issues, res_metrics = analyzer.analyze(content, f["filename"])
                        file_issues = res_issues
                        cc = res_metrics.get("cyclomatic_complexity", 1.0)
                        mi = res_metrics.get("maintainability_index", 100.0)
                    except Exception:
                        pass

                complexity_scores.append(cc)
                maintainability_scores.append(mi)

                # Save file record in DB
                file_id = ProjectService.save_analysis_file(
                    analysis_id=analysis_id,
                    file_path=rel_path,
                    language=lang,
                    file_size=f["file_size"],
                    lines_of_code=f["lines_of_code"],
                    cyclomatic_complexity=cc,
                    maintainability_index=mi,
                    issue_count=len(file_issues),
                    status="analyzed"
                )

                # Save file issues
                for iss in file_issues:
                    iss_with_file = dict(iss)
                    iss_with_file["file_path"] = rel_path
                    all_issues.append(iss_with_file)

                    ProjectService.save_issue(
                        analysis_id=analysis_id,
                        analysis_file_id=file_id,
                        tool=iss.get("tool", "CodePulse-Static"),
                        rule=iss.get("rule", "code-quality"),
                        severity=iss.get("severity", "MEDIUM"),
                        category=iss.get("category", "quality"),
                        message=iss.get("message", "Issue detected"),
                        line=iss.get("line", 1),
                        column_num=iss.get("column", 0),
                        confidence=iss.get("confidence", 1.0),
                        source_snippet=iss.get("source", ""),
                        suggested_fix=iss.get("suggested_fix", "")
                    )

            # Step 3: Dependency Graph & Cross-File Aggregation
            ProjectService.update_analysis_status(analysis_id, "aggregating")
            dep_graph = DependencyGraphBuilder.build_graph(source_dir, files)
            cross_issues = CrossFileAnalyzer.analyze(source_dir, files)

            for ci in cross_issues:
                all_issues.append(ci)
                ProjectService.save_issue(
                    analysis_id=analysis_id,
                    tool="CodePulse-CrossFile",
                    rule=f"integration-{ci.get('category', 'mismatch')}",
                    severity=ci.get("severity", "MEDIUM"),
                    category="integration",
                    message=ci.get("message", "Cross-file mismatch"),
                    line=1,
                    suggested_fix=ci.get("suggested_fix", "")
                )

            # Step 4: ML Vulnerability Prediction on critical findings
            for iss in all_issues:
                if iss.get("severity") in ("CRITICAL", "HIGH"):
                    try:
                        pred = cls._ml_predictor.predict(iss.get("source_snippet", iss.get("message", "")))
                        if pred.get("status") == "success":
                            iss["ml_prediction"] = pred
                    except Exception:
                        pass

            # Step 5: Metrics & Scores Computation
            crit_count = sum(1 for i in all_issues if i.get("severity") == "CRITICAL")
            high_count = sum(1 for i in all_issues if i.get("severity") == "HIGH")
            med_count = sum(1 for i in all_issues if i.get("severity") == "MEDIUM")
            low_count = sum(1 for i in all_issues if i.get("severity") == "LOW")
            sec_count = sum(1 for i in all_issues if i.get("category") == "security")
            comp_count = sum(1 for i in all_issues if i.get("category") == "complexity")
            qual_count = len(all_issues) - sec_count - comp_count

            avg_cc = round(sum(complexity_scores) / max(1, len(complexity_scores)), 1)
            avg_mi = round(sum(maintainability_scores) / max(1, len(maintainability_scores)), 1)

            # Quality Score calculation (Heuristic formula)
            penalty = (crit_count * 15.0) + (high_count * 8.0) + (med_count * 3.0) + (low_count * 1.0) + (sec_count * 5.0)
            if avg_cc > 10:
                penalty += (avg_cc - 10) * 2.0
            quality_score = max(5.0, min(100.0, round(100.0 - penalty, 1)))

            security_score = max(10.0, min(100.0, round(100.0 - (crit_count * 20.0 + high_count * 10.0 + sec_count * 5.0), 1)))
            maintainability_score = avg_mi

            metrics_summary = {
                "total_files": total_files,
                "total_lines": discovery.get("total_lines_of_code", 0),
                "language_distribution": discovery.get("language_distribution", {}),
                "critical_count": crit_count,
                "high_count": high_count,
                "medium_count": med_count,
                "low_count": low_count,
                "security_count": sec_count,
                "quality_count": qual_count,
                "complexity_count": comp_count,
                "test_file_count": len(discovery.get("test_files", [])),
                "dependency_count": dep_graph.get("total_dependencies", 0),
                "circular_dependency_count": dep_graph.get("circular_count", 0),
                "quality_score": quality_score,
                "maintainability_score": maintainability_score,
                "security_score": security_score,
                "cyclomatic_complexity": avg_cc
            }

            ProjectService.save_project_metrics(analysis_id, metrics_summary)

            # Step 6: AI Project Intelligence
            ProjectService.update_analysis_status(analysis_id, "ai_analysis")
            proj = ProjectService.get_project_by_id(project_id, user_id)
            proj_name = proj.get("name", "Project") if proj else "Project"

            critical_findings = [i for i in all_issues if i.get("severity") in ("CRITICAL", "HIGH")]
            ai_intelligence = ProjectAIEngine.generate_project_intelligence(
                proj_name, discovery, dep_graph, cross_issues, critical_findings, metrics_summary
            )

            # Save AI Summary Results
            ProjectService.save_ai_result(
                analysis_id=analysis_id,
                result_type="project_summary",
                explanation=ai_intelligence.get("project_overview", ""),
                recommendation="\n".join(ai_intelligence.get("recommended_action_plan", []))
            )
            ProjectService.save_ai_result(
                analysis_id=analysis_id,
                result_type="architecture_analysis",
                explanation="\n".join(ai_intelligence.get("architecture_observations", []))
            )
            ProjectService.save_ai_result(
                analysis_id=analysis_id,
                result_type="integration_analysis",
                explanation="\n".join(ai_intelligence.get("integration_concerns", []))
            )

            # Step 7: Completed
            ProjectService.update_analysis_status(
                analysis_id=analysis_id,
                status="completed",
                total_files=total_files,
                total_issues=len(all_issues),
                quality_score=quality_score,
                maintainability_score=maintainability_score,
                security_score=security_score,
                cyclomatic_complexity=avg_cc
            )

        except Exception as e:
            ProjectService.update_analysis_status(
                analysis_id=analysis_id,
                status="failed",
                error_message=f"Pipeline error: {str(e)}"
            )
        finally:
            # Clean up temporary sandbox if needed
            try:
                if source_dir.exists() and "codepulse_analysis" in str(source_dir):
                    shutil.rmtree(str(source_dir.parent), ignore_errors=True)
            except Exception:
                pass
