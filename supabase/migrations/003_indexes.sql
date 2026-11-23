-- CodePulse AI: Performance Indexes and Foreign Key Optimization
-- Migration: 003_indexes.sql

-- Profiles & Connected Accounts
CREATE INDEX IF NOT EXISTS idx_profiles_email ON public.profiles(primary_email);
CREATE INDEX IF NOT EXISTS idx_connected_accounts_user ON public.connected_accounts(user_id);
CREATE INDEX IF NOT EXISTS idx_connected_accounts_provider ON public.connected_accounts(provider, provider_user_id);

-- Projects & Repositories
CREATE INDEX IF NOT EXISTS idx_projects_user ON public.projects(user_id);
CREATE INDEX IF NOT EXISTS idx_projects_last_analyzed ON public.projects(last_analyzed_at DESC);
CREATE INDEX IF NOT EXISTS idx_repositories_project ON public.repositories(project_id);
CREATE INDEX IF NOT EXISTS idx_repositories_full_name ON public.repositories(full_name);

-- Analyses & Files
CREATE INDEX IF NOT EXISTS idx_analyses_project ON public.analyses(project_id);
CREATE INDEX IF NOT EXISTS idx_analyses_user ON public.analyses(user_id);
CREATE INDEX IF NOT EXISTS idx_analyses_status ON public.analyses(status);
CREATE INDEX IF NOT EXISTS idx_analyses_created ON public.analyses(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_analysis_files_analysis ON public.analysis_files(analysis_id);
CREATE INDEX IF NOT EXISTS idx_analysis_files_path ON public.analysis_files(file_path);

-- Issues & AI Results
CREATE INDEX IF NOT EXISTS idx_issues_analysis ON public.issues(analysis_id);
CREATE INDEX IF NOT EXISTS idx_issues_file ON public.issues(analysis_file_id);
CREATE INDEX IF NOT EXISTS idx_issues_severity ON public.issues(severity);
CREATE INDEX IF NOT EXISTS idx_issues_category ON public.issues(category);
CREATE INDEX IF NOT EXISTS idx_ai_results_analysis ON public.ai_results(analysis_id);
CREATE INDEX IF NOT EXISTS idx_ai_results_type ON public.ai_results(result_type);

-- Metrics & Reports
CREATE INDEX IF NOT EXISTS idx_project_metrics_analysis ON public.project_metrics(analysis_id);
CREATE INDEX IF NOT EXISTS idx_reports_project ON public.reports(project_id);
CREATE INDEX IF NOT EXISTS idx_reports_analysis ON public.reports(analysis_id);
