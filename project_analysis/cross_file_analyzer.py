"""
Cross-File Integration & Interface Consistency Analyzer for CodePulse AI.
Detects:
1. Missing exported functions/classes across imported files.
2. REST API route mismatches between Frontend (fetch/axios) and Backend (@app.route).
3. Cross-language interface boundaries (React -> Flask/Node -> SQL).
"""
import re
from pathlib import Path
from typing import Dict, Any, List, Set

class CrossFileAnalyzer:
    @classmethod
    def analyze(cls, root_dir: Path, discovered_files: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        root_dir = Path(root_dir).resolve()
        integration_issues: List[Dict[str, Any]] = []

        # 1. Map files to exported symbols (functions, classes, variables)
        file_exports: Dict[str, Set[str]] = {}
        file_contents: Dict[str, str] = {}
        frontend_api_calls: List[Dict[str, Any]] = []
        backend_api_routes: List[Dict[str, Any]] = []

        for f in discovered_files:
            rel_path = f["file_path"]
            abs_path = f["absolute_path"]
            lang = f["language"]

            try:
                with open(abs_path, "r", encoding="utf-8", errors="ignore") as file_obj:
                    content = file_obj.read()
                    file_contents[rel_path] = content
            except Exception:
                continue

            symbols = cls._extract_exported_symbols(content, lang)
            file_exports[rel_path] = symbols

            # Collect API routes & client calls
            if lang == "javascript":
                # Matches: fetch('/api/...'), axios.get('/api/...'), axios.post('/api/...')
                calls = re.findall(r'(?:fetch|axios\.(?:get|post|put|delete))\s*\(\s*[\'"`](\/api\/[^\'"`\s\?]+)', content)
                for c in calls:
                    frontend_api_calls.append({"file": rel_path, "route": c.split("?")[0]})

            elif lang == "python":
                # Matches: @app.route('/api/...'), @bp.route('/api/...')
                routes = re.findall(r'@(?:app|bp|api_bp|[a-zA-Z_]+)\.route\s*\(\s*[\'"](\/[^\'"]+)', content)
                for r in routes:
                    backend_api_routes.append({"file": rel_path, "route": r.split("<")[0].rstrip("/")})

        # 2. Check Symbol Import Consistency across Python files
        for rel_path, content in file_contents.items():
            if rel_path.endswith(".py"):
                # Matches: from path.module import symbol_a, symbol_b
                from_imports = re.findall(r'^\s*from\s+([a-zA-Z0-9_\.]+)\s+import\s+([a-zA-Z0-9_,\s\*]+)', content, re.MULTILINE)
                for mod, syms in from_imports:
                    if "*" in syms:
                        continue
                    mod_path = mod.replace(".", "/") + ".py"
                    if mod_path in file_exports:
                        exported = file_exports[mod_path]
                        for sym in syms.split(","):
                            sym_name = sym.strip().split()[0]
                            if sym_name and sym_name not in exported and len(exported) > 0:
                                integration_issues.append({
                                    "source_file": rel_path,
                                    "target_file": mod_path,
                                    "symbol": sym_name,
                                    "category": "integration",
                                    "severity": "HIGH",
                                    "message": f"Potential integration mismatch: '{rel_path}' imports '{sym_name}' from '{mod_path}', but '{sym_name}' does not appear in '{mod_path}' definitions.",
                                    "suggested_fix": f"Verify whether '{sym_name}' was renamed or removed in '{mod_path}'."
                                })

        # 3. Check Frontend-to-Backend REST Endpoint Alignment
        if frontend_api_calls and backend_api_routes:
            known_backend_routes = {r["route"] for r in backend_api_routes}
            for call in frontend_api_calls:
                call_route = call["route"]
                # Look for matching prefix or route
                has_match = any(
                    call_route == br or call_route.startswith(br) or br.startswith(call_route)
                    for br in known_backend_routes
                )
                if not has_match:
                    integration_issues.append({
                        "source_file": call["file"],
                        "target_file": "Backend API",
                        "symbol": call_route,
                        "category": "integration",
                        "severity": "MEDIUM",
                        "message": f"Potential API route inconsistency: Frontend file '{call['file']}' calls '{call_route}', but no matching Flask route was statically detected in backend files.",
                        "suggested_fix": "Verify endpoint URL or ensure the corresponding backend blueprint route exists."
                    })

        return integration_issues

    @staticmethod
    def _extract_exported_symbols(code: str, language: str) -> Set[str]:
        symbols: Set[str] = set()
        if language == "python":
            # def foo, class Bar, VAR = ...
            funcs = re.findall(r'^\s*def\s+([a-zA-Z_]\w*)\s*\(', code, re.MULTILINE)
            classes = re.findall(r'^\s*class\s+([a-zA-Z_]\w*)', code, re.MULTILINE)
            symbols.update(funcs)
            symbols.update(classes)
        elif language == "javascript":
            # export function foo, export const bar, function foo, class Bar
            exports = re.findall(r'export\s+(?:default\s+)?(?:function|class|const|let|var)\s+([a-zA-Z_]\w*)', code)
            funcs = re.findall(r'function\s+([a-zA-Z_]\w*)\s*\(', code)
            symbols.update(exports)
            symbols.update(funcs)
        return symbols
