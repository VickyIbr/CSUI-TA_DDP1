from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from apps.accounts.models import UserProfile
from apps.execution.models import Milestone, PeerReview
from apps.execution.services import (
    ExecutionError,
    ExecutionPermissionError,
    create_milestone,
    mark_work_finished,
    open_peer_review_window,
    submit_peer_review,
    toggle_milestone,
    try_reveal_peer_reviews,
)
from apps.projects.models import (
    Project,
    ProjectCategory,
    ProjectMembership,
    ProjectRole,
)
from apps.projects.services import (
    close_recruitment,
    get_user_committed_hours,
    get_user_verified_projects,
    publish_project,
)


class ExecutionServicesTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.initiator = User.objects.create_user(username='exec_init.ui')
        self.member = User.objects.create_user(username='exec_mem.ui')
        self.outsider = User.objects.create_user(username='exec_out.ui')

        UserProfile.objects.create(user=self.initiator, npm='2306300001', role='mahasiswa', weekly_available_hours=15)
        UserProfile.objects.create(user=self.member, npm='2306300002', role='mahasiswa', weekly_available_hours=15)
        UserProfile.objects.create(user=self.outsider, npm='2306300003', role='mahasiswa', weekly_available_hours=15)

        self.project = Project.objects.create(
            initiator=self.initiator,
            title='Proyek Eksekusi UI',
            category=ProjectCategory.STARTUP_PRODUCT,
            problem_statement='Kolaborasi eksekusi lintas fakultas.',
            target_output='Produk MVP',
        )
        self.role = ProjectRole.objects.create(
            project=self.project,
            title='Engineer',
            slots=2,
            min_hours_per_week=6,
        )
        publish_project(self.project, self.initiator)
        ProjectMembership.objects.create(project=self.project, role=self.role, user=self.member)

    def test_milestones_require_closed_recruitment_and_membership(self):
        # Cannot create while OPEN_RECRUITMENT
        with self.assertRaises(ExecutionError):
            create_milestone(self.project, self.initiator, 'Setup Repo')

        close_recruitment(self.project, self.initiator)
        self.project.refresh_from_db()

        with self.assertRaises(ExecutionPermissionError):
            create_milestone(self.project, self.outsider, 'Unauthorized')

        ms = create_milestone(self.project, self.member, 'Setup Repo', assignee=self.member)
        self.assertFalse(ms.is_done)

        toggled = toggle_milestone(ms, self.initiator)
        self.assertTrue(toggled.is_done)
        self.assertIsNotNone(toggled.completed_at)

    def test_double_blind_eager_reveal_updates_s_rep(self):
        close_recruitment(self.project, self.initiator)
        self.project.refresh_from_db()
        open_peer_review_window(self.project, self.initiator)

        # First rating stays hidden
        r1 = submit_peer_review(self.project, self.initiator, self.member, 5, 4, 5)
        self.assertFalse(r1.is_revealed)
        member_profile = UserProfile.objects.get(user=self.member)
        self.assertEqual(member_profile.review_count, 0)
        self.assertEqual(member_profile.s_rep, Decimal('3.50'))

        # Second rating completes all required directed pairs -> eager reveal
        r2 = submit_peer_review(self.project, self.member, self.initiator, 4, 4, 4)
        r1.refresh_from_db()
        r2.refresh_from_db()
        self.assertTrue(r1.is_revealed)
        self.assertTrue(r2.is_revealed)

        member_profile.refresh_from_db()
        initiator_profile = UserProfile.objects.get(user=self.initiator)
        self.assertEqual(member_profile.review_count, 1)
        self.assertEqual(member_profile.s_rep, Decimal('4.67'))
        self.assertEqual(initiator_profile.review_count, 1)
        self.assertEqual(initiator_profile.s_rep, Decimal('4.00'))

    def test_lazy_reveal_on_expired_window(self):
        close_recruitment(self.project, self.initiator)
        self.project.refresh_from_db()
        open_peer_review_window(self.project, self.initiator)

        r1 = submit_peer_review(self.project, self.initiator, self.member, 5, 5, 5)
        self.assertFalse(r1.is_revealed)

        # Simulate window expiration without full submissions
        self.project.peer_review_closes_at = timezone.now() - timedelta(minutes=1)
        self.project.save(update_fields=['peer_review_closes_at'])

        revealed_now = try_reveal_peer_reviews(self.project)
        self.assertTrue(revealed_now)
        r1.refresh_from_db()
        self.assertTrue(r1.is_revealed)

        member_profile = UserProfile.objects.get(user=self.member)
        self.assertEqual(member_profile.s_rep, Decimal('5.00'))
        self.assertEqual(member_profile.review_count, 1)

    def test_self_review_and_duplicate_blocked(self):
        close_recruitment(self.project, self.initiator)
        self.project.refresh_from_db()
        open_peer_review_window(self.project, self.initiator)

        with self.assertRaises(ExecutionError):
            submit_peer_review(self.project, self.initiator, self.initiator, 5, 5, 5)

        submit_peer_review(self.project, self.initiator, self.member, 4, 4, 4)
        with self.assertRaises(ExecutionError):
            submit_peer_review(self.project, self.initiator, self.member, 5, 5, 5)

        with self.assertRaises(ExecutionPermissionError):
            submit_peer_review(self.project, self.outsider, self.member, 5, 5, 5)

    def test_mark_work_finished_releases_hours_and_keeps_verified_badge(self):
        close_recruitment(self.project, self.initiator)
        self.project.refresh_from_db()
        self.assertEqual(get_user_committed_hours(self.member), 6)

        with self.assertRaises(ExecutionPermissionError):
            mark_work_finished(self.project, self.member)

        mark_work_finished(self.project, self.initiator)
        self.project.refresh_from_db()
        self.assertTrue(self.project.is_work_finished)
        self.assertEqual(get_user_committed_hours(self.member), 0)
        self.assertIn(self.project, list(get_user_verified_projects(self.member)))
        self.assertIn(self.project, list(get_user_verified_projects(self.initiator)))
