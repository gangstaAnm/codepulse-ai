"""
Dependency Graph & Cross-Module Analysis for CodePulse AI.
Extracts imports across Python, JavaScript, C/C++, Java, and SQL.
Identifies circular dependencies, coupling hubs, unreferenced modules, and broken internal imports.
"""
import os
import re
from pathlib import Path
from typing import Dict, Any, List, Set

class DependencyGraphBuilder:
    @classmethod
    def build_graph(cls, root_dir: Path, discovered_files: List[Dict[str, Any]]) -> Dict[str, Any]:
        root_dir = Path(root_dir).resolve()
        known_files: Set[str] = {f["file_path"] for f in discovered_files}
        
        # Mapping: file_path -> List of imported file paths / external package names
        graph: Dict[str, List[str]] = {f["file_path"]: [] for f in discovered_files}
        external_dependencies: Set[str] = set()
        unresolved_imports: List[Dict[str, Any]] = []

        for file_info in discovered_files:
            rel_path = file_info["file_path"]
            abs_path = file_info["absolute_path"]
            lang = file_info["language"]

            try:
                with open(abs_path, "r", encoding="utf-8", errors="ignore") as f:
                    content = f.read()
            except Exception:
                continue

            imports = []
            if lang == "python":
                imports = cls._extract_python_imports(content, rel_path, known_files, unresolved_imports, external_dependencies)
            elif lang == "javascript":
                imports = cls._extract_js_imports(content, rel_path, known_files, unresolved_imports, external_dependencies)
            elif lang in ("c", "cpp"):
                imports = cls._extract_c_includes(content, rel_path, known_files, unresolved_imports, external_dependencies)
            elif lang == "java":
                imports = cls._extract_java_imports(content, rel_path, known_files, unresolved_imports, external_dependencies)

            graph[rel_path] = sorted(list(set(imports)))

        # 1. Detect Circular Dependencies (Cycles)
        circular_cycles = cls._find_cycles(graph)

        # 2. Compute Module Coupling Metrics
        in_degrees: Dict[str, int] = {f: 0 for f in known_files}
        out_degrees: Dict[str, int] = {f: len(graph.get(f, [])) for f in known_files}
        for src, targets in graph.items():
            for target in targets:
                if target in in_degrees:
                    in_degrees[target] += 1

        coupling_hotspots = [
            {"file_path": f, "in_degree": in_degrees[f], "out_degree": out_degrees[f], "total_coupling": in_degrees[f] + out_degrees[f]}
            for f in sorted(known_files, key=lambda x: in_degrees[x] + out_degrees[x], reverse=True)
            if (in_degrees[f] + out_degrees[f]) > 0
        ][:10]

        unreferenced_files = [f for f in known_files if in_degrees[f] == 0 and not f.startswith("tests/") and not f.startswith("test_")]

        return {
            "graph": graph,
            "external_dependencies": sorted(list(external_dependencies)),
            "circular_dependencies": circular_cycles,
            "circular_count": len(circular_cycles),
            "unresolved_imports": unresolved_imports,
            "coupling_hotspots": coupling_hotspots,
            "unreferenced_files": unreferenced_files[:15],
            "total_dependencies": sum(len(v) for v in graph.values())
        }

    # --- Language Specific Import Extractors ---
    @staticmethod
    def _extract_python_imports(
        code: str,
        current_file: str,
        known_files: Set[str],
        unresolved: List[Dict[str, Any]],
        external: Set[str]
    ) -> List[str]:
        resolved: List[str] = []
        # Matches: 'import foo.bar' or 'from foo.bar import baz'
        import_lines = re.findall(r'^\s*(?:from\s+([a-zA-Z0-9_\.]+)\s+import|import\s+([a-zA-Z0-9_,\s\.]+))', code, re.MULTILINE)
        
        for from_mod, imp_mod in import_lines:
            raw_mod = (from_mod or imp_mod).strip()
            # Split comma separated imports
            for single in raw_mod.split(","):
                mod = single.strip().split()[0]
                if not mod:
                    continue

                # Check if it matches an internal project file
                possible_paths = [
                    mod.replace(".", "/") + ".py",
                    mod.replace(".", "/") + "/__init__.py",
                    os.path.join(os.path.dirname(current_file), mod.replace(".", "/")).replace("\\", "/") + ".py",
                    os.path.join(os.path.dirname(current_file), mod.replace(".", "/"), "__init__.py").replace("\\", "/")
                ]

                matched = next((p for p in possible_paths if p in known_files), None)
                if matched and matched != current_file:
                    resolved.append(matched)
                else:
                    # External or standard library package
                    top_pkg = mod.split(".")[0]
                    if top_pkg not in ("os", "sys", "re", "json", "time", "math", "typing", "collections", "datetime", "uuid", "pathlib", "shutil", "tempfile", "subprocess"):
                        external.add(top_pkg)

        return resolved

    @staticmethod
    def _extract_js_imports(
        code: str,
        current_file: str,
        known_files: Set[str],
        unresolved: List[Dict[str, Any]],
        external: Set[str]
    ) -> List[str]:
        resolved: List[str] = []
        # Matches: import ... from './foo' or require('./foo')
        js_imports = re.findall(r'(?:import\s+.*?from\s+[\'"](.*?)[\'"]|require\s*\(\s*[\'"](.*?)[\'"]\s*\))', code)

        curr_dir = os.path.dirname(current_file)
        for imp_a, imp_b in js_imports:
            imp_path = imp_a or imp_b
            if not imp_path:
                continue

            if imp_path.startswith("."):
                # Relative internal import
                norm_base = os.path.normpath(os.path.join(curr_dir, imp_path)).replace("\\", "/")
                possible = [
                    norm_base,
                    norm_base + ".js",
                    norm_base + ".jsx",
                    norm_base + ".ts",
                    norm_base + ".tsx",
                    norm_base + "/index.js",
                    norm_base + "/index.jsx"
                ]
                matched = next((p for p in possible if p in known_files), None)
                if matched and matched != current_file:
                    resolved.append(matched)
                else:
                    unresolved.append({
                        "source_file": current_file,
                        "import_target": imp_path,
                        "language": "javascript",
                        "reason": f"Import path '{imp_path}' could not be statically resolved to any project file."
                    })
            else:
                top_pkg = imp_path.split("/")[0]
                if top_pkg not in ("react", "react-dom", "fs", "path", "http", "express"):
                    external.add(top_pkg)

        return resolved

    @staticmethod
    def _extract_c_includes(
        code: str,
        current_file: str,
        known_files: Set[str],
        unresolved: List[Dict[str, Any]],
        external: Set[str]
    ) -> List[str]:
        resolved: List[str] = []
        # Matches: #include "header.h"
        includes = re.findall(r'#include\s+["<](.*?)[">]', code)
        curr_dir = os.path.dirname(current_file)

        for inc in includes:
            if inc.endswith((".h", ".hpp", ".c", ".cpp")):
                possible = [
                    inc,
                    os.path.normpath(os.path.join(curr_dir, inc)).replace("\\", "/"),
                    "include/" + inc
                ]
                matched = next((p for p in possible if p in known_files), None)
                if matched and matched != current_file:
                    resolved.append(matched)

        return resolved

    @staticmethod
    def _extract_java_imports(
        code: str,
        current_file: str,
        known_files: Set[str],
        unresolved: List[Dict[str, Any]],
        external: Set[str]
    ) -> List[str]:
        resolved: List[str] = []
        imports = re.findall(r'^\s*import\s+([a-zA-Z0-9_\.]+);', code, re.MULTILINE)
        for imp in imports:
            target_file = imp.replace(".", "/") + ".java"
            matched = next((f for f in known_files if f.endswith(os.path.basename(target_file))), None)
            if matched and matched != current_file:
                resolved.append(matched)
            else:
                top_pkg = imp.split(".")[0]
                if top_pkg not in ("java", "javax", "org", "com"):
                    external.add(top_pkg)
        return resolved

    # --- Cycle Detection (DFS) ---
    @classmethod
    def _find_cycles(cls, graph: Dict[str, List[str]]) -> List[List[str]]:
        cycles = []
        visited = set()
        recursion_stack = []

        def dfs(node: str):
            visited.add(node)
            recursion_stack.append(node)

            for neighbor in graph.get(node, []):
                if neighbor in recursion_stack:
                    # Cycle detected!
                    idx = recursion_stack.index(neighbor)
                    cycle = recursion_stack[idx:] + [neighbor]
                    if cycle not in cycles and len(cycle) > 2:
                        cycles.append(cycle)
                elif neighbor not in visited and neighbor in graph:
                    dfs(neighbor)

            recursion_stack.pop()

        for n in list(graph.keys()):
            if n not in visited:
                dfs(n)

        return cycles[:10]  # Return up to 10 distinct circular cycles
