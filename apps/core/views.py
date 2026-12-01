from django.core.exceptions import ObjectDoesNotExist
from django.views.generic import TemplateView

from apps.projects.models import Project, ProjectState
from apps.talents.models import Skill

UI_FACULTY_COUNT = 18


def _get_user_profile(user):
    """Safely resolve UserProfile without failing for superusers lacking a profile."""
    if not getattr(user, 'is_authenticated', False):
        return None
    try:
        return user.profile
    except ObjectDoesNotExist:
        return None


class LandingPageView(TemplateView):
    template_name = 'core/landing.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        user_profile = _get_user_profile(self.request.user)
        context.update(
            {
                'open_projects_count': Project.objects.filter(
                    state=ProjectState.OPEN_RECRUITMENT
                ).count(),
                'canonical_skills_count': Skill.objects.count(),
                'faculty_count': UI_FACULTY_COUNT,
                'user_profile': user_profile,
                'is_student_user': bool(user_profile and user_profile.is_student),
            }
        )
        return context
