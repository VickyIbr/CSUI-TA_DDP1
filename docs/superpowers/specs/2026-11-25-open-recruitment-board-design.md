# Design Document: Open Recruitment Board (Modul Proyek & Rekrutmen Terbuka)

## 1. Intent & Context
CampuMatch is a campus collaboration platform for students of Universitas Indonesia (starting with Fasilkom UI). The goal of the Open Recruitment Board is to allow project initiators to post project charters with open roles, and allow students to discover, filter, inspect, and apply to these open positions.

Because authentication is being handled separately by a teammate, this feature must gracefully handle:
- Public viewing/browsing without authentication.
- Creation, application, and closing flows that integrate with standard Django auth mechanisms or provide temporary mock identification if the user is not yet logged in.

## 2. Goals & Non-Goals

### Goals
- **Project Charter Creation (`Project`)**: Allow initiators to publish a project with category, title, description, outcomes, and optional initial leader role assignment.
- **Open Roles Definition (`OpenRole`)**: Define specific roles needed (e.g., Backend, UI/UX) with required skills, time commitments, and open slot counts.
- **Recruitment Board View**: Display active/open recruitment postings in an engaging card grid with real-time HTMX-powered category filtering and keyword search.
- **Project Detail View**: Dedicated page for each project showing comprehensive details, team composition, open role requirements, and status.
- **Application Flow (`Application`)**: Allow candidates to submit an application (cover letter / notes + CV link) for a specific open role.
- **Initiator Dashboard / Management**: Allow the poster to review applicants and toggle the project/role status (e.g. Open to Closed/Locked).

### Non-Goals
- Complex custom SSO / UI Auth backend (reserved for the Auth module being built by teammate).
- Automated AI Compatibility Engine / Weighted Scoring Matrix calculation (Modul 3 - reserved for later iteration).
- Full 360-degree peer review and milestone board execution (Modul 5 - reserved for post-recruitment phase).

## 3. Approaches Considered

### Approach 1: Inertia.js + React (PRD Blueprint)
- Pros: Aligns with the PRD Section 4.1 technology stack mention.
- Cons: Conflicts with the current repository setup (Django templates + HTMX + Alpine.js + Tailwind standalone). Would require introducing Node.js, Vite/Webpack, and rewriting the landing page and layout.

### Approach 2: Django Monolith + HTMX + Alpine.js (Selected)
- Pros: Seamlessly builds on top of the existing foundation in `apps/core`, `templates/base.html`, and `tailwind/input.css`.
- Maintains the fast, zero-Node development workflow.
- HTMX provides reactive searching, filtering, and modal submissions without full page reloads.

## 4. Architecture & Data Model

We will create a new modular Django app: `apps.projects`.

### Models

1. **`Project`**
   - `title`: CharField(max_length=200)
   - `slug`: AutoSlugField or SlugField (unique)
   - `category`: CharField with choices:
     - `LOMBA` (Lomba)
     - `PROYEK` (Proyek Kuliah)
     - `RISET` (Riset & Publikasi)
     - `SIDEPROJECT` (Side Project / Startup)
   - `description`: TextField
   - `target_output`: TextField (e.g., "Juara 1 Gemastik", "MVP Aplikasi Web")
   - `status`: CharField with choices:
     - `DRAFT`
     - `OPEN` (Open Recruitment)
     - `LOCKED` (Team Locked / Closed)
     - `COMPLETED`
   - `creator`: ForeignKey to `settings.AUTH_USER_MODEL`, null=True, blank=True (supports optional mock/anonymous during dev)
   - `is_creator_leader`: BooleanField(default=True)
   - `created_at`: DateTimeField(auto_now_add=True)
   - `updated_at`: DateTimeField(auto_now=True)

2. **`OpenRole`**
   - `project`: ForeignKey to `Project` (related_name='roles', on_delete=CASCADE)
   - `role_name`: CharField(max_length=100) (e.g., "Backend Engineer", "UI/UX Designer")
   - `slots_available`: PositiveIntegerField(default=1)
   - `hours_per_week`: PositiveIntegerField(default=10)
   - `description`: TextField(blank=True)
   - `skills_required`: JSONField or CharField (comma-separated list of tech/tools, e.g. "Python, Django, PostgreSQL")
   - `is_open`: BooleanField(default=True)

3. **`ProjectApplication`**
   - `role`: ForeignKey to `OpenRole` (related_name='applications', on_delete=CASCADE)
   - `applicant`: ForeignKey to `settings.AUTH_USER_MODEL`, null=True, blank=True
   - `applicant_name`: CharField(max_length=150) (fallback if auth not yet set up)
   - `applicant_email`: EmailField
   - `applicant_faculty`: CharField(max_length=100, default='Fasilkom UI')
   - `cover_letter`: TextField()
   - `portfolio_url`: URLField(blank=True)
   - `resume_url`: URLField(blank=True)
   - `status`: CharField with choices: `PENDING`, `ACCEPTED`, `REJECTED`
   - `applied_at`: DateTimeField(auto_now_add=True)

## 5. User Interface & Routes

- `GET /projects/` — Recruitment Board (grid of open roles & projects, with HTMX filters for search & category).
- `GET /projects/create/` — Form to create a new project charter + initial roles.
- `GET /projects/<slug>/` — Project detail page: project charter description, team slots, role list, applicant modal.
- `POST /projects/<slug>/roles/<int:role_id>/apply/` — Submit application via HTMX modal.
- `GET /projects/<slug>/manage/` — Creator management dashboard to review applications and lock team.
- Landing page integration: replace "Contoh Open Recruitment" preview with dynamic live query or a featured feed link to `/projects/`.

## 6. Implementation Stages
1. **App Setup & Models**: Create `apps/projects`, define models, create & run migrations.
2. **Seed Data**: Provide initial demo projects matching Fasilkom contexts (GEMASTIK, COMPFEST, tugas PBP/DDP) so the board is lively right away.
3. **Recruitment Board UI**: Templates for listing projects with HTMX instant filtering.
4. **Project Creation & Detail**: Dedicated views and forms.
5. **Application Flow**: Application submission form and creator management actions.
6. **Integration & Automated Tests**: Test coverage for model constraints, query filtering, and view responses.
