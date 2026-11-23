"""
Project Discovery Engine for CodePulse AI.
Performs a fast discovery pass across repository files, directories, modules, configuration files, and test files.
Computes language distribution percentages based on lines of code and file count.
"""
import os
from pathlib import Path
from typing import Dict, Any, List, Set
from project_analysis.importer import EXCLUDED_DIRECTORIES, EXCLUDED_EXTENSIONS

LANGUAGE_EXTENSIONS: Dict[str, str] = {
    ".py": "python",
    ".js": "javascript",
    ".jsx": "javascript",
    ".ts": "javascript",
    ".tsx": "javascript",
    ".c": "c",
    ".h": "c",
    ".cpp": "cpp",
    ".hpp": "cpp",
    ".cc": "cpp",
    ".cxx": "cpp",
    ".java": "java",
    ".sql": "sql",
    ".html": "html",
    ".css": "css",
    ".json": "json",
    ".md": "markdown",
    ".yml": "yaml",
    ".yaml": "yaml",
    ".xml": "xml"
}

CONFIG_FILES: Set[str] = {
    "requirements.txt", "pyproject.toml", "setup.py", "package.json", "package-lock.json",
    "pom.xml", "build.gradle", "CMakeLists.txt", "Makefile", "Dockerfile", "docker-compose.yml",
    ".env.example", "tsconfig.json", "webpack.config.js"
}

class ProjectDiscovery:
    @classmethod
    def discover(cls, root_dir: Path) -> Dict[str, Any]:
        """
        Scans root_dir and builds complete metadata discovery tree.
        """
        root_dir = Path(root_dir).resolve()
        files_by_lang: Dict[str, List[Dict[str, Any]]] = {}
        all_files: List[Dict[str, Any]] = []
        modules: Set[str] = set()
        test_files: List[str] = []
        config_detected: List[str] = []
        total_loc = 0
        total_bytes = 0

        for current_root, dirs, files in os.walk(root_dir):
            # Prune excluded directories in-place
            dirs[:] = [d for d in dirs if d not in EXCLUDED_DIRECTORIES and not d.startswith(".")]

            rel_root = os.path.relpath(current_root, root_dir)
            if rel_root != ".":
                modules.add(rel_root.replace("\\", "/"))

            for filename in files:
                ext = os.path.splitext(filename)[1].lower()
                if ext in EXCLUDED_EXTENSIONS or filename.startswith("."):
                    continue

                full_path = Path(current_root) / filename
                rel_path = str(full_path.relative_to(root_dir)).replace("\\", "/")

                # Detect config files
                if filename in CONFIG_FILES:
                    config_detected.append(rel_path)

                # Detect test files
                if "test" in rel_path.lower() or filename.startswith("test_") or filename.endswith("_test.py") or filename.endswith(".test.js") or filename.endswith(".spec.js"):
                    test_files.append(rel_path)

                lang = LANGUAGE_EXTENSIONS.get(ext, "unknown")
                file_size = os.path.getsize(full_path)
                total_bytes += file_size

                # Count Lines of Code safely
                loc = 0
                try:
                    with open(full_path, "r", encoding="utf-8", errors="ignore") as f:
                        loc = sum(1 for line in f if line.strip())
                except Exception:
                    pass

                total_loc += loc

                file_info = {
                    "file_path": rel_path,
                    "absolute_path": str(full_path),
                    "filename": filename,
                    "language": lang,
                    "extension": ext,
                    "file_size": file_size,
                    "lines_of_code": loc,
                    "is_test": rel_path in test_files,
                    "is_config": rel_path in config_detected
                }

                all_files.append(file_info)
                if lang not in files_by_lang:
                    files_by_lang[lang] = []
                files_by_lang[lang].append(file_info)

        # Compute Language Distribution
        lang_distribution: Dict[str, Dict[str, Any]] = {}
        for lang, flist in files_by_lang.items():
            if lang in ("unknown", "markdown"):
                continue
            lang_loc = sum(f["lines_of_code"] for f in flist)
            lang_bytes = sum(f["file_size"] for f in flist)
            pct = round((lang_loc / max(1, total_loc)) * 100, 1) if total_loc > 0 else 0.0
            lang_distribution[lang] = {
                "file_count": len(flist),
                "lines_of_code": lang_loc,
                "percentage": pct,
                "bytes": lang_bytes
            }

        # Build Directory Tree structure
        tree = cls._build_tree(all_files)

        return {
            "root_path": str(root_dir),
            "total_files": len(all_files),
            "total_lines_of_code": total_loc,
            "total_bytes": total_bytes,
            "modules": sorted(list(modules)),
            "language_distribution": lang_distribution,
            "test_files": test_files,
            "config_files": config_detected,
            "files": all_files,
            "tree": tree
        }

    @staticmethod
    def _build_tree(file_list: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Converts flat file list into hierarchical directory tree dict."""
        root: Dict[str, Any] = {"name": "root", "type": "directory", "children": {}}
        for f in file_list:
            parts = f["file_path"].split("/")
            current = root
            for idx, part in enumerate(parts):
                is_leaf = (idx == len(parts) - 1)
                if is_leaf:
                    current["children"][part] = {
                        "name": part,
                        "type": "file",
                        "path": f["file_path"],
                        "language": f["language"],
                        "lines_of_code": f["lines_of_code"],
                        "is_test": f["is_test"]
                    }
                else:
                    if part not in current["children"]:
                        current["children"][part] = {
                            "name": part,
                            "type": "directory",
                            "children": {}
                        }
                    current = current["children"][part]
        return root
