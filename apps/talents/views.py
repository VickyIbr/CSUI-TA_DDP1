"""Views for profile editing, weekly bandwidth updates, and HTMX skill matrices."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.http import Http404, HttpResponse
from django.shortcuts import redirect, render
from django.utils.html import format_html_join
from django.views.decorators.http import require_GET, require_POST

from apps.accounts.models import UserProfile
from apps.projects.services import get_user_committed_hours
from apps.talents.forms import AvailabilityForm, ProfileEditorForm, UserSkillForm
from apps.talents.models import UserSkill
from apps.talents.services import remove_user_skill, search_skills, upsert_user_skill


def _build_profile_context(
    user,
    *,
    profile_form=None,
    availability_form=None,
    skill_form=None,
):
    profile, _ = UserProfile.objects.get_or_create(user=user)
    committed_hours = get_user_committed_hours(user)
    return {
        'profile': profile,
        'profile_form': profile_form or ProfileEditorForm(instance=profile),
        'availability_form': availability_form or AvailabilityForm(instance=profile),
        'skill_form': skill_form or UserSkillForm(),
        'user_skills': UserSkill.objects.select_related('skill').filter(user=user),
        'committed_hours': committed_hours,
        'remaining_hours': profile.effective_available_hours(committed_hours),
    }


@login_required
def profile_edit_view(request):
    """Render and save the authenticated user's profile and competence matrix."""
    profile, _ = UserProfile.objects.get_or_create(user=request.user)
    if request.method == 'POST':
        form = ProfileEditorForm(request.POST, instance=profile)
        if form.is_valid():
            form.save()
            messages.success(request, 'Profil berhasil diperbarui.')
            return redirect('talents:profile_edit')
        return render(
            request,
            'talents/profile_edit.html',
            _build_profile_context(request.user, profile_form=form),
        )

    return render(
        request,
        'talents/profile_edit.html',
        _build_profile_context(request.user),
    )


@login_required
@require_POST
def availability_update_view(request):
    """Update the user's weekly available hours and busy notes."""
    profile, _ = UserProfile.objects.get_or_create(user=request.user)
    form = AvailabilityForm(request.POST, instance=profile)
    if form.is_valid():
        form.save()
        messages.success(request, 'Ketersediaan mingguan berhasil diperbarui.')
        return redirect('talents:profile_edit')

    return render(
        request,
        'talents/profile_edit.html',
        _build_profile_context(request.user, availability_form=form),
    )


@login_required
@require_GET
def skill_autocomplete_view(request):
    """Return escaped HTML skill suggestions for HTMX autocomplete."""
    query = request.GET.get('skill_name') or request.GET.get('q', '')
    skills = search_skills(query)
    items = format_html_join(
        '',
        '<button type="button" class="block w-full text-left px-3 py-2 text-sm" data-skill-name="{}">{}</button>',
        ((skill.name, f'{skill.name} ({skill.get_category_display()})') for skill in skills),
    )
    return HttpResponse(items)


@login_required
@require_POST
def skill_add_view(request):
    """Add or update a canonical skill on the current user's matrix."""
    form = UserSkillForm(request.POST)
    skill_error = ''
    if form.is_valid():
        try:
            upsert_user_skill(
                request.user,
                form.cleaned_data['skill_name'],
                proficiency=form.cleaned_data['proficiency'],
                proof_url=form.cleaned_data['proof_url'],
                category=form.cleaned_data['category'],
            )
        except ValidationError as exc:
            skill_error = '; '.join(exc.messages)
    else:
        skill_error = '; '.join(
            msg for errors in form.errors.values() for msg in errors
        )

    if request.headers.get('HX-Request') == 'true':
        return render(
            request,
            'talents/partials/skill_matrix.html',
            {
                'user_skills': UserSkill.objects.select_related('skill').filter(user=request.user),
                'skill_form': UserSkillForm() if not skill_error else form,
                'skill_error': skill_error,
            },
        )

    if skill_error:
        messages.error(request, skill_error)
    else:
        messages.success(request, 'Keahlian berhasil disimpan.')
    return redirect('talents:profile_edit')


@login_required
@require_POST
def skill_delete_view(request, pk: int):
    """Delete an owned UserSkill or raise Http404."""
    if not remove_user_skill(request.user, pk):
        raise Http404('Keahlian tidak ditemukan.')

    if request.headers.get('HX-Request') == 'true':
        return render(
            request,
            'talents/partials/skill_matrix.html',
            {
                'user_skills': UserSkill.objects.select_related('skill').filter(user=request.user),
                'skill_form': UserSkillForm(),
            },
        )

    messages.success(request, 'Keahlian berhasil dihapus.')
    return redirect('talents:profile_edit')
