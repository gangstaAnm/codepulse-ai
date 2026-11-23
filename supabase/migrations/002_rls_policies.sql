-- CodePulse AI: Row Level Security (RLS) Policies
-- Migration: 002_rls_policies.sql

-- Enable RLS on all exposed tables
ALTER TABLE public.profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.connected_accounts ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.projects ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.repositories ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.analyses ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.analysis_files ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.issues ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.ai_results ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.project_metrics ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.reports ENABLE ROW LEVEL SECURITY;

-- 1. PROFILES POLICIES
CREATE POLICY "Users can view their own profile"
    ON public.profiles FOR SELECT
    TO authenticated
    USING (id = auth.uid());

CREATE POLICY "Users can update their own profile"
    ON public.profiles FOR UPDATE
    TO authenticated
    USING (id = auth.uid())
    WITH CHECK (id = auth.uid());

-- 2. CONNECTED ACCOUNTS POLICIES
CREATE POLICY "Users can view their own connected accounts"
    ON public.connected_accounts FOR SELECT
    TO authenticated
    USING (user_id = auth.uid());

CREATE POLICY "Users can create connected accounts for themselves"
    ON public.connected_accounts FOR INSERT
    TO authenticated
    WITH CHECK (user_id = auth.uid());

CREATE POLICY "Users can update their own connected accounts"
    ON public.connected_accounts FOR UPDATE
    TO authenticated
    USING (user_id = auth.uid())
    WITH CHECK (user_id = auth.uid());

CREATE POLICY "Users can delete their own connected accounts"
    ON public.connected_accounts FOR DELETE
    TO authenticated
    USING (user_id = auth.uid());

-- 3. PROJECTS POLICIES
CREATE POLICY "Users can view their own projects"
    ON public.projects FOR SELECT
    TO authenticated
    USING (user_id = auth.uid());

CREATE POLICY "Users can create projects for themselves"
    ON public.projects FOR INSERT
    TO authenticated
    WITH CHECK (user_id = auth.uid());

CREATE POLICY "Users can update their own projects"
    ON public.projects FOR UPDATE
    TO authenticated
    USING (user_id = auth.uid())
    WITH CHECK (user_id = auth.uid());

CREATE POLICY "Users can delete their own projects"
    ON public.projects FOR DELETE
    TO authenticated
    USING (user_id = auth.uid());

-- 4. REPOSITORIES POLICIES (Enforce ownership via project_id)
CREATE POLICY "Users can view repositories for their projects"
    ON public.repositories FOR SELECT
    TO authenticated
    USING (EXISTS (
        SELECT 1 FROM public.projects p
        WHERE p.id = repositories.project_id AND p.user_id = auth.uid()
    ));

CREATE POLICY "Users can create repositories for their projects"
    ON public.repositories FOR INSERT
    TO authenticated
    WITH CHECK (EXISTS (
        SELECT 1 FROM public.projects p
        WHERE p.id = repositories.project_id AND p.user_id = auth.uid()
    ));

CREATE POLICY "Users can delete repositories for their projects"
    ON public.repositories FOR DELETE
    TO authenticated
    USING (EXISTS (
        SELECT 1 FROM public.projects p
        WHERE p.id = repositories.project_id AND p.user_id = auth.uid()
    ));

-- 5. ANALYSES POLICIES
CREATE POLICY "Users can view their own analyses"
    ON public.analyses FOR SELECT
    TO authenticated
    USING (user_id = auth.uid());

CREATE POLICY "Users can create analyses for their own projects"
    ON public.analyses FOR INSERT
    TO authenticated
    WITH CHECK (user_id = auth.uid());

CREATE POLICY "Users can update their own analyses"
    ON public.analyses FOR UPDATE
    TO authenticated
    USING (user_id = auth.uid())
    WITH CHECK (user_id = auth.uid());

CREATE POLICY "Users can delete their own analyses"
    ON public.analyses FOR DELETE
    TO authenticated
    USING (user_id = auth.uid());

-- 6. ANALYSIS FILES POLICIES
CREATE POLICY "Users can view files for their analyses"
    ON public.analysis_files FOR SELECT
    TO authenticated
    USING (EXISTS (
        SELECT 1 FROM public.analyses a
        WHERE a.id = analysis_files.analysis_id AND a.user_id = auth.uid()
    ));

-- 7. ISSUES POLICIES
CREATE POLICY "Users can view issues for their analyses"
    ON public.issues FOR SELECT
    TO authenticated
    USING (EXISTS (
        SELECT 1 FROM public.analyses a
        WHERE a.id = issues.analysis_id AND a.user_id = auth.uid()
    ));

-- 8. AI RESULTS POLICIES
CREATE POLICY "Users can view AI results for their analyses"
    ON public.ai_results FOR SELECT
    TO authenticated
    USING (EXISTS (
        SELECT 1 FROM public.analyses a
        WHERE a.id = ai_results.analysis_id AND a.user_id = auth.uid()
    ));

-- 9. PROJECT METRICS POLICIES
CREATE POLICY "Users can view metrics for their analyses"
    ON public.project_metrics FOR SELECT
    TO authenticated
    USING (EXISTS (
        SELECT 1 FROM public.analyses a
        WHERE a.id = project_metrics.analysis_id AND a.user_id = auth.uid()
    ));

-- 10. REPORTS POLICIES
CREATE POLICY "Users can view reports for their projects"
    ON public.reports FOR SELECT
    TO authenticated
    USING (EXISTS (
        SELECT 1 FROM public.projects p
        WHERE p.id = reports.project_id AND p.user_id = auth.uid()
    ));
