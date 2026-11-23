"""
Comprehensive 20-Section Project Analysis Report Generator for CodePulse AI.
Generates HTML, Markdown, Word (.doc), and JSON project-level intelligence reports.
Explicitly distinguishes static analysis facts, heuristic metrics, and AI interpretations.
"""
import json
import html
from typing import Dict, Any, List

class ProjectReportGenerator:
    @classmethod
    def generate(cls, details: Dict[str, Any], fmt: str = "html") -> str:
        fmt = (fmt or "html").lower()
        if fmt == "json":
            return json.dumps(details, indent=2, default=str)
        elif fmt in ("md", "markdown"):
            return cls._generate_markdown(details)
        elif fmt in ("doc", "docx"):
            return cls._generate_html(details, is_word=True)
        return cls._generate_html(details, is_word=False)

    @classmethod
    def compare_analyses(cls, details_a: Dict[str, Any], details_b: Dict[str, Any]) -> Dict[str, Any]:
        """
        Compares two historical analyses (Analysis A = older/baseline, Analysis B = newer/target).
        Reports measured differences without claiming universal superiority.
        """
        ana_a = details_a.get("analysis", {})
        ana_b = details_b.get("analysis", {})
        pm_a = details_a.get("metrics", {})
        pm_b = details_b.get("metrics", {})

        issues_a = int(ana_a.get("total_issues") or 0)
        issues_b = int(ana_b.get("total_issues") or 0)

        crit_a = int(pm_a.get("critical_count") or 0)
        crit_b = int(pm_b.get("critical_count") or 0)

        high_a = int(pm_a.get("high_count") or 0)
        high_b = int(pm_b.get("high_count") or 0)

        sec_a = int(pm_a.get("security_count") or 0)
        sec_b = int(pm_b.get("security_count") or 0)

        score_a = float(ana_a.get("quality_score") or 0.0)
        score_b = float(ana_b.get("quality_score") or 0.0)

        cc_a = float(ana_a.get("cyclomatic_complexity") or 1.0)
        cc_b = float(ana_b.get("cyclomatic_complexity") or 1.0)

        return {
            "baseline_analysis": {
                "id": ana_a.get("id"),
                "commit_sha": ana_a.get("commit_sha"),
                "branch": ana_a.get("branch"),
                "created_at": ana_a.get("created_at"),
                "total_issues": issues_a,
                "quality_score": score_a
            },
            "target_analysis": {
                "id": ana_b.get("id"),
                "commit_sha": ana_b.get("commit_sha"),
                "branch": ana_b.get("branch"),
                "created_at": ana_b.get("created_at"),
                "total_issues": issues_b,
                "quality_score": score_b
            },
            "deltas": {
                "total_issues": {"before": issues_a, "after": issues_b, "delta": issues_b - issues_a},
                "critical_issues": {"before": crit_a, "after": crit_b, "delta": crit_b - crit_a},
                "high_issues": {"before": high_a, "after": high_b, "delta": high_b - high_a},
                "security_issues": {"before": sec_a, "after": sec_b, "delta": sec_b - sec_a},
                "quality_score": {"before": score_a, "after": score_b, "delta": round(score_b - score_a, 1)},
                "cyclomatic_complexity": {"before": cc_a, "after": cc_b, "delta": round(cc_b - cc_a, 1)}
            },
            "note": "Measured differences between commit snapshots (CodePulse Heuristic Telemetry)."
        }

    @classmethod
    def _generate_markdown(cls, details: Dict[str, Any]) -> str:
        project = details.get("project") or {}
        repo = details.get("repository") or {}
        analysis = details.get("analysis") or {}
        metrics = details.get("metrics") or {}
        files = details.get("files") or []
        issues = details.get("issues") or []
        ai_results = details.get("ai_results") or []

        ai_map = {r.get("result_type"): r for r in ai_results}
        summary_ai = ai_map.get("project_summary", {})
        arch_ai = ai_map.get("architecture_analysis", {})
        integ_ai = ai_map.get("integration_analysis", {})

        lang_dist = metrics.get("language_distribution") or {}
        if isinstance(lang_dist, str):
            try:
                lang_dist = json.loads(lang_dist)
            except Exception:
                lang_dist = {}

        crit_issues = [i for i in issues if i.get("severity") == "CRITICAL"]
        high_issues = [i for i in issues if i.get("severity") == "HIGH"]
        med_low_issues = [i for i in issues if i.get("severity") in ("MEDIUM", "LOW", "INFO")]
        sec_issues = [i for i in issues if i.get("category") == "security"]
        integ_issues = [i for i in issues if i.get("category") == "integration"]

        lines = [
            "# CODEPULSE AI  -  PROJECT ANALYSIS REPORT",
            f"**Project:** {project.get('name', 'Project')}  ",
            f"**Analysis ID:** `{analysis.get('id', '')}` | **Commit SHA:** `{analysis.get('commit_sha', 'N/A')}` | **Branch:** `{analysis.get('branch', 'main')}`  ",
            f"**Timestamp:** {analysis.get('created_at', '')}  ",
            "---",
            "## 1. Project Overview",
            summary_ai.get("explanation") or project.get("description") or "Static repository intelligence report.",
            "",
            "## 2. Repository Information",
            f"- **Source Type:** `{project.get('source_type', 'unknown')}`",
            f"- **Repository Name:** `{repo.get('full_name') or project.get('name')}`",
            f"- **Default Branch:** `{project.get('default_branch', 'main')}`",
            f"- **Analyzed Commit SHA:** `{analysis.get('commit_sha', 'N/A')}`",
            f"- **Visibility:** `{repo.get('visibility', 'private')}`",
            "",
            "## 3. Technology / Language Distribution (Based on Detected Source Lines)",
        ]
        if lang_dist:
            for lg, ldata in lang_dist.items():
                lines.append(f"- **{lg.upper()}**: {ldata.get('percentage', 0)}% ({ldata.get('file_count', 0)} files, {ldata.get('lines_of_code', 0)} LOC)")
        else:
            lines.append("- Single or mixed source files analyzed.")

        lines.extend([
            "",
            "## 4. Project Structure",
            f"- **Total Discovered Files:** {metrics.get('total_files', len(files))}",
            f"- **Total Lines of Code:** {metrics.get('total_lines', 0)}",
            f"- **Detected Test Files:** {metrics.get('test_file_count', 0)}",
            "",
            "## 5. Dependency Overview",
            f"- **Inter-File / Module Dependencies:** {metrics.get('dependency_count', 0)}",
            f"- **Circular Dependencies Detected:** {metrics.get('circular_dependency_count', 0)}",
            "",
            "## 6. Overall Metrics (CodePulse Heuristics)",
            f"- **Overall Quality Score:** {analysis.get('quality_score', 100)} / 100 *(CodePulse Heuristic)*",
            f"- **Security Score:** {analysis.get('security_score', 100)} / 100 *(CodePulse Heuristic)*",
            f"- **Maintainability Score:** {analysis.get('maintainability_score', 100)} / 100 *(CodePulse Heuristic)*",
            f"- **Average Cyclomatic Complexity:** {analysis.get('cyclomatic_complexity', 1.0)}",
            "",
            "## 7. Security Analysis",
            f"- **Total Security Findings:** {len(sec_issues)} (Critical: {metrics.get('critical_count', 0)}, High: {metrics.get('high_count', 0)})",
            "",
            "## 8. Code Quality Analysis",
            f"- **Quality & Style Findings:** {metrics.get('quality_count', 0)}",
            "",
            "## 9. Complexity Analysis",
            f"- **Average Cyclomatic Complexity:** {analysis.get('cyclomatic_complexity', 1.0)}",
            f"- **Complexity Findings:** {metrics.get('complexity_count', 0)}",
            "",
            "## 10. Maintainability Analysis",
            f"- **Average Maintainability Index:** {analysis.get('maintainability_score', 100.0)} / 100",
            "",
            "## 11. Architecture Observations",
            arch_ai.get("explanation") or "Modular directory structure inspected statically.",
            "",
            "## 12. Cross-File Analysis",
            f"- **Cross-File / Symbol Resolution Issues:** {len(integ_issues)}",
            "",
            "## 13. Integration Analysis",
            integ_ai.get("explanation") or "Static interface consistency verified.",
            "",
            "## 14. Testing Analysis",
            f"- **Detected Test Suites / Files:** {metrics.get('test_file_count', 0)} *(Note: Static detection only; runtime code coverage requires test execution)*",
            "",
            f"## 15. Critical Findings ({len(crit_issues)})"
        ])
        for i in crit_issues:
            lines.append(f"- **[{i.get('rule')}]** `{i.get('tool')}` (Line {i.get('line')}): {i.get('message')}")
        if not crit_issues:
            lines.append("- None detected.")

        lines.append(f"\n## 16. High-Priority Findings ({len(high_issues)})")
        for i in high_issues:
            lines.append(f"- **[{i.get('rule')}]** `{i.get('tool')}` (Line {i.get('line')}): {i.get('message')}")
        if not high_issues:
            lines.append("- None detected.")

        lines.append(f"\n## 17. Medium / Low Findings ({len(med_low_issues)})")
        for i in med_low_issues[:25]:
            lines.append(f"- **[{i.get('severity')}] [{i.get('rule')}]** (Line {i.get('line')}): {i.get('message')}")
        if not med_low_issues:
            lines.append("- None detected.")

        lines.extend([
            "",
            "## 18. AI Project Assessment",
            summary_ai.get("explanation") or "AI assessment completed.",
            "",
            "## 19. Recommended Action Plan",
            summary_ai.get("recommendation") or "1. Review high-priority findings.\n2. Maintain automated test coverage.",
            "",
            "## 20. File-by-File Details"
        ])
        for f in files:
            lines.append(f"- `{f.get('file_path')}` ({f.get('language')})  -  LOC: {f.get('lines_of_code')} | CC: {f.get('cyclomatic_complexity')} | MI: {f.get('maintainability_index')} | Issues: {f.get('issue_count')}")

        return "\n".join(lines)

    @classmethod
    def _generate_html(cls, details: Dict[str, Any], is_word: bool = False) -> str:
        project = details.get("project") or {}
        repo = details.get("repository") or {}
        analysis = details.get("analysis") or {}
        metrics = details.get("metrics") or {}
        files = details.get("files") or []
        issues = details.get("issues") or []
        ai_results = details.get("ai_results") or []

        ai_map = {r.get("result_type"): r for r in ai_results}
        summary_ai = ai_map.get("project_summary", {})
        arch_ai = ai_map.get("architecture_analysis", {})
        integ_ai = ai_map.get("integration_analysis", {})

        lang_dist = metrics.get("language_distribution") or {}
        if isinstance(lang_dist, str):
            try:
                lang_dist = json.loads(lang_dist)
            except Exception:
                lang_dist = {}

        crit_issues = [i for i in issues if i.get("severity") == "CRITICAL"]
        high_issues = [i for i in issues if i.get("severity") == "HIGH"]
        med_low_issues = [i for i in issues if i.get("severity") in ("MEDIUM", "LOW", "INFO")]

        def esc(val: Any) -> str:
            return html.escape(str(val or ""))

        lang_rows = "".join([
            f"<tr><td><strong>{esc(k.upper())}</strong></td><td>{esc(v.get('file_count', 0))}</td><td>{esc(v.get('lines_of_code', 0))}</td><td>{esc(v.get('percentage', 0))}%</td></tr>"
            for k, v in lang_dist.items()
        ]) or "<tr><td colspan='4'>No language breakdown available</td></tr>"

        file_rows = "".join([
            f"<tr><td><code>{esc(f.get('file_path'))}</code></td><td>{esc(f.get('language'))}</td><td>{esc(f.get('lines_of_code'))}</td><td>{esc(f.get('cyclomatic_complexity'))}</td><td>{esc(f.get('maintainability_index'))}</td><td>{esc(f.get('issue_count'))}</td></tr>"
            for f in files
        ])

        def render_issue_list(iss_list: List[Dict[str, Any]]) -> str:
            if not iss_list:
                return "<p class='muted'>Zero findings in this tier.</p>"
            items = []
            for i in iss_list:
                items.append(f"""
                <div class="issue-box">
                    <div><span class="badge badge-{esc(i.get('severity', 'LOW').lower())}">{esc(i.get('severity'))}</span>
                    <strong>{esc(i.get('rule'))}</strong> &bull; <code>{esc(i.get('tool'))}</code> &bull; Line {esc(i.get('line'))}</div>
                    <p>{esc(i.get('message'))}</p>
                    {f"<div class='fix-hint'><strong>Suggested Fix:</strong> {esc(i.get('suggested_fix'))}</div>" if i.get('suggested_fix') else ""}
                </div>
                """)
            return "".join(items)

        return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>CodePulse AI  -  Project Analysis Report: {esc(project.get('name'))}</title>
<style>
    body {{ font-family: 'Segoe UI', Inter, Arial, sans-serif; background: #0b0f19; color: #f8fafc; margin: 0; padding: 32px; line-height: 1.6; }}
    .container {{ max-width: 1080px; margin: 0 auto; background: #0f172a; border: 1px solid #1e293b; border-radius: 12px; padding: 36px; }}
    h1 {{ font-size: 26px; margin-bottom: 6px; color: #ffffff; }}
    h2 {{ font-size: 18px; color: #60a5fa; border-bottom: 1px solid #1e293b; padding-bottom: 8px; margin-top: 28px; }}
    .meta-bar {{ color: #94a3b8; font-size: 13px; margin-bottom: 24px; }}
    .grid-4 {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 14px; margin: 16px 0; }}
    .stat-card {{ background: #131d33; border: 1px solid #1e293b; border-radius: 8px; padding: 14px; }}
    .stat-label {{ font-size: 12px; color: #94a3b8; text-transform: uppercase; }}
    .stat-val {{ font-size: 24px; font-weight: 700; color: #ffffff; margin-top: 4px; }}
    table {{ width: 100%; border-collapse: collapse; margin-top: 12px; font-size: 13px; }}
    th, td {{ border: 1px solid #1e293b; padding: 10px 12px; text-align: left; }}
    th {{ background: #131d33; color: #cbd5e1; }}
    code {{ font-family: Consolas, monospace; background: #1e293b; padding: 2px 6px; border-radius: 4px; color: #93c5fd; }}
    .issue-box {{ background: #131d33; border-left: 4px solid #3b82f6; padding: 12px 16px; margin-bottom: 10px; border-radius: 6px; }}
    .badge {{ display: inline-block; padding: 2px 8px; border-radius: 4px; font-size: 11px; font-weight: 700; margin-right: 6px; }}
    .badge-critical {{ background: rgba(239,68,68,0.2); color: #f87171; }}
    .badge-high {{ background: rgba(245,158,11,0.2); color: #fbbf24; }}
    .badge-medium {{ background: rgba(14,165,233,0.2); color: #38bdf8; }}
    .badge-low {{ background: rgba(100,116,139,0.2); color: #94a3b8; }}
    .fix-hint {{ font-size: 12px; color: #34d399; margin-top: 6px; }}
    .disclaimer {{ font-size: 12px; color: #64748b; font-style: italic; margin-top: 8px; }}
    @media print {{
        body {{ background: #ffffff; color: #0f172a; padding: 0; }}
        .container {{ background: #ffffff; border: none; }}
        .stat-card, .issue-box, th {{ background: #f8fafc; color: #0f172a; border-color: #cbd5e1; }}
        h1, .stat-val {{ color: #0f172a; }}
        h2 {{ color: #2563eb; border-color: #cbd5e1; }}
    }}
</style>
</head>
<body>
<div class="container">
    <h1>CODEPULSE AI  -  PROJECT ANALYSIS REPORT</h1>
    <div class="meta-bar">
        Project: <strong>{esc(project.get('name'))}</strong> &bull;
        Analysis ID: <code>{esc(analysis.get('id'))}</code> &bull;
        Commit SHA: <code>{esc(analysis.get('commit_sha', 'N/A'))}</code> &bull;
        Branch: <code>{esc(analysis.get('branch', 'main'))}</code> &bull;
        Date: {esc(analysis.get('created_at'))}
    </div>

    <h2>1. Project Overview</h2>
    <p>{esc(summary_ai.get('explanation') or project.get('description') or 'Static multi-language repository intelligence report.')}</p>

    <h2>2. Repository Information</h2>
    <p>
        <strong>Source Type:</strong> {esc(project.get('source_type'))} &nbsp;|&nbsp;
        <strong>Full Name:</strong> {esc(repo.get('full_name') or project.get('name'))} &nbsp;|&nbsp;
        <strong>Branch:</strong> {esc(project.get('default_branch', 'main'))} &nbsp;|&nbsp;
        <strong>Commit SHA:</strong> <code>{esc(analysis.get('commit_sha', 'N/A'))}</code>
    </p>

    <h2>3. Technology / Language Distribution</h2>
    <p class="disclaimer">Calculated from detected non-blank source lines of code across repository files.</p>
    <table>
        <thead><tr><th>Language</th><th>Files</th><th>Lines of Code</th><th>Share (%)</th></tr></thead>
        <tbody>{lang_rows}</tbody>
    </table>

    <h2>4. Project Structure &amp; 5. Dependency Overview</h2>
    <div class="grid-4">
        <div class="stat-card"><div class="stat-label">Discovered Files</div><div class="stat-val">{esc(metrics.get('total_files', len(files)))}</div></div>
        <div class="stat-card"><div class="stat-label">Total Lines (LOC)</div><div class="stat-val">{esc(metrics.get('total_lines', 0))}</div></div>
        <div class="stat-card"><div class="stat-label">Module Dependencies</div><div class="stat-val">{esc(metrics.get('dependency_count', 0))}</div></div>
        <div class="stat-card"><div class="stat-label">Circular Loops</div><div class="stat-val">{esc(metrics.get('circular_dependency_count', 0))}</div></div>
    </div>

    <h2>6. Overall Metrics (CodePulse Heuristics)</h2>
    <p class="disclaimer">Note: Scores below are CodePulse heuristic indices derived from static defect density, complexity, and documentation ratios.</p>
    <div class="grid-4">
        <div class="stat-card"><div class="stat-label">Quality Score</div><div class="stat-val">{esc(analysis.get('quality_score', 100))}/100</div></div>
        <div class="stat-card"><div class="stat-label">Security Heuristic</div><div class="stat-val">{esc(analysis.get('security_score', 100))}/100</div></div>
        <div class="stat-card"><div class="stat-label">Maintainability</div><div class="stat-val">{esc(analysis.get('maintainability_score', 100))}/100</div></div>
        <div class="stat-card"><div class="stat-label">Avg Complexity (CC)</div><div class="stat-val">{esc(analysis.get('cyclomatic_complexity', 1.0))}</div></div>
    </div>

    <h2>7. Security &bull; 8. Code Quality &bull; 9. Complexity &bull; 10. Maintainability</h2>
    <p>
        <strong>Security Findings:</strong> {esc(metrics.get('security_count', 0))} &nbsp;|&nbsp;
        <strong>Code Quality Findings:</strong> {esc(metrics.get('quality_count', 0))} &nbsp;|&nbsp;
        <strong>Complexity Findings:</strong> {esc(metrics.get('complexity_count', 0))} &nbsp;|&nbsp;
        <strong>Total Issues:</strong> {esc(len(issues))}
    </p>

    <h2>11. Architecture Observations</h2>
    <p style="white-space: pre-line;">{esc(arch_ai.get('explanation') or 'Static module hierarchy analyzed.')}</p>

    <h2>12. Cross-File Analysis &amp; 13. Integration Analysis</h2>
    <p style="white-space: pre-line;">{esc(integ_ai.get('explanation') or 'Cross-file symbol imports and REST API route boundaries checked statically.')}</p>

    <h2>14. Testing Analysis</h2>
    <p>Detected <strong>{esc(metrics.get('test_file_count', 0))}</strong> test file(s) statically. <em>(Exact line coverage percentages require dynamic test runner instrumentation.)</em></p>

    <h2>15. Critical Findings ({len(crit_issues)})</h2>
    {render_issue_list(crit_issues)}

    <h2>16. High-Priority Findings ({len(high_issues)})</h2>
    {render_issue_list(high_issues)}

    <h2>17. Medium / Low Findings ({len(med_low_issues)})</h2>
    {render_issue_list(med_low_issues[:30])}

    <h2>18. AI Project Assessment &amp; 19. Recommended Action Plan</h2>
    <p style="white-space: pre-line;">{esc(summary_ai.get('recommendation') or '1. Address critical and high-severity security items first.')}</p>

    <h2>20. File-by-File Details ({len(files)} Files)</h2>
    <table>
        <thead><tr><th>File Path</th><th>Language</th><th>LOC</th><th>Complexity (CC)</th><th>Maintainability (MI)</th><th>Issues</th></tr></thead>
        <tbody>{file_rows}</tbody>
    </table>
</div>
</body>
</html>"""
