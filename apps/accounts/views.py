"""Views for SSO UI CAS authentication, profile identity, and dev mock login."""

from xml.sax.saxutils import escape

from django.conf import settings
from django.contrib import auth
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from apps.accounts.cas import (
    CasError,
    build_login_url,
    build_logout_url,
    parse_cas_response,
    validate_ticket,
)
from apps.accounts.services import sync_sso_user


def _get_safe_next_url(request, candidate: str | None) -> str:
    if candidate and url_has_allowed_host_and_scheme(
        url=candidate,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return candidate
    return reverse('accounts:profile')


def _get_service_url(request) -> str:
    configured = getattr(settings, 'SSO_UI_SERVICE_URL', '').strip()
    if configured:
        return configured
    return request.build_absolute_uri(reverse('accounts:callback'))


def sso_login(request):
    """Redirect user to SSO UI CAS login (or dev login when enabled in DEBUG)."""
    request.session['sso_next'] = _get_safe_next_url(request, request.GET.get('next'))
    if settings.DEBUG and settings.SSO_UI_DEV_LOGIN and request.GET.get('cas') != '1':
        return redirect('accounts:dev_login')

    login_url = build_login_url(
        settings.SSO_UI_CAS_URL,
        _get_service_url(request),
        renew=request.GET.get('renew') == '1',
    )
    return redirect(login_url)


def sso_callback(request):
    """Validate CAS service ticket, synchronize user profile, and establish session."""
    ticket = request.GET.get('ticket', '').strip()
    if not ticket:
        return render(
            request,
            'accounts/auth_error.html',
            {
                'error_title': 'Tiket SSO Tidak Ditemukan',
                'error_message': 'Permintaan callback SSO UI tidak menyertakan parameter tiket yang valid.',
            },
            status=400,
        )

    try:
        cas_user = validate_ticket(
            ticket,
            _get_service_url(request),
            cas_url=settings.SSO_UI_CAS_URL,
            version=settings.SSO_UI_CAS_VERSION,
            timeout=settings.SSO_UI_TIMEOUT_SECONDS,
        )
        user = sync_sso_user(cas_user)
    except CasError as exc:
        return render(
            request,
            'accounts/auth_error.html',
            {
                'error_title': 'Autentikasi SSO UI Gagal',
                'error_message': str(exc),
            },
            status=401,
        )

    if not user.is_active:
        return render(
            request,
            'accounts/auth_error.html',
            {
                'error_title': 'Akun Tidak Aktif',
                'error_message': 'Akun Anda dinonaktifkan dan tidak dapat masuk ke CampuMatch.',
            },
            status=403,
        )

    auth.login(request, user, backend='django.contrib.auth.backends.ModelBackend')
    next_url = _get_safe_next_url(request, request.session.pop('sso_next', None))
    return redirect(next_url)


@require_POST
def sso_logout(request):
    """Log out locally and optionally redirect to global SSO UI CAS logout."""
    auth.logout(request)
    use_cas_logout = request.POST.get('cas_logout') == '1' or settings.SSO_UI_LOGOUT_CAS
    if use_cas_logout:
        return_url = request.build_absolute_uri(reverse('core:landing'))
        return redirect(build_logout_url(settings.SSO_UI_CAS_URL, return_url))
    return redirect('core:landing')


@login_required
def profile_view(request):
    """Render the signed-in user's identity and institutional metadata."""
    profile = getattr(request.user, 'profile', None)
    return render(request, 'accounts/profile.html', {'profile': profile})


def dev_login_view(request):
    """DEBUG-only mock login form routed through the real CAS XML parser."""
    if not (settings.DEBUG and settings.SSO_UI_DEV_LOGIN):
        raise Http404()

    if request.method == 'POST':
        username = request.POST.get('username', '').strip()
        nama = request.POST.get('nama', '').strip()
        npm = request.POST.get('npm', '').strip()
        nip = request.POST.get('nip', '').strip()
        role = request.POST.get('role', '').strip()
        kd_org = request.POST.get('kd_org', '').strip()
        email = request.POST.get('email', '').strip()

        if not username:
            return render(
                request,
                'accounts/dev_login.html',
                {
                    'error_message': 'Username SSO wajib diisi.',
                    'form_data': request.POST,
                },
                status=400,
            )

        xml_payload = (
            '<cas:serviceResponse xmlns:cas="http://www.yale.edu/tp/cas">'
            '<cas:authenticationSuccess>'
            f'<cas:user>{escape(username)}</cas:user>'
            '<cas:attributes>'
            f'<cas:nama>{escape(nama or username)}</cas:nama>'
            f'<cas:npm>{escape(npm)}</cas:npm>'
            f'<cas:nip>{escape(nip)}</cas:nip>'
            f'<cas:peran_user>{escape(role)}</cas:peran_user>'
            f'<cas:kd_org>{escape(kd_org)}</cas:kd_org>'
            f'<cas:email>{escape(email)}</cas:email>'
            '</cas:attributes>'
            '</cas:authenticationSuccess>'
            '</cas:serviceResponse>'
        )
        cas_user = parse_cas_response(xml_payload, '2.0')
        user = sync_sso_user(cas_user)
        if not user.is_active:
            return render(
                request,
                'accounts/auth_error.html',
                {
                    'error_title': 'Akun Tidak Aktif',
                    'error_message': 'Akun Anda dinonaktifkan dan tidak dapat masuk ke CampuMatch.',
                },
                status=403,
            )

        auth.login(request, user, backend='django.contrib.auth.backends.ModelBackend')
        next_url = _get_safe_next_url(request, request.session.pop('sso_next', None))
        return redirect(next_url)

    return render(request, 'accounts/dev_login.html', {'form_data': {}})
