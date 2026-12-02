from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import UserProfile
from apps.portfolio.models import PortfolioMode, PortfolioPage
from apps.portfolio.sanitizer import MAX_HTML_BYTES, PORTFOLIO_CSP
from apps.talents.models import Skill, SkillCategory, UserSkill


class PortfolioViewsAndSecurityTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.user = User.objects.create_user(username='tirta.ui')
        self.profile = UserProfile.objects.create(
            user=self.user,
            npm='2306400001',
            role='mahasiswa',
            faculty='Fakultas Ilmu Komputer',
            study_program='Ilmu Komputer',
            slug='tirta',
            headline='Fullstack & UI/UX',
            bio='Suka proyek lintas fakultas.',
        )
        skill = Skill.objects.create(name='FastAPI', category=SkillCategory.TECH)
        UserSkill.objects.create(user=self.user, skill=skill, proficiency=4)

    def test_anonymous_public_profile_default_card_and_404(self):
        res = self.client.get(reverse('public_profile', args=['tirta']))
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, 'FastAPI')
        self.assertNotContains(res, '<iframe')

        missing = self.client.get(reverse('public_profile', args=['tidak_ada']))
        self.assertEqual(missing.status_code, 404)

    def test_anonymous_portfolio_editor_redirects_to_login(self):
        res = self.client.get(reverse('portfolio:editor'))
        self.assertEqual(res.status_code, 302)
        self.assertIn('/accounts/login/', res['Location'])

    def test_custom_html_strips_scripts_renders_sandbox_and_sets_raw_csp(self):
        self.client.force_login(self.user)
        save_res = self.client.post(
            reverse('portfolio:editor'),
            {
                'mode': PortfolioMode.CUSTOM_HTML,
                'raw_html': '<h1>Halo UI</h1><script>alert(1)</script><p onclick="alert(2)">Aman</p>',
            },
        )
        self.assertRedirects(save_res, reverse('portfolio:editor'))

        portfolio = PortfolioPage.objects.get(user=self.user)
        self.assertEqual(portfolio.mode, PortfolioMode.CUSTOM_HTML)
        self.assertNotIn('<script', portfolio.sanitized_html)
        self.assertNotIn('onclick', portfolio.sanitized_html)
        self.assertIn('<h1>Halo UI</h1>', portfolio.sanitized_html)

        self.client.logout()
        public_res = self.client.get(reverse('public_profile', args=['tirta']))
        self.assertEqual(public_res.status_code, 200)
        self.assertContains(public_res, 'sandbox=""')
        self.assertNotContains(public_res, 'allow-scripts')
        self.assertNotContains(public_res, 'allow-same-origin')

        raw_res = self.client.get(reverse('portfolio:raw', args=['tirta']))
        self.assertEqual(raw_res.status_code, 200)
        self.assertEqual(raw_res['Content-Security-Policy'], PORTFOLIO_CSP)
        self.assertEqual(raw_res['X-Content-Type-Options'], 'nosniff')
        self.assertNotIn(b'<script', raw_res.content)

    def test_oversized_html_payload_rejected_by_editor(self):
        self.client.force_login(self.user)
        oversized = '<p>' + ('x' * MAX_HTML_BYTES) + '</p>'
        res = self.client.post(
            reverse('portfolio:editor'),
            {'mode': PortfolioMode.CUSTOM_HTML, 'raw_html': oversized},
        )
        self.assertEqual(res.status_code, 200)
        self.assertFalse(res.context['form'].is_valid())
