"""
Hierarchical AI Project Intelligence Engine for CodePulse AI.
Analyzes structured repository summaries (architecture, dependencies, critical issues, metrics)
to produce executive project-level insights, risk prioritizations, and remediation roadmaps.
"""
import json
from typing import Dict, Any, List, Optional
from config import Config

class ProjectAIEngine:
    @classmethod
    def generate_project_intelligence(
        cls,
        project_name: str,
        discovery_data: Dict[str, Any],
        dependency_data: Dict[str, Any],
        cross_file_issues: List[Dict[str, Any]],
        critical_issues: List[Dict[str, Any]],
        metrics_summary: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Produces Mode B Project Intelligence summary.
        """
        # 1. Check if Gemini LLM is configured
        api_key = Config.GEMINI_API_KEY
        if api_key:
            try:
                import google.generativeai as genai
                genai.configure(api_key=api_key)
                model = genai.GenerativeModel("gemini-1.5-flash")

                prompt = cls._build_prompt(
                    project_name, discovery_data, dependency_data,
                    cross_file_issues, critical_issues, metrics_summary
                )

                response = model.generate_content(prompt)
                raw_text = response.text.strip()
                parsed = cls._parse_llm_response(raw_text)
                if parsed:
                    return parsed
            except Exception:
                pass

        # 2. High-precision Structured Deterministic Fallback Engine
        return cls._generate_heuristic_project_summary(
            project_name, discovery_data, dependency_data,
            cross_file_issues, critical_issues, metrics_summary
        )

    @classmethod
    def _build_prompt(
        cls,
        name: str,
        disc: Dict[str, Any],
        dep: Dict[str, Any],
        cross_issues: List[Dict[str, Any]],
        crit_issues: List[Dict[str, Any]],
        metrics: Dict[str, Any]
    ) -> str:
        lang_dist = disc.get("language_distribution", {})
        top_langs = ", ".join([f"{k} ({v.get('percentage', 0)}%)" for k, v in lang_dist.items()])
        circ_count = dep.get("circular_count", 0)

        return f"""
You are the Lead Software Architect at CodePulse AI. Provide an executive technical project evaluation for the repository '{name}'.

PROJECT METADATA:
- Total Files: {disc.get('total_files', 0)}
- Total Lines of Code: {disc.get('total_lines_of_code', 0)}
- Primary Languages: {top_langs or 'Multi-Language'}
- Modules / Directories: {', '.join(disc.get('modules', [])[:8])}
- Detected Configs: {', '.join(disc.get('config_files', []))}
- Detected Test Files: {len(disc.get('test_files', []))}
- Circular Dependencies: {circ_count} detected
- Total Quality Score: {metrics.get('quality_score', 100)}/100
- Security Risk Rating: {metrics.get('security_score', 100)}/100

CRITICAL & SECURITY FINDINGS ({len(crit_issues)}):
{json.dumps([{'file': i.get('file_path'), 'rule': i.get('rule'), 'msg': i.get('message')} for i in crit_issues[:6]], indent=2)}

CROSS-FILE INTEGRATION FINDINGS ({len(cross_issues)}):
{json.dumps([{'src': i.get('source_file'), 'target': i.get('target_file'), 'msg': i.get('message')} for i in cross_issues[:4]], indent=2)}

INSTRUCTIONS:
Respond in JSON format with these exact keys:
{{
  "project_overview": "Brief description of the repository architecture and purpose based on static evidence.",
  "major_risks": ["Risk 1", "Risk 2"],
  "architecture_observations": ["Observation 1", "Observation 2"],
  "security_concerns": ["Concern 1", "Concern 2"],
  "maintainability_concerns": ["Concern 1", "Concern 2"],
  "integration_concerns": ["Concern 1", "Concern 2"],
  "recommended_action_plan": ["Priority 1", "Priority 2", "Priority 3"]
}}
"""

    @classmethod
    def _parse_llm_response(cls, text: str) -> Optional[Dict[str, Any]]:
        try:
            if "```json" in text:
                text = text.split("```json")[1].split("```")[0].strip()
            elif "```" in text:
                text = text.split("```")[1].split("```")[0].strip()
            data = json.loads(text)
            if "project_overview" in data and "recommended_action_plan" in data:
                return data
        except Exception:
            pass
        return None

    @classmethod
    def _generate_heuristic_project_summary(
        cls,
        name: str,
        disc: Dict[str, Any],
        dep: Dict[str, Any],
        cross_issues: List[Dict[str, Any]],
        crit_issues: List[Dict[str, Any]],
        metrics: Dict[str, Any]
    ) -> Dict[str, Any]:
        lang_dist = disc.get("language_distribution", {})
        top_langs = sorted(lang_dist.keys(), key=lambda k: lang_dist[k].get("lines_of_code", 0), reverse=True)
        primary_lang = top_langs[0].capitalize() if top_langs else "Multi-Language"

        total_files = disc.get("total_files", 0)
        circ_count = dep.get("circular_count", 0)
        hotspots = dep.get("coupling_hotspots", [])
        tests_count = len(disc.get("test_files", []))

        # Overview
        overview = f"The repository '{name}' is a {primary_lang}-centric project containing {total_files} discovered source files across {len(disc.get('modules', []))} modules. It features structural interfaces across {', '.join(top_langs[:3])}."

        # Risks
        risks = []
        if crit_issues:
            risks.append(f"Identified {len(crit_issues)} critical/security finding(s) that require remediation before production deployment.")
        if circ_count > 0:
            risks.append(f"Detected {circ_count} circular dependency loop(s) that could cause runtime recursion or tight coupling.")
        if tests_count == 0:
            risks.append("No automated test suites were statically identified in the codebase.")
        if not risks:
            risks.append("No high-severity architectural bottlenecks or critical security breaches detected.")

        # Architecture
        arch = [
            f"Module distribution spans {len(disc.get('modules', []))} distinct directories with {dep.get('total_dependencies', 0)} inter-file relationships.",
            f"Configuration manifests detected: {', '.join(disc.get('config_files', [])) or 'None standard'}."
        ]
        if hotspots:
            arch.append(f"Top architectural coupling hotspot: '{hotspots[0]['file_path']}' with {hotspots[0]['total_coupling']} connected references.")

        # Security
        sec = []
        for c in crit_issues[:3]:
            sec.append(f"{c.get('rule', 'Defect')}: {c.get('message', '')} in '{c.get('file_path', 'unknown')}'.")
        if not sec:
            sec.append("Static vulnerability scanner found zero critical OWASP/memory corruption vulnerabilities.")

        # Maintainability
        maint = [
            f"Overall Maintainability Score: {metrics.get('maintainability_score', 100)}/100 (CodePulse Heuristic).",
            f"Average Cyclomatic Complexity: {metrics.get('cyclomatic_complexity', 1.0)}."
        ]

        # Integration
        integ = []
        for ci in cross_issues[:3]:
            integ.append(ci.get("message", "Potential cross-file interface mismatch."))
        if not integ:
            integ.append("All statically analyzed internal imports and symbols resolved consistently.")

        # Action Plan
        plan = []
        if crit_issues:
            plan.append(f"1. Remediate {len(crit_issues)} Critical & High severity security findings.")
        if circ_count > 0:
            plan.append("2. Refactor identified circular dependency loops by extracting shared interfaces.")
        if tests_count == 0:
            plan.append("3. Implement unit and integration test suites in a dedicated 'tests/' directory.")
        plan.append("4. Review code maintainability index and refactor high-complexity functions.")

        return {
            "project_overview": overview,
            "major_risks": risks,
            "architecture_observations": arch,
            "security_concerns": sec,
            "maintainability_concerns": maint,
            "integration_concerns": integ,
            "recommended_action_plan": plan
        }
