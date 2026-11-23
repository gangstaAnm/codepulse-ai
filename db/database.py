"""
Database Connection & Persistence Adapter for CodePulse AI.
Supports Supabase Cloud (PostgreSQL) and Local SQLite Development with 100% schema alignment.
"""
import os
import sqlite3
from typing import Dict, Any, List, Optional, Tuple
from config import Config

class DatabaseAdapter:
    _instance = None

    def __init__(self):
        self.supabase_url = os.getenv("SUPABASE_URL", "").strip()
        self.supabase_key = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "").strip() or os.getenv("SUPABASE_ANON_KEY", "").strip()
        self.db_path = Config.DB_PATH
        self.use_supabase = bool(self.supabase_url and self.supabase_key)
        self.supabase_client = None

        if self.use_supabase:
            try:
                # Attempt to initialize supabase-py if installed
                import supabase
                self.supabase_client = supabase.create_client(self.supabase_url, self.supabase_key)
            except Exception as e:
                # Fallback to direct REST or local DB if package unavailable
                pass

        # Always initialize local SQLite schema for offline development, mock users & tests
        self._init_sqlite_schema()

    @classmethod
    def get_instance(cls) -> "DatabaseAdapter":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def _get_connection(self) -> sqlite3.Connection:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(self.db_path), timeout=30.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        return conn

    def _init_sqlite_schema(self):
        """Initializes exact mirrored schema in SQLite for local resilience."""
        with self._get_connection() as conn:
            conn.executescript("""
            CREATE TABLE IF NOT EXISTS profiles (
                id TEXT PRIMARY KEY,
                full_name TEXT,
                username TEXT,
                avatar_url TEXT,
                primary_email TEXT UNIQUE NOT NULL,
                role TEXT DEFAULT 'developer',
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS user_credentials (
                user_id TEXT PRIMARY KEY REFERENCES profiles(id) ON DELETE CASCADE,
                password_hash TEXT NOT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS password_history (
                id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
                password_hash TEXT NOT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            );
            CREATE INDEX IF NOT EXISTS idx_pwd_hist_user ON password_history(user_id, created_at DESC);

            CREATE TABLE IF NOT EXISTS email_otps (
                id TEXT PRIMARY KEY,
                email TEXT NOT NULL,
                purpose TEXT NOT NULL,
                otp_code TEXT NOT NULL,
                expires_at TEXT NOT NULL,
                consumed INTEGER DEFAULT 0,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            );
            CREATE INDEX IF NOT EXISTS idx_email_otps_lookup ON email_otps(email, purpose, consumed);

            CREATE TABLE IF NOT EXISTS connected_accounts (
                id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
                provider TEXT NOT NULL,
                provider_user_id TEXT NOT NULL,
                provider_email TEXT,
                provider_username TEXT,
                avatar_url TEXT,
                access_token TEXT,
                refresh_token TEXT,
                token_expiry TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(provider, provider_user_id)
            );

            CREATE TABLE IF NOT EXISTS projects (
                id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
                name TEXT NOT NULL,
                description TEXT,
                source_type TEXT NOT NULL,
                default_branch TEXT DEFAULT 'main',
                repository_url TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
                last_analyzed_at TEXT
            );

            CREATE TABLE IF NOT EXISTS repositories (
                id TEXT PRIMARY KEY,
                project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
                provider TEXT DEFAULT 'github',
                external_repository_id TEXT,
                owner TEXT NOT NULL,
                name TEXT NOT NULL,
                full_name TEXT NOT NULL,
                description TEXT,
                default_branch TEXT DEFAULT 'main',
                visibility TEXT DEFAULT 'public',
                html_url TEXT,
                last_imported_commit_sha TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS analyses (
                id TEXT PRIMARY KEY,
                project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
                user_id TEXT NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
                status TEXT NOT NULL DEFAULT 'queued',
                commit_sha TEXT,
                branch TEXT,
                total_files INTEGER DEFAULT 0,
                total_issues INTEGER DEFAULT 0,
                quality_score REAL,
                maintainability_score REAL,
                security_score REAL,
                cyclomatic_complexity REAL,
                error_message TEXT,
                started_at TEXT DEFAULT CURRENT_TIMESTAMP,
                completed_at TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS analysis_files (
                id TEXT PRIMARY KEY,
                analysis_id TEXT NOT NULL REFERENCES analyses(id) ON DELETE CASCADE,
                file_path TEXT NOT NULL,
                language TEXT NOT NULL,
                file_size INTEGER DEFAULT 0,
                lines_of_code INTEGER DEFAULT 0,
                cyclomatic_complexity REAL DEFAULT 1.0,
                maintainability_index REAL DEFAULT 100.0,
                issue_count INTEGER DEFAULT 0,
                status TEXT DEFAULT 'analyzed',
                error_message TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS issues (
                id TEXT PRIMARY KEY,
                analysis_id TEXT NOT NULL REFERENCES analyses(id) ON DELETE CASCADE,
                analysis_file_id TEXT REFERENCES analysis_files(id) ON DELETE CASCADE,
                issue_code TEXT,
                tool TEXT NOT NULL,
                rule TEXT NOT NULL,
                severity TEXT NOT NULL,
                category TEXT NOT NULL,
                message TEXT NOT NULL,
                line INTEGER DEFAULT 1,
                column_num INTEGER DEFAULT 0,
                confidence REAL DEFAULT 1.0,
                source_snippet TEXT,
                suggested_fix TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS ai_results (
                id TEXT PRIMARY KEY,
                analysis_id TEXT NOT NULL REFERENCES analyses(id) ON DELETE CASCADE,
                issue_id TEXT REFERENCES issues(id) ON DELETE SET NULL,
                result_type TEXT NOT NULL,
                explanation TEXT,
                impact TEXT,
                priority TEXT,
                recommendation TEXT,
                fixed_code TEXT,
                confidence REAL DEFAULT 1.0,
                model TEXT DEFAULT 'gemini-1.5-flash',
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS project_metrics (
                id TEXT PRIMARY KEY,
                analysis_id TEXT NOT NULL UNIQUE REFERENCES analyses(id) ON DELETE CASCADE,
                total_files INTEGER DEFAULT 0,
                total_lines INTEGER DEFAULT 0,
                language_distribution TEXT DEFAULT '{}',
                critical_count INTEGER DEFAULT 0,
                high_count INTEGER DEFAULT 0,
                medium_count INTEGER DEFAULT 0,
                low_count INTEGER DEFAULT 0,
                security_count INTEGER DEFAULT 0,
                quality_count INTEGER DEFAULT 0,
                complexity_count INTEGER DEFAULT 0,
                test_file_count INTEGER DEFAULT 0,
                dependency_count INTEGER DEFAULT 0,
                circular_dependency_count INTEGER DEFAULT 0,
                quality_score REAL DEFAULT 100.0,
                maintainability_score REAL DEFAULT 100.0,
                security_score REAL DEFAULT 100.0,
                cyclomatic_complexity REAL DEFAULT 1.0,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS reports (
                id TEXT PRIMARY KEY,
                project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
                analysis_id TEXT NOT NULL REFERENCES analyses(id) ON DELETE CASCADE,
                report_type TEXT NOT NULL,
                storage_path TEXT,
                format TEXT DEFAULT 'html',
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            );
            """)

    # Generic Query Helpers
    def execute(self, query: str, params: Tuple = ()) -> sqlite3.Cursor:
        with self._get_connection() as conn:
            return conn.execute(query, params)

    def fetchone(self, query: str, params: Tuple = ()) -> Optional[Dict[str, Any]]:
        with self._get_connection() as conn:
            cursor = conn.execute(query, params)
            row = cursor.fetchone()
            return dict(row) if row else None

    def fetchall(self, query: str, params: Tuple = ()) -> List[Dict[str, Any]]:
        with self._get_connection() as conn:
            cursor = conn.execute(query, params)
            rows = cursor.fetchall()
            return [dict(r) for r in rows]

    def insert_or_update(self, table: str, data: Dict[str, Any], conflict_key: Optional[str] = "id") -> str:
        keys = list(data.keys())
        values = list(data.values())
        placeholders = ", ".join(["?"] * len(keys))
        columns = ", ".join(keys)

        update_assignments = ", ".join([f"{k} = excluded.{k}" for k in keys if k != conflict_key])

        query = f"""
        INSERT INTO {table} ({columns})
        VALUES ({placeholders})
        """
        if conflict_key and update_assignments:
            query += f" ON CONFLICT({conflict_key}) DO UPDATE SET {update_assignments}"
        elif conflict_key:
            query += f" ON CONFLICT({conflict_key}) DO NOTHING"

        with self._get_connection() as conn:
            conn.execute(query, values)

        # Live sync to Supabase Cloud if configured
        if self.use_supabase:
            self._sync_to_supabase(table, data)

        return str(data.get(conflict_key or "id", ""))

    def _sync_to_supabase(self, table: str, data: Dict[str, Any]):
        """Synchronizes row to Supabase Cloud REST endpoint with service-role privileges."""
        try:
            import requests
            headers = {
                "apikey": self.supabase_key,
                "Authorization": f"Bearer {self.supabase_key}",
                "Content-Type": "application/json",
                "Prefer": "resolution=merge-duplicates"
            }
            # Clean non-serializable objects
            clean_data = {}
            for k, v in data.items():
                if v is None:
                    clean_data[k] = None
                elif isinstance(v, (str, int, float, bool)):
                    clean_data[k] = v
                else:
                    clean_data[k] = str(v)

            url = f"{self.supabase_url.rstrip('/')}/rest/v1/{table}"
            requests.post(url, headers=headers, json=clean_data, timeout=3)
        except Exception:
            pass

db = DatabaseAdapter.get_instance()

