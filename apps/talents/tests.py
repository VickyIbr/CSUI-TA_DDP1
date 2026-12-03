from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import UserProfile
from apps.talents.models import Skill, SkillAlias, SkillCategory, UserSkill
from apps.talents.services import (
    remove_user_skill,
    resolve_or_create_skill,
    search_skills,
    upsert_user_skill,
)


class TalentsServicesTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.user = User.objects.create_user(username='tirta.ui')
        self.other_user = User.objects.create_user(username='budi.ui')
        self.python_skill = Skill.objects.create(
            name='Python',
            category=SkillCategory.TECH,
            is_verified=True,
        )
        SkillAlias.objects.create(alias_name='Py', skill=self.python_skill)
        SkillAlias.objects.create(alias_name='Python3', skill=self.python_skill)

    def test_resolve_or_create_skill_normalizes_alias(self):
        resolved_alias = resolve_or_create_skill('  py  ')
        self.assertEqual(resolved_alias.id, self.python_skill.id)

        resolved_name = resolve_or_create_skill('PYTHON')
        self.assertEqual(resolved_name.id, self.python_skill.id)

        created = resolve_or_create_skill('Figma Prototyping', category=SkillCategory.DESIGN)
        self.assertFalse(created.is_verified)
        self.assertEqual(created.category, SkillCategory.DESIGN)
        self.assertEqual(resolve_or_create_skill('figma prototyping').id, created.id)

        results = list(search_skills('py'))
        self.assertIn(self.python_skill, results)

    def test_upsert_user_skill_enforces_proficiency_and_url(self):
        user_skill = upsert_user_skill(
            self.user,
            'Py',
            proficiency=4,
            proof_url='https://github.com/tirta',
        )
        self.assertEqual(user_skill.skill_id, self.python_skill.id)
        self.assertEqual(user_skill.proficiency, 4)

        updated = upsert_user_skill(
            self.user,
            'Python3',
            proficiency=5,
            proof_url='https://github.com/tirta/repo',
        )
        self.assertEqual(updated.id, user_skill.id)
        self.assertEqual(updated.proficiency, 5)
        self.assertEqual(UserSkill.objects.filter(user=self.user).count(), 1)

        with self.assertRaises(ValidationError):
            upsert_user_skill(self.user, 'Python', proficiency=6)

        with self.assertRaises(ValidationError):
            upsert_user_skill(self.user, 'Python', proficiency=3, proof_url='javascript:alert(1)')

    def test_remove_user_skill_scopes_to_owner(self):
        user_skill = upsert_user_skill(self.user, 'Python', proficiency=4)
        self.assertFalse(remove_user_skill(self.other_user, user_skill.id))
        self.assertTrue(UserSkill.objects.filter(id=user_skill.id).exists())

        self.assertTrue(remove_user_skill(self.user, user_skill.id))
        self.assertFalse(UserSkill.objects.filter(id=user_skill.id).exists())

    def test_seed_skills_command_is_idempotent(self):
        call_command('seed_skills')
        first_count = Skill.objects.count()
        first_alias_count = SkillAlias.objects.count()
        self.assertGreaterEqual(first_count, 30)

        call_command('seed_skills')
        self.assertEqual(Skill.objects.count(), first_count)
        self.assertEqual(SkillAlias.objects.count(), first_alias_count)


class TalentsViewsTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.user = User.objects.create_user(username='tirta.ui')
        self.other_user = User.objects.create_user(username='budi.ui')
        UserProfile.objects.create(user=self.user, npm='2306111111', role='mahasiswa')
        UserProfile.objects.create(user=self.other_user, npm='2306222222', role='mahasiswa')
        self.skill = Skill.objects.create(name='Django', category=SkillCategory.TECH, is_verified=True)
        SkillAlias.objects.create(alias_name='DRF-Alt', skill=self.skill)

    def test_anonymous_redirects_to_login(self):
        response = self.client.get(reverse('talents:profile_edit'))
        self.assertEqual(response.status_code, 302)
        self.assertIn('/accounts/login/', response['Location'])

    def test_profile_edit_updates_slug_headline_and_social_links(self):
        self.client.force_login(self.user)
        response = self.client.post(
            reverse('talents:profile_edit'),
            {
                'slug': 'Tirta_UI',
                'display_name': 'Tirta Mahasiswa',
                'headline': 'Backend & Data',
                'bio': 'Antusias lintas fakultas.',
                'github': 'https://github.com/tirta',
                'linkedin': 'https://linkedin.com/in/tirta',
            },
        )
        self.assertRedirects(response, reverse('talents:profile_edit'))
        profile = UserProfile.objects.get(user=self.user)
        self.assertEqual(profile.slug, 'tirta_ui')
        self.assertEqual(profile.headline, 'Backend & Data')
        self.assertEqual(
            profile.social_links,
            {'github': 'https://github.com/tirta', 'linkedin': 'https://linkedin.com/in/tirta'},
        )

    def test_profile_edit_rejects_reserved_slug(self):
        self.client.force_login(self.user)
        response = self.client.post(
            reverse('talents:profile_edit'),
            {'slug': 'admin', 'display_name': 'Tirta'},
        )
        self.assertEqual(response.status_code, 200)
        self.assertFormError(response.context['profile_form'], 'slug', 'Handle tersebut dicadangkan oleh sistem dan tidak dapat digunakan.')

    def test_htmx_skill_add_autocomplete_and_owner_scoped_delete(self):
        self.client.force_login(self.user)

        autocomplete = self.client.get(reverse('talents:skill_search'), {'skill_name': 'Dja'})
        self.assertEqual(autocomplete.status_code, 200)
        self.assertContains(autocomplete, 'Django')

        add_res = self.client.post(
            reverse('talents:skill_add'),
            {'skill_name': 'DRF-Alt', 'category': SkillCategory.TECH, 'proficiency': 4, 'proof_url': 'https://github.com/tirta/p1'},
            HTTP_HX_REQUEST='true',
        )
        self.assertEqual(add_res.status_code, 200)
        self.assertContains(add_res, 'Django')
        user_skill = UserSkill.objects.get(user=self.user, skill=self.skill)

        # Other user cannot delete Tirta's skill
        self.client.force_login(self.other_user)
        forbidden_del = self.client.post(
            reverse('talents:skill_delete', args=[user_skill.id]),
            HTTP_HX_REQUEST='true',
        )
        self.assertEqual(forbidden_del.status_code, 404)
        self.assertTrue(UserSkill.objects.filter(id=user_skill.id).exists())

        # Owner deletes skill via HTMX
        self.client.force_login(self.user)
        del_res = self.client.post(
            reverse('talents:skill_delete', args=[user_skill.id]),
            HTTP_HX_REQUEST='true',
        )
        self.assertEqual(del_res.status_code, 200)
        self.assertFalse(UserSkill.objects.filter(id=user_skill.id).exists())

    def test_availability_update_view(self):
        self.client.force_login(self.user)
        response = self.client.post(
            reverse('talents:availability_update'),
            {'weekly_available_hours': 18, 'busy_notes': 'Kosong sore hari'},
        )
        self.assertRedirects(response, reverse('talents:profile_edit'))
        profile = UserProfile.objects.get(user=self.user)
        self.assertEqual(profile.weekly_available_hours, 18)
        self.assertEqual(profile.busy_notes, 'Kosong sore hari')

    def test_talents_and_account_templates_respect_ui_guards(self):
        self.client.force_login(self.user)
        edit_html = self.client.get(reverse('talents:profile_edit')).content.decode('utf-8')
        account_html = self.client.get(reverse('accounts:profile')).content.decode('utf-8')

        for html in (edit_html, account_html):
            for forbidden in ('from-purple-', 'to-pink-', 'z-[9999]', '✨', 'text-[', '—'):
                self.assertNotIn(forbidden, html)
            self.assertIn('min-h-11', html)
            self.assertIn('cursor-pointer', html)

        self.assertIn('#skill-matrix', edit_html)
        self.assertIn('id="skill-matrix"', edit_html)
        self.assertIn('min-h-12', edit_html)
        self.assertIn('Belum ada ulasan', account_html)


