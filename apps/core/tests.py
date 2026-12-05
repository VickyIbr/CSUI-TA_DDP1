import os
import re
import tempfile
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import reverse
from django.utils.formats import localize

from apps.accounts.cas import CasUser
from apps.accounts.org_mapper import map_org_code
from apps.accounts.services import sync_sso_user
from apps.execution.models import Milestone
from apps.portfolio.models import PortfolioMode, PortfolioPage
from apps.portfolio.sanitizer import PORTFOLIO_CSP
from apps.projects.models import (
    Project,
    ProjectApplication,
    ProjectCategory,
    ProjectRole,
    ProjectState,
)
from apps.talents.models import Skill, SkillCategory
from config.settings import _env_bool, _env_list, _load_dotenv


class SettingsEnvHelpersTests(SimpleTestCase):
    def test_load_dotenv_reads_values_and_preserves_existing_env(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            missing_file = Path(tmp_dir) / 'missing.env'
            _load_dotenv(missing_file)

            env_file = Path(tmp_dir) / '.env'
            env_file.write_text(
                '# comment line\n'
                '\n'
                'INVALID_LINE_WITHOUT_EQUALS\n'
                'NEW_VAR=hello=world\n'
                'QUOTED_VAR="quoted value"\n'
                'EXISTING_VAR=from_file\n',
                encoding='utf-8',
            )

            with patch.dict(os.environ, {'EXISTING_VAR': 'already_set'}, clear=False):
                os.environ.pop('NEW_VAR', None)
                os.environ.pop('QUOTED_VAR', None)

                _load_dotenv(env_file)

                self.assertEqual(os.environ['NEW_VAR'], 'hello=world')
                self.assertEqual(os.environ['QUOTED_VAR'], 'quoted value')
                self.assertEqual(os.environ['EXISTING_VAR'], 'already_set')

    def test_env_bool_parses_false_and_true_values(self):
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop('TEST_BOOL', None)
            self.assertTrue(_env_bool('TEST_BOOL', default=True))
            self.assertFalse(_env_bool('TEST_BOOL', default=False))

        for truthy in ('True', 'true', '1', 'yes', 'on'):
            with patch.dict(os.environ, {'TEST_BOOL': truthy}, clear=False):
                self.assertTrue(_env_bool('TEST_BOOL', default=False))

        for falsy in ('False', 'false', '0', 'no', 'off'):
            with patch.dict(os.environ, {'TEST_BOOL': falsy}, clear=False):
                self.assertFalse(_env_bool('TEST_BOOL', default=True))

    def test_env_list_trims_whitespace_and_ignores_empty(self):
        with patch.dict(os.environ, {'TEST_LIST': '127.0.0.1, localhost , , example.com '}, clear=False):
            self.assertEqual(_env_list('TEST_LIST'), ['127.0.0.1', 'localhost', 'example.com'])


class LandingPageTests(TestCase):
    def test_landing_page_status_and_templates(self):
        url = reverse('core:landing')
        self.assertEqual(url, '/')

        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'core/landing.html')
        self.assertTemplateUsed(response, 'base.html')
        self.assertTemplateUsed(response, 'partials/navbar.html')
        self.assertTemplateUsed(response, 'partials/footer.html')

    def test_landing_page_includes_modern_monolith_assets_and_csrf(self):
        response = self.client.get(reverse('core:landing'))
        html = response.content.decode('utf-8')

        self.assertIn('/static/css/tailwind.css', html)
        self.assertIn('htmx.org@2.0.4', html)
        self.assertIn('alpinejs@3.14.9', html)
        self.assertIn('X-CSRFToken', html)
        self.assertIn('Plus+Jakarta+Sans', html)
        self.assertIn('DM+Sans', html)
        self.assertIn('Roboto+Mono', html)
        self.assertIn('cm-dot-grid', html)

    def test_landing_page_brand_sections_and_sso_controls(self):
        response = self.client.get(reverse('core:landing'))
        html = response.content.decode('utf-8')

        for expected in (
            'CampuMatch',
            'Masuk SSO UI',
            '/accounts/login/',
            'data-scroll-target="fitur"',
            'data-scroll-target="cara-kerja"',
            ':aria-expanded',
        ):
            self.assertIn(expected, html)
        self.assertNotIn('cm-text-shine', html)
        self.assertNotIn('href="#fitur"', html)
        self.assertNotIn('href="#cara-kerja"', html)
        self.assertNotIn('/#fitur', html)
        self.assertNotIn('/#cara-kerja', html)
        self.assertNotIn('Universitas Indonesia', html)
        self.assertNotIn('#kategori', html)
        self.assertNotIn('Kategori Kolaborasi', html)
        self.assertNotIn('0 Proyek Terbuka', html)
        self.assertNotIn('authModalOpen', html)
        self.assertNotIn('Milestone Berikutnya', html)

    def test_landing_page_shows_profile_and_logout_when_authenticated(self):
        student = sync_sso_user(
            CasUser(
                username='budi.santoso',
                nama='Budi Santoso',
                npm='2406123456',
                role='mahasiswa',
                kd_org='01.00.12.01',
                org=map_org_code('01.00.12.01'),
            )
        )
        dosen = sync_sso_user(
            CasUser(
                username='citra.dosen',
                nama='Dr. Citra',
                nip='198001012005011009',
                role='dosen',
            )
        )
        User = get_user_model()
        superuser = User.objects.create_superuser(username='admin.landing', email='admin@ui.ac.id', password='x')

        for account, expected_name in (
            (student, 'Budi Santoso'),
            (dosen, 'Dr. Citra'),
            (superuser, 'admin.landing'),
        ):
            self.client.force_login(account)
            res = self.client.get(reverse('core:landing'))
            self.assertEqual(res.status_code, 200)
            html = res.content.decode('utf-8')
            self.assertIn('/accounts/profile/', html)
            self.assertIn('/accounts/logout/', html)
            self.assertIn(expected_name, html)

    @override_settings(DEBUG=True, SSO_UI_DEV_LOGIN=True)
    def test_landing_page_respects_design_token_and_contrast_guards(self):
        landing_html = self.client.get(reverse('core:landing')).content.decode('utf-8')
        callback_html = self.client.get(reverse('accounts:callback')).content.decode('utf-8')
        dev_html = self.client.get(reverse('accounts:dev_login')).content.decode('utf-8')

        guard_user = sync_sso_user(
            CasUser(
                username='guard.contrast',
                nama='Guard Contrast',
                npm='2406000099',
                role='mahasiswa',
                kd_org='01.00.12.01',
                org=map_org_code('01.00.12.01'),
            )
        )
        self.client.force_login(guard_user)
        profile_html = self.client.get(reverse('accounts:profile')).content.decode('utf-8')

        for forbidden in ('from-purple-', 'to-pink-', 'z-[9999]', 'text-[', 'blur-2xl'):
            self.assertNotIn(forbidden, landing_html)

        bad_hover_pair = re.compile(r'class="[^"]*\bbg-primary\b[^"]*\bhover:bg-secondary\b[^"]*"')
        for html in (landing_html, profile_html, callback_html, dev_html):
            self.assertIsNone(bad_hover_pair.search(html))


class LandingPageContextTests(TestCase):
    def test_landing_context_exposes_only_safe_aggregates_and_no_pii(self):
        initiator = sync_sso_user(
            CasUser(
                username='secret.initiator',
                nama='Secret Initiator',
                npm='2406999888',
                role='mahasiswa',
                kd_org='01.00.12.01',
                email='secret@ui.ac.id',
                org=map_org_code('01.00.12.01'),
            )
        )
        Project.objects.create(
            initiator=initiator,
            title='Confidential Draft Idea',
            problem_statement='Draft only',
            target_output='Prototype',
            state=ProjectState.DRAFT,
        )
        Project.objects.create(
            initiator=initiator,
            title='Open Cross Faculty Team',
            problem_statement='Open recruitment',
            target_output='MVP',
            state=ProjectState.OPEN_RECRUITMENT,
        )
        Skill.objects.create(name='Django', is_verified=True)
        Skill.objects.create(name='Figma', is_verified=True)

        response = self.client.get(reverse('core:landing'))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['open_projects_count'], 1)
        self.assertEqual(response.context['canonical_skills_count'], 2)
        self.assertEqual(response.context['faculty_count'], 18)
        self.assertIsNone(response.context['user_profile'])
        self.assertFalse(response.context['is_student_user'])

        html = response.content.decode('utf-8')
        for private_value in (
            'secret.initiator',
            'Secret Initiator',
            'secret@ui.ac.id',
            '2406999888',
            'Confidential Draft Idea',
        ):
            self.assertNotIn(private_value, html)

    def test_landing_context_handles_student_dosen_and_superuser_without_profile(self):
        student = sync_sso_user(
            CasUser(
                username='student.ui',
                nama='Student UI',
                npm='2406111222',
                role='mahasiswa',
                kd_org='01.00.12.01',
                org=map_org_code('01.00.12.01'),
            )
        )
        self.client.force_login(student)
        student_res = self.client.get(reverse('core:landing'))
        self.assertEqual(student_res.status_code, 200)
        self.assertEqual(student_res.context['user_profile'], student.profile)
        self.assertTrue(student_res.context['is_student_user'])

        dosen = sync_sso_user(
            CasUser(
                username='dosen.ui',
                nama='Dosen UI',
                nip='198001012005011009',
                role='dosen',
            )
        )
        self.client.force_login(dosen)
        dosen_res = self.client.get(reverse('core:landing'))
        self.assertEqual(dosen_res.status_code, 200)
        self.assertEqual(dosen_res.context['user_profile'], dosen.profile)
        self.assertFalse(dosen_res.context['is_student_user'])

        User = get_user_model()
        superuser = User.objects.create_superuser(username='admin.ui', email='admin@ui.ac.id', password='x')
        self.client.force_login(superuser)
        admin_res = self.client.get(reverse('core:landing'))
        self.assertEqual(admin_res.status_code, 200)
        self.assertIsNone(admin_res.context['user_profile'])
        self.assertFalse(admin_res.context['is_student_user'])


class CampuMatchEndToEndFlowTests(TestCase):
    def test_cross_faculty_project_lifecycle_execution_review_and_public_portfolio(self):
        call_command('seed_skills')

        initiator = sync_sso_user(
            CasUser(
                username='e2e.init',
                nama='Inisiator Fasilkom',
                npm='2306900001',
                role='mahasiswa',
                kd_org='01.00.12.01',
                org=map_org_code('01.00.12.01'),
            )
        )
        contributor = sync_sso_user(
            CasUser(
                username='e2e.feb',
                nama='Kontributor FEB',
                npm='2306900002',
                role='mahasiswa',
                kd_org='01.00.05.01',
                org=map_org_code('01.00.05.01'),
            )
        )

        # 2. Contributor claims slug, adds canonical skill, and sets 15h/week availability
        self.client.force_login(contributor)
        self.client.post(
            reverse('talents:profile_edit'),
            {
                'slug': 'kontributor_feb',
                'display_name': 'Kontributor FEB',
                'headline': 'Analisis Bisnis & Strategi',
                'bio': 'Fokus riset dan produk lintas fakultas.',
            },
        )
        self.client.post(
            reverse('talents:availability_update'),
            {'weekly_available_hours': 15, 'busy_notes': 'Kosong Selasa & Jumat'},
        )
        skill_res = self.client.post(
            reverse('talents:skill_add'),
            {
                'skill_name': 'Python',
                'category': SkillCategory.TECH,
                'proficiency': 4,
            },
            HTTP_HX_REQUEST='true',
        )
        self.assertEqual(skill_res.status_code, 200)

        # 3. Initiator creates charter, adds multi-slot role (6h/week), and publishes
        self.client.force_login(initiator)
        self.client.post(
            reverse('projects:create'),
            {
                'title': 'Platform Riset E2E UI',
                'category': ProjectCategory.PKM_RESEARCH,
                'problem_statement': 'Integrasi data riset lintas fakultas.',
                'target_output': 'Laporan & Prototipe Web',
            },
        )
        project = Project.objects.get(title='Platform Riset E2E UI')
        self.client.post(
            reverse('projects:role_add', args=[project.id]),
            {
                'title': 'Business & Data Analyst',
                'slots': 2,
                'min_hours_per_week': 6,
                'weight_skill': 50,
                'weight_availability': 30,
                'weight_reputation': 20,
                'target_faculty_codes_input': 'FEB',
            },
        )
        role = ProjectRole.objects.get(project=project)
        self.client.post(reverse('projects:transition', args=[project.id]), {'action': 'publish'})

        # 4. Matching scores contributor; contributor applies -> initiator accepts -> closes recruitment
        matches_res = self.client.get(reverse('projects:role_matches', args=[role.id]))
        self.assertEqual(matches_res.status_code, 200)
        self.assertContains(matches_res, 'Kontributor FEB')

        self.client.force_login(contributor)
        self.client.post(reverse('projects:apply', args=[role.id]), {'pitch': 'Siap bantu analisis.'})
        application = ProjectApplication.objects.get(role=role, applicant=contributor)

        self.client.force_login(initiator)
        self.client.post(
            reverse('projects:decide_application', args=[application.id]),
            {'decision': 'accept'},
        )
        self.client.post(reverse('projects:transition', args=[project.id]), {'action': 'close'})
        project.refresh_from_db()
        self.assertEqual(project.state, ProjectState.CLOSED_RECRUITMENT)

        self.client.force_login(contributor)
        talent_during = self.client.get(reverse('talents:profile_edit'))
        self.assertEqual(talent_during.context['committed_hours'], 6)
        self.assertEqual(talent_during.context['remaining_hours'], 9)

        # 5. Execution: HTMX milestone create/toggle, open review, 360 double-blind reveal, mark finished
        ws_res = self.client.get(reverse('execution:workspace', args=[project.id]))
        self.assertEqual(ws_res.status_code, 200)
        ws_html = ws_res.content.decode('utf-8')

        ms_res = self.client.post(
            reverse('execution:milestone_create', args=[project.id]),
            {'title': 'Rilis MVP v1'},
            HTTP_HX_REQUEST='true',
        )
        self.assertEqual(ms_res.status_code, 200)
        milestone = Milestone.objects.get(project=project, title='Rilis MVP v1')
        self.client.post(
            reverse('execution:milestone_toggle', args=[milestone.id]),
            HTTP_HX_REQUEST='true',
        )
        milestone.refresh_from_db()
        self.assertTrue(milestone.is_done)

        self.client.force_login(initiator)
        self.client.post(reverse('execution:open_review', args=[project.id]))
        self.client.post(
            reverse('execution:peer_review_submit', args=[project.id]),
            {'reviewee_id': contributor.id, 'reliability': 5, 'communication': 4, 'contribution': 5},
        )
        self.client.force_login(contributor)
        self.client.post(
            reverse('execution:peer_review_submit', args=[project.id]),
            {'reviewee_id': initiator.id, 'reliability': 4, 'communication': 5, 'contribution': 5},
        )

        contributor.profile.refresh_from_db()
        initiator.profile.refresh_from_db()
        self.assertEqual(contributor.profile.review_count, 1)
        self.assertEqual(contributor.profile.s_rep, Decimal('4.67'))
        self.assertEqual(initiator.profile.review_count, 1)
        self.assertEqual(initiator.profile.s_rep, Decimal('4.67'))

        self.client.force_login(initiator)
        self.client.post(reverse('execution:mark_finished', args=[project.id]))

        self.client.force_login(contributor)
        talent_after = self.client.get(reverse('talents:profile_edit'))
        self.assertEqual(talent_after.context['committed_hours'], 0)
        self.assertEqual(talent_after.context['remaining_hours'], 15)

        editor_html = self.client.get(reverse('portfolio:editor')).content.decode('utf-8')
        self.client.logout()

        # 6. Anonymous public /@slug/ renders verified badge, updated S_rep, and respects UI guards
        pub_res = self.client.get(reverse('public_profile', args=['kontributor_feb']))
        self.assertEqual(pub_res.status_code, 200)
        pub_html = pub_res.content.decode('utf-8')
        self.assertIn('Platform Riset E2E UI', pub_html)
        self.assertIn(localize(Decimal('4.67')), pub_html)
        self.assertIn('1 ulasan', pub_html)

        bad_hover_pair = re.compile(r'class="[^"]*\bbg-primary\b[^"]*\bhover:bg-secondary\b[^"]*"')
        for html in (ws_html, editor_html, pub_html):
            for forbidden in ('from-purple-', 'to-pink-', 'z-[9999]', '✨', 'text-[', '—'):
                self.assertNotIn(forbidden, html)
            self.assertIsNone(bad_hover_pair.search(html))
            self.assertIn('min-h-11', html)
            self.assertIn('cursor-pointer', html)


class LogoIntegrationTests(TestCase):
    @override_settings(DEBUG=True, SSO_UI_DEV_LOGIN=True)
    def test_favicon_static_asset_exists_and_is_linked_on_public_and_auth_routes(self):
        svg_path = settings.BASE_DIR / 'static' / 'images' / 'campumatch-logo.svg'
        self.assertTrue(svg_path.is_file())
        svg_text = svg_path.read_text(encoding='utf-8')
        self.assertIn('aria-label="CampuMatch"', svg_text)
        self.assertNotIn('Campus Match', svg_text)
        self.assertNotIn('<style', svg_text)

        user = sync_sso_user(
            CasUser(
                username='logo.user',
                nama='Logo User',
                npm='2406100001',
                role='mahasiswa',
                kd_org='01.00.12.01',
                org=map_org_code('01.00.12.01'),
            )
        )
        user.profile.slug = 'logo_user'
        user.profile.save(update_fields=['slug'])

        expected_icon_link = '<link rel="icon" type="image/svg+xml" href="/static/images/campumatch-logo.svg">'

        for route in (
            reverse('core:landing'),
            reverse('accounts:dev_login'),
            reverse('public_profile', args=['logo_user']),
        ):
            res = self.client.get(route)
            self.assertEqual(res.status_code, 200)
            self.assertIn(expected_icon_link, res.content.decode('utf-8'))

        self.client.force_login(user)
        profile_res = self.client.get(reverse('accounts:profile'))
        self.assertEqual(profile_res.status_code, 200)
        self.assertIn(expected_icon_link, profile_res.content.decode('utf-8'))

    def test_navbar_and_footer_render_scoped_inline_svg_without_duplicate_ids(self):
        response = self.client.get(reverse('core:landing'))
        self.assertEqual(response.status_code, 200)
        html = response.content.decode('utf-8')

        ids = re.findall(r'\bid="([^"]+)"', html)
        self.assertEqual(len(ids), len(set(ids)))

        for scoped_id in (
            'cm-nav-path',
            'cm-nav-grad',
            'cm-nav-halftone-mask',
            'cm-nav-dots',
            'cm-footer-path',
            'cm-footer-grad',
            'cm-footer-halftone-mask',
            'cm-footer-dots',
        ):
            self.assertIn(scoped_id, ids)

        self.assertIn('width="28"', html)
        self.assertIn('height="28"', html)
        self.assertIn('width="32"', html)
        self.assertIn('height="32"', html)
        self.assertIn('aria-hidden="true"', html)
        self.assertIn('hover:text-accent', html)
        self.assertNotIn('hover:text-primary-press', html)
        self.assertIsNone(re.search(r'<svg\b[^>]*>.*?<style\b', html, re.DOTALL))

    def test_compiled_tailwind_includes_logo_trace_and_reduced_motion(self):
        css_path = settings.BASE_DIR / 'static' / 'css' / 'tailwind.css'
        self.assertTrue(css_path.is_file())
        css_text = css_path.read_text(encoding='utf-8')
        for token in ('.cm-brand-trigger', '.cm-logo-stroke', 'cm-trace', 'prefers-reduced-motion'):
            self.assertIn(token, css_text)

    def test_raw_portfolio_csp_and_isolation_unchanged(self):
        user = sync_sso_user(
            CasUser(
                username='raw.logo',
                nama='Raw Logo',
                npm='2406100002',
                role='mahasiswa',
                kd_org='01.00.12.01',
                org=map_org_code('01.00.12.01'),
            )
        )
        user.profile.slug = 'raw_logo'
        user.profile.save(update_fields=['slug'])
        PortfolioPage.objects.create(
            user=user,
            mode=PortfolioMode.CUSTOM_HTML,
            raw_html='<h1>Portofolio</h1>',
            sanitized_html='<h1>Portofolio</h1>',
        )

        res = self.client.get(reverse('portfolio:raw', args=['raw_logo']))
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res['Content-Security-Policy'], PORTFOLIO_CSP)
        html = res.content.decode('utf-8')
        self.assertNotIn('cm-nav-path', html)
        self.assertNotIn('cm-footer-path', html)
        self.assertNotIn('campumatch-logo.svg', html)


