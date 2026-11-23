-- CodePulse AI: Supabase PostgreSQL Initial Schema Migration
-- Migration: 001_initial_schema.sql

-- Enable UUID extension
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- 1. PROFILES (Application User Profiles linked to auth.users)
CREATE TABLE IF NOT EXISTS public.profiles (
    id UUID PRIMARY KEY,
    full_name TEXT,
    username TEXT,
    avatar_url TEXT,
    primary_email TEXT UNIQUE NOT NULL,
    role TEXT DEFAULT 'developer' CHECK (role IN ('developer', 'admin', 'guest')),
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

-- 2. CONNECTED ACCOUNTS (OAuth Providers: GitHub, Google)
CREATE TABLE IF NOT EXISTS public.connected_accounts (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    provider TEXT NOT NULL CHECK (provider IN ('github', 'google')),
    provider_user_id TEXT NOT NULL,
    provider_email TEXT,
    provider_username TEXT,
    avatar_url TEXT,
    access_token TEXT,
    refresh_token TEXT,
    token_expiry TIMESTAMPTZ,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_provider_user UNIQUE (provider, provider_user_id)
);

-- 3. PROJECTS (User-owned software codebases)
CREATE TABLE IF NOT EXISTS public.projects (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    description TEXT,
    source_type TEXT NOT NULL CHECK (source_type IN ('single_file', 'zip', 'github')),
    default_branch TEXT DEFAULT 'main',
    repository_url TEXT,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    last_analyzed_at TIMESTAMPTZ
);

-- 4. REPOSITORIES (GitHub / Git Metadata linked to Projects)
CREATE TABLE IF NOT EXISTS public.repositories (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    project_id UUID NOT NULL REFERENCES public.projects(id) ON DELETE CASCADE,
    provider TEXT DEFAULT 'github',
    external_repository_id TEXT,
    owner TEXT NOT NULL,
    name TEXT NOT NULL,
    full_name TEXT NOT NULL,
    description TEXT,
    default_branch TEXT DEFAULT 'main',
    visibility TEXT DEFAULT 'public' CHECK (visibility IN ('public', 'private')),
    html_url TEXT,
    last_imported_commit_sha TEXT,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

-- 5. ANALYSES (Historical and Active Project Analysis Runs)
CREATE TABLE IF NOT EXISTS public.analyses (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    project_id UUID NOT NULL REFERENCES public.projects(id) ON DELETE CASCADE,
    user_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    status TEXT NOT NULL DEFAULT 'queued' CHECK (status IN ('queued', 'discovering', 'analyzing', 'aggregating', 'ai_analysis', 'completed', 'failed', 'cancelled')),
    commit_sha TEXT,
    branch TEXT,
    total_files INTEGER DEFAULT 0,
    total_issues INTEGER DEFAULT 0,
    quality_score NUMERIC(5, 2),
    maintainability_score NUMERIC(5, 2),
    security_score NUMERIC(5, 2),
    cyclomatic_complexity NUMERIC(5, 2),
    error_message TEXT,
    started_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    completed_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

-- 6. ANALYSIS FILES (Metadata for individual source files in an analysis)
CREATE TABLE IF NOT EXISTS public.analysis_files (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    analysis_id UUID NOT NULL REFERENCES public.analyses(id) ON DELETE CASCADE,
    file_path TEXT NOT NULL,
    language TEXT NOT NULL,
    file_size INTEGER DEFAULT 0,
    lines_of_code INTEGER DEFAULT 0,
    cyclomatic_complexity NUMERIC(5, 2) DEFAULT 1.0,
    maintainability_index NUMERIC(5, 2) DEFAULT 100.0,
    issue_count INTEGER DEFAULT 0,
    status TEXT DEFAULT 'analyzed' CHECK (status IN ('analyzed', 'skipped', 'error')),
    error_message TEXT,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

-- 7. ISSUES (Detected static and dynamic quality/security findings)
CREATE TABLE IF NOT EXISTS public.issues (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    analysis_id UUID NOT NULL REFERENCES public.analyses(id) ON DELETE CASCADE,
    analysis_file_id UUID REFERENCES public.analysis_files(id) ON DELETE CASCADE,
    issue_code TEXT,
    tool TEXT NOT NULL,
    rule TEXT NOT NULL,
    severity TEXT NOT NULL CHECK (severity IN ('CRITICAL', 'HIGH', 'MEDIUM', 'LOW', 'INFO')),
    category TEXT NOT NULL CHECK (category IN ('security', 'bug-risk', 'complexity', 'maintainability', 'performance', 'style', 'integration', 'compatibility')),
    message TEXT NOT NULL,
    line INTEGER DEFAULT 1,
    column_num INTEGER DEFAULT 0,
    confidence NUMERIC(3, 2) DEFAULT 1.0,
    source_snippet TEXT,
    suggested_fix TEXT,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

-- 8. AI RESULTS (LLM Project Summaries, Architecture Observations, and Fixes)
CREATE TABLE IF NOT EXISTS public.ai_results (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    analysis_id UUID NOT NULL REFERENCES public.analyses(id) ON DELETE CASCADE,
    issue_id UUID REFERENCES public.issues(id) ON DELETE SET NULL,
    result_type TEXT NOT NULL CHECK (result_type IN ('issue_explanation', 'project_summary', 'architecture_analysis', 'integration_analysis', 'action_plan')),
    explanation TEXT,
    impact TEXT,
    priority TEXT,
    recommendation TEXT,
    fixed_code TEXT,
    confidence NUMERIC(3, 2) DEFAULT 1.0,
    model TEXT DEFAULT 'gemini-1.5-flash',
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

-- 9. PROJECT METRICS (Aggregated project-level telemetry and heuristics)
CREATE TABLE IF NOT EXISTS public.project_metrics (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    analysis_id UUID NOT NULL UNIQUE REFERENCES public.analyses(id) ON DELETE CASCADE,
    total_files INTEGER DEFAULT 0,
    total_lines INTEGER DEFAULT 0,
    language_distribution JSONB DEFAULT '{}'::jsonb,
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
    quality_score NUMERIC(5, 2) DEFAULT 100.0,
    maintainability_score NUMERIC(5, 2) DEFAULT 100.0,
    security_score NUMERIC(5, 2) DEFAULT 100.0,
    cyclomatic_complexity NUMERIC(5, 2) DEFAULT 1.0,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

-- 10. REPORTS (Generated multi-format audit reports & download packages)
CREATE TABLE IF NOT EXISTS public.reports (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    project_id UUID NOT NULL REFERENCES public.projects(id) ON DELETE CASCADE,
    analysis_id UUID NOT NULL REFERENCES public.analyses(id) ON DELETE CASCADE,
    report_type TEXT NOT NULL CHECK (report_type IN ('file', 'module', 'project', 'audit_package')),
    storage_path TEXT,
    format TEXT DEFAULT 'html' CHECK (format IN ('html', 'doc', 'json', 'md', 'zip', 'pdf')),
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);
