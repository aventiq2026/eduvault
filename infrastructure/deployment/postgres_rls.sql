-- PostgreSQL Row-Level Security (RLS) Fail-Closed Tenant Isolation Policies
-- Apply after Alembic migrations in PostgreSQL staging/production environments.
-- Fail-closed design: queries against tenant tables ONLY return rows when either:
--   1. `app.current_institution_id` matches the row's `institution_id`, OR
--   2. `app.is_platform_bypass` is explicitly set to 'true' by an authorized platform/verification flow.

DO $$
DECLARE
    tbl TEXT;
    tenant_tables TEXT[] := ARRAY[
        'faculties',
        'departments',
        'programmes',
        'courses',
        'academic_sessions',
        'academic_periods',
        'grading_schemes',
        'students',
        'course_registrations',
        'academic_results',
        'result_corrections',
        'transcript_requests',
        'credentials'
    ];
BEGIN
    FOREACH tbl IN ARRAY tenant_tables LOOP
        EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY;', tbl);
        EXECUTE format('ALTER TABLE %I FORCE ROW LEVEL SECURITY;', tbl);
        EXECUTE format('DROP POLICY IF EXISTS tenant_isolation_%I ON %I;', tbl, tbl);
        EXECUTE format(
            'CREATE POLICY tenant_isolation_%I ON %I USING (
                coalesce(current_setting(''app.is_platform_bypass'', true), ''false'') = ''true''
                OR (
                    coalesce(current_setting(''app.current_institution_id'', true), '''') <> ''''
                    AND institution_id = current_setting(''app.current_institution_id'', true)
                )
            );',
            tbl, tbl
        );
    END LOOP;
END $$;
