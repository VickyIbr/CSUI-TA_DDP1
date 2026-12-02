import os
import re
import tempfile
from pathlib import Path
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import reverse

from apps.accounts.cas import CasUser
from apps.accounts.org_mapper import map_org_code
from apps.accounts.services import sync_sso_user
from apps.projects.models import Project, ProjectState
from apps.talents.models import Skill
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
