# Changelog

Tracker for contributed changes, newest first. Each entry says what was wrong,
what changed, and where.

## Unreleased

### Security

- **Production refuses an insecure `SECRET_KEY`.** The app could run in production
  with the default key published in this repo, which would let anyone forge an admin
  token. With `ENVIRONMENT=production` (or `prod`), startup now fails if the key is a
  known placeholder or shorter than 32 characters. Development is unaffected.
  - Files: `backend/core/config.py`, `.env.example`
- **The Supabase schema enables Row Level Security.** The README described RLS, but
  `supabase_schema.sql` never turned it on. It is now enabled on all 19 tables, with no
  policies, so Supabase's public API roles can read nothing.
  - Files: `scripts/supabase_schema.sql`
- **Managers without an employee profile no longer get extra access.** They could decide
  leave for employees with no manager, and see jobs, candidates and interviews with no
  hiring manager, because `None == None` passed the check. They also can no longer create
  jobs, which would have had no owner.
  - Files: `backend/core/permissions.py`, `backend/services/leave_service.py`,
    `backend/services/recruitment_service.py`, `backend/services/analytics_service.py`
- **Changing or resetting a password signs out existing sessions.** Old tokens used to
  work until they expired. `POST /api/auth/change-password` now also returns a new
  `access_token`, which the web app uses to keep the current session signed in.
  - Files: `backend/services/auth_service.py`, `backend/api/auth.py`,
    `web/src/lib/api.ts`, `web/src/components/hr-nexus-app.tsx`
- **Offboarded employees lose access immediately.** The employee statuses `inactive`,
  `terminated` and `resigned` now block login and existing sessions; `on_leave` does not.
  Admins cannot offboard their own record.
  - Files: `backend/services/auth_service.py`, `backend/services/employee_service.py`

### Fixed

- **The payroll assistant answers questions about allowances.** "What are my allowances?"
  returned "Access denied" because "all" was matched inside "allowances".
  - Files: `backend/agents/payroll_agent.py`

### Tests

- Added `tests/test_security_fixes.py`, covering every change above except the web app's.
- `tests/test_payroll_analytics.py` now computes "next month" from today's date. It was
  hardcoded to `2027-01`, so the test began failing in January 2027.

### Upgrade notes

- Everyone must sign in again once after deployment, because older tokens are rejected.
- Production deployments with a placeholder or short `SECRET_KEY` must set a new one first.
- For an existing Supabase project, rerun `scripts/supabase_schema.sql` to enable RLS. It is
  safe to rerun. The backend must connect as the table owner (`postgres` by default);
  any other role would see no rows.
- Check for active users whose employee status is `inactive`: they will lose access.
