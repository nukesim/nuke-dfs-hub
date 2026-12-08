# PGA Bestball cloud sync (V9)
The application is local-only until an external Supabase project is configured. No user data or secret keys belong in GitHub.

## One-time administrator setup
1. Create a Supabase project (https://supabase.com/dashboard).
2. Open SQL Editor and run `docs/pga_cloud_sync.sql`. This creates one row per authenticated account and owner-only RLS policies.
3. In Authentication, enable email/password login and email confirmation. Set Site URL to https://nuke-dfs-app.streamlit.app and configure email delivery as appropriate. If you want only invited users, create/confirm the two users in the dashboard and disable public registration.
4. In project settings/API Keys, copy the project URL and **publishable** key (or legacy anon key). Do not use the service-role or secret key.
5. In Streamlit Community Cloud, Manage app > Settings > Secrets, add the following section without removing existing secrets:
```toml
[pga_cloud]
url = "https://YOUR_PROJECT_REF.supabase.co"
publishable_key = "YOUR_PUBLISHABLE_KEY"
```
6. Reboot/refresh the app. The Account / sync control should say "Local only · sign in to sync."

## First-time migration
Export a full backup from the browser containing the portfolio. Sign up/sign in on that same browser; for an empty cloud account, explicitly choose to copy existing browser state. Wait for the status to read "Cloud saved". On your second device, sign in with the same NUKE account, and verify draft count, saved roster, and overrides. Your friend should use a different account. The guest copy remains in its original browser.

## Sync behavior
The complete PGA state (draft portfolio including pick metadata, active roster/unavailable players, market snapshot, participation overrides, event selection, and draft model settings) is autosaved after changes and refreshed while the page is open. The account session is kept per browser tab/session; sign in again when required. Local backups remain available. If two devices make conflicting edits, revision checks protect the cloud from silent overwrites; export the local copy before choosing the latest cloud state. Do not share a password or use your Underdog password.

## Verification
Run a migration with a backed-up test portfolio and verify login on two devices. Test separate accounts (no cross-account rows), add/remove a draft, update a setting, and deliberately make conflicting changes while offline. The project setup and actual two-device integration must be verified before treating sync as reliable.
