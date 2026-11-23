"""
Project Importer for CodePulse AI.
Handles secure ZIP extraction with path-traversal protection and GitHub repository cloning/downloading.
Enforces size limits, exclusion filters, and resource quotas.
"""
import os
import shutil
import zipfile
import uuid
import requests
from pathlib import Path
from typing import Optional, Tuple, Set, Union
from config import Config

EXCLUDED_DIRECTORIES: Set[str] = {
    ".git", ".github", ".vscode", ".idea", "__pycache__", "node_modules",
    "venv", ".venv", "env", ".env", "build", "dist", "target", "bin", "obj",
    ".pytest_cache", ".mypy_cache", ".tox", "coverage", ".next", ".nuxt",
    ".cache", "tmp", "temp", "vendor", "Pods"
}

EXCLUDED_EXTENSIONS: Set[str] = {
    ".pyc", ".pyo", ".pyd", ".exe", ".dll", ".so", ".dylib", ".class",
    ".jar", ".war", ".zip", ".tar", ".gz", ".7z", ".rar", ".png", ".jpg",
    ".jpeg", ".gif", ".ico", ".svg", ".mp4", ".mp3", ".pdf", ".docx",
    ".db", ".sqlite", ".sqlite3", ".log", ".lock"
}

class ProjectImporter:
    MAX_PROJECT_SIZE_MB = int(os.getenv("MAX_PROJECT_SIZE_MB", 50))
    MAX_PROJECT_FILES = int(os.getenv("MAX_PROJECT_FILES", 1000))
    MAX_FILE_SIZE_MB = int(os.getenv("MAX_FILE_SIZE_MB", 2))

    @classmethod
    def create_sandbox(cls) -> Path:
        """Creates an isolated temporary extraction workspace."""
        box_id = f"repo_box_{uuid.uuid4().hex[:10]}"
        sandbox = Config.TEMP_DIR / box_id
        sandbox.mkdir(parents=True, exist_ok=True)
        return sandbox

    @classmethod
    def extract_zip(cls, zip_file_path: Union[str, Path], target_dir: Path) -> Tuple[bool, str, int]:
        """
        Extracts a ZIP archive with strict Path Traversal Protection (Zip Slip Guard).
        Returns: (success, error_message, file_count)
        """
        target_dir = Path(target_dir).resolve()
        target_dir.mkdir(parents=True, exist_ok=True)

        if not os.path.exists(zip_file_path):
            return False, "ZIP file does not exist", 0

        # Check total ZIP size
        size_mb = os.path.getsize(zip_file_path) / (1024 * 1024)
        if size_mb > cls.MAX_PROJECT_SIZE_MB:
            return False, f"ZIP archive exceeds maximum allowed size of {cls.MAX_PROJECT_SIZE_MB}MB", 0

        file_count = 0
        try:
            with zipfile.ZipFile(zip_file_path, "r") as zf:
                for member in zf.infolist():
                    # 1. Path Traversal Guard: verify member path stays inside target_dir
                    member_path = Path(member.filename)
                    dest_path = (target_dir / member_path).resolve()
                    if not str(dest_path).startswith(str(target_dir)):
                        return False, f"Security Violation: Path traversal detected in archive entry '{member.filename}'", 0

                    # 2. Skip excluded directories
                    parts = member_path.parts
                    if any(part in EXCLUDED_DIRECTORIES for part in parts):
                        continue

                    # 3. File size limit
                    if member.file_size > (cls.MAX_FILE_SIZE_MB * 1024 * 1024):
                        continue

                    if not member.is_dir():
                        file_count += 1
                        if file_count > cls.MAX_PROJECT_FILES:
                            return False, f"Project exceeds maximum allowed file limit of {cls.MAX_PROJECT_FILES} files.", file_count
                        zf.extract(member, target_dir)

            # If the ZIP extracted into a single root folder, find the real root
            extracted_items = [p for p in target_dir.iterdir() if p.name not in EXCLUDED_DIRECTORIES]
            if len(extracted_items) == 1 and extracted_items[0].is_dir():
                real_root = extracted_items[0]
                for item in real_root.iterdir():
                    shutil.move(str(item), str(target_dir))
                shutil.rmtree(str(real_root), ignore_errors=True)

            return True, "", file_count

        except zipfile.BadZipFile:
            return False, "Invalid or corrupted ZIP archive.", 0
        except Exception as e:
            return False, f"Extraction failed: {str(e)}", 0

    @classmethod
    def import_github_repo(
        cls,
        owner: str,
        repo: str,
        branch: str = "main",
        github_token: Optional[str] = None,
        target_dir: Optional[Path] = None
    ) -> Tuple[bool, str, Path, str]:
        """
        Fetches repository archive from GitHub API or public tarball/zipball.
        Returns: (success, error_message, target_directory, commit_sha)
        """
        sandbox = target_dir or cls.create_sandbox()
        headers = {"Accept": "application/vnd.github.v3+json", "User-Agent": "CodePulse-AI"}
        if github_token:
            headers["Authorization"] = f"Bearer {github_token}"

        # 1. Get latest commit SHA on branch
        commit_sha = f"sha_{uuid.uuid4().hex[:7]}"
        try:
            commit_url = f"https://api.github.com/repos/{owner}/{repo}/commits/{branch}"
            resp = requests.get(commit_url, headers=headers, timeout=10)
            if resp.status_code == 200:
                commit_sha = resp.json().get("sha", commit_sha)[:7]
        except Exception:
            pass

        # 2. Download zipball
        zip_url = f"https://api.github.com/repos/{owner}/{repo}/zipball/{branch}"
        temp_zip = sandbox / "repo_download.zip"
        try:
            with requests.get(zip_url, headers=headers, stream=True, timeout=20) as r:
                if r.status_code == 404:
                    return False, f"Repository '{owner}/{repo}' or branch '{branch}' not found or inaccessible.", sandbox, ""
                elif r.status_code == 401:
                    return False, "GitHub authentication token expired or unauthorized.", sandbox, ""
                elif r.status_code != 200:
                    return False, f"GitHub API error (HTTP {r.status_code}): Could not retrieve repository.", sandbox, ""

                with open(temp_zip, "wb") as f:
                    for chunk in r.iter_content(chunk_size=65536):
                        f.write(chunk)

            # 3. Extract downloaded zip safely
            extract_target = sandbox / "source"
            success, err, file_count = cls.extract_zip(temp_zip, extract_target)
            if temp_zip.exists():
                os.remove(temp_zip)

            if not success:
                return False, err, sandbox, ""

            return True, "", extract_target, commit_sha

        except requests.Timeout:
            return False, "GitHub repository download timed out.", sandbox, ""
        except Exception as e:
            return False, f"Failed to import GitHub repository: {str(e)}", sandbox, ""
