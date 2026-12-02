"""Views for anonymous public /@<slug>/ profiles, raw sandbox, and portfolio editor."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET

from apps.accounts.models import UserProfile
from apps.portfolio.forms import PortfolioEditorForm
from apps.portfolio.models import PortfolioMode, PortfolioPage
from apps.portfolio.sanitizer import PortfolioValidationError
from apps.portfolio.services import (
    get_or_create_portfolio,
    get_verified_projects_for_user,
    save_portfolio_page,
)
from apps.talents.models import UserSkill


@require_GET
def public_profile_view(request, slug: str):
    """Render anonymous-accessible public /@<slug>/ profile or sandboxed custom HTML."""
    profile = get_object_or_404(
        UserProfile.objects.select_related('user'),
        slug=slug.strip().lower(),
    )
    portfolio = PortfolioPage.objects.filter(user=profile.user).first()
    if portfolio is None:
        portfolio = PortfolioPage(user=profile.user, mode=PortfolioMode.PROFILE_CARD)

    user_skills = list(UserSkill.objects.select_related('skill').filter(user=profile.user))
    verified_projects = get_verified_projects_for_user(profile.user)
    is_owner = bool(request.user.is_authenticated and request.user.id == profile.user_id)

    return render(
        request,
        'portfolio/public_profile.html',
        {
            'profile': profile,
            'portfolio': portfolio,
            'user_skills': user_skills,
            'verified_projects': verified_projects,
            'is_owner': is_owner,
        },
    )


@require_GET
def portfolio_sandbox_raw_view(request, slug: str):
    """Serve sanitized user HTML on /portfolio/raw/<slug>/ hardened by middleware CSP."""
    profile = get_object_or_404(UserProfile, slug=slug.strip().lower())
    portfolio = get_object_or_404(PortfolioPage, user=profile.user)
    return HttpResponse(portfolio.sanitized_html, content_type='text/html; charset=utf-8')


@login_required
def portfolio_editor_view(request):
    """Edit the authenticated user's public display mode and sanitized HTML payload."""
    profile, _ = UserProfile.objects.get_or_create(user=request.user)
    portfolio = get_or_create_portfolio(request.user)

    if request.method == 'POST':
        form = PortfolioEditorForm(request.POST, request.FILES, instance=portfolio)
        if form.is_valid():
            try:
                save_portfolio_page(
                    request.user,
                    mode=form.cleaned_data['mode'],
                    raw_html=form.cleaned_data['raw_html'],
                )
                messages.success(request, 'Portofolio berhasil disimpan dan disanitasi.')
                return redirect('portfolio:editor')
            except PortfolioValidationError as exc:
                form.add_error(None, str(exc))
    else:
        form = PortfolioEditorForm(instance=portfolio)

    return render(
        request,
        'portfolio/editor.html',
        {'form': form, 'portfolio': portfolio, 'profile': profile},
    )
