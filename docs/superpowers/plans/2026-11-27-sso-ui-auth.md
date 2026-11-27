# SSO UI Authentication Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Port `@zenith/sso-ui` natively into a new `apps.accounts` Django app with zero new third-party dependencies, persisting SSO UI identity in a `OneToOne` `UserProfile`, supporting all UI faculties/roles, local + optional CAS logout, an opt-in `DEBUG`-only mock CAS pipeline, and replacing the Milestone 1 auth modal with real SSO controls.

**Architecture:** Build a pure Python stdlib CAS 1.0/2.0/3.0 client (`urllib.request`, `xml.etree.ElementTree`, `json`) and vendored static org-code mapper (`org_code_details.json` loaded once via `lru_cache`) inside `apps/accounts`. Authenticate via Django's built-in `User` + `UserProfile` synced atomically inside a single `sync_sso_user()` service (no hidden signals), storing validated `?next=` targets in session so the CAS `service` URL stays exact, and reusing existing `tailwind/input.css` design tokens (`Space Grotesk` + `DM Sans`, `#1E3A5F` primary, `min-h-11` targets, `role="alert"` error banners, zero AI-slop).

**Tech Stack:** Django 6.1.3, Python 3.15 stdlib, SQLite, Tailwind CSS v4 (`django-tailwind-cli`), Alpine.js 3.14.9.

**Spec:** Port of `d:\Workspace\CSUI26\packages\sso-ui` combined with user-confirmed decisions (all UI faculties/roles allowed; `UserProfile` `OneToOne` on built-in `User`; local logout default + optional CAS logout; sync institutional fields on every login while preserving user-editable `display_name`; `DEBUG`-only `SSO_UI_DEV_LOGIN` routed through real CAS XML parser).

## Global Constraints
- **Zero new dependencies:** `requirements.txt` must remain unchanged; use only Python stdlib + Django built-ins.
- **Max 2 tracked files per task:** Every task creates/modifies at most 2 tracked files (`static/css/tailwind.css` is gitignored).
- **UI & Anti-Slop compliance (`ui-ux-pro-max` + `anti-slop`):** Reuse existing semantic tokens in `tailwind/input.css`; no raw hex in templates, no `from-purple-`/`to-pink-`/`z-[9999]`/`text-[`/emoji icons; minimum `min-h-11` interactive targets; explicit `<label for>` on inputs; `role="alert"` on auth errors; POST + CSRF on logout.
- **Auth boundaries:** Never enable `SSO_UI_DEV_LOGIN` when `DEBUG=False`; never log in users with `is_active=False`; never redirect to untrusted `?next=` hosts; set unusable passwords on newly provisioned SSO users.

## Review Focus
1. **Open-redirect via `?next=`** (e.g., `?next=//evil.com` or `?next=https://evil.com`): must be rejected via `url_has_allowed_host_and_scheme` and fall back to `/accounts/profile/`.
2. **Deactivated user (`is_active=False`) with a valid CAS ticket:** must NOT be logged in or reactivated; callback must return HTTP 403 with `accounts/auth_error.html`.
3. **Superuser / non-SSO user visiting `/accounts/profile/` without a `UserProfile`:** must render cleanly without `RelatedObjectDoesNotExist` (500).
4. **`SSO_UI_DEV_LOGIN=True` left in `.env` when `DEBUG=False`:** settings must coerce `SSO_UI_DEV_LOGIN` to `False` and `/accounts/dev-login/` must return HTTP 404.
5. **Malformed/oversized XML (>64 KB), 18-digit `nip` / leading-zero `npm`, repeated `<mail>` tags, or unmapped `kd_org`:** must preserve exact strings, take first duplicate tag, raise `CasError` cleanly on invalid XML/HTTP errors, and store raw `kd_org` with blank org metadata when unmapped.

---

## Tasks
1. **Task 1:** Create `apps/accounts/__init__.py` and `apps/accounts/apps.py`.
2. **Task 2:** Update `config/settings.py` and `.env.example` with `apps.accounts` and `SSO_UI_*` settings.
3. **Task 3:** Vendor `apps/accounts/data/org_code_details.json` and implement `apps/accounts/org_mapper.py`.
4. **Task 4:** Implement `apps/accounts/cas.py` and unit tests in `apps/accounts/tests.py`.
5. **Task 5:** Create `apps/accounts/models.py` (`UserProfile`) and `apps/accounts/admin.py`.
6. **Task 6:** Generate and apply `apps/accounts/migrations/0001_initial.py`.
7. **Task 7:** Implement `apps/accounts/services.py` (`sync_sso_user`) and add sync tests to `apps/accounts/tests.py`.
8. **Task 8:** Implement `apps/accounts/views.py` and `apps/accounts/urls.py`.
9. **Task 9:** Create `templates/accounts/auth_error.html` and `templates/accounts/profile.html`.
10. **Task 10:** Create `templates/accounts/dev_login.html` and mount `accounts/` in `config/urls.py`.
11. **Task 11:** Add `SSOAuthViewsTests` to `apps/accounts/tests.py`.
12. **Task 12:** Remove Milestone 1 modal from `templates/base.html` and wire SSO controls in `templates/partials/navbar.html`.
13. **Task 13:** Update `templates/core/landing.html` CTAs and `apps/core/tests.py`.
