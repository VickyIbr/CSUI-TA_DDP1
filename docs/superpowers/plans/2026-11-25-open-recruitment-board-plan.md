# Open Recruitment Board Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a project recruitment board where initiators can post open roles and users can search/filter projects and apply for roles.

**Architecture:** A new modular Django app (`apps.projects`) containing models for Projects, Roles, and Applications. Filtering and interaction use HTMX and Alpine.js to match the existing tech stack.

**Tech Stack:** Django 6.1.3, HTMX 2.0.4, Alpine.js 3.14.9, Tailwind CSS v4.

**Spec:** `docs/superpowers/specs/2026-11-25-open-recruitment-board-design.md`

## Global Constraints
- Python 3.12+ (existing project uses Python 3.14)
- Django 6.1.3
- Tailwind CSS v4 (via `django-tailwind-cli`)
- HTMX 2.0.4 / Alpine.js 3.14.9
- Database: SQLite (local)
- User Authentication: Leverage standard Django `User` model, handle anonymous/mock identification for the MVP.

## Review Focus
1. **Access Control**: Users must be authenticated to create projects or apply for roles; ensure `@login_required` decorators are applied correctly.
2. **Data Sanitization**: Applications with CV/Cover Letter fields must sanitize inputs to prevent XSS.
3. **FSM Transitions**: Ensure the recruitment state transitions (DRAFT -> OPEN -> LOCKED) prevent invalid actions (e.g., applying to a LOCKED project).
4. **Filtering**: Ensure the category filter (HTMX) handles empty queries and malformed requests gracefully.
5. **Ownership**: Only the project creator should be able to manage applications (accept/reject) or toggle project status.

---

### Task 1: Scaffolding `apps.projects` and `Project` Model

**Files:**
- Create: `apps/projects/apps.py`, `apps/projects/models.py`, `apps/projects/migrations/__init__.py`
- Modify: `config/settings.py`

**Interfaces:**
- Produces: `apps.projects.models.Project`

- [ ] **Step 1: Create `apps/projects/apps.py`**
- [ ] **Step 2: Add `apps.projects` to `INSTALLED_APPS` in `config/settings.py`**
- [ ] **Step 3: Define `Project` model in `apps/projects/models.py`**
- [ ] **Step 4: Run `makemigrations` and `migrate`**
- [ ] **Step 5: Commit**

### Task 2: Implement `OpenRole` Model

**Files:**
- Modify: `apps/projects/models.py`

**Interfaces:**
- Consumes: `Project` model
- Produces: `apps.projects.models.OpenRole`

- [ ] **Step 1: Define `OpenRole` model**
- [ ] **Step 2: Add `OpenRole` related_name to `Project` if needed**
- [ ] **Step 3: Run `makemigrations` and `migrate`**
- [ ] **Step 4: Commit**

### Task 3: Implement `ProjectApplication` Model

**Files:**
- Modify: `apps/projects/models.py`

**Interfaces:**
- Consumes: `OpenRole` model
- Produces: `apps.projects.models.ProjectApplication`

- [ ] **Step 1: Define `ProjectApplication` model**
- [ ] **Step 2: Run `makemigrations` and `migrate`**
- [ ] **Step 3: Commit**

### Task 4: Recruitment Board UI (Listing + Filtering)

**Files:**
- Create: `apps/projects/urls.py`, `apps/projects/views.py`, `templates/projects/list.html`
- Modify: `config/urls.py`

- [ ] **Step 1: Implement `ProjectListView` in `views.py`**
- [ ] **Step 2: Create template `templates/projects/list.html` with HTMX category tabs**
- [ ] **Step 3: Configure `urls.py` for project list route**
- [ ] **Step 4: Test HTMX filtering for project categories**
- [ ] **Step 5: Commit**

### Task 5: Project Creation & Detail Views

**Files:**
- Modify: `apps/projects/views.py`, `templates/projects/list.html`
- Create: `templates/projects/detail.html`, `templates/projects/form.html`

- [ ] **Step 1: Create `ProjectCreateView` and `ProjectDetailView`**
- [ ] **Step 2: Create `templates/projects/form.html`**
- [ ] **Step 3: Create `templates/projects/detail.html`**
- [ ] **Step 4: Test project creation and detail viewing**
- [ ] **Step 5: Commit**

### Task 6: Application Submission (HTMX modal)

**Files:**
- Modify: `apps/projects/views.py`, `templates/projects/detail.html`

- [ ] **Step 1: Create `ApplyView` (or update existing view with form handler)**
- [ ] **Step 2: Add application form to `detail.html` (modal)**
- [ ] **Step 3: Test application submission via HTMX**
- [ ] **Step 4: Commit**

### Task 7: Management Dashboard

**Files:**
- Modify: `apps/projects/views.py`
- Create: `templates/projects/manage.html`

- [ ] **Step 1: Create `ProjectManagementView`**
- [ ] **Step 2: Create `templates/projects/manage.html` (Review apps, close project)**
- [ ] **Step 3: Test management actions**
- [ ] **Step 4: Commit**
