"""Account provisioning and synchronization services for SSO UI."""

from django.contrib.auth import get_user_model
from django.db import transaction

from apps.accounts.cas import CasError, CasUser
from apps.accounts.models import UserProfile


@transaction.atomic
def sync_sso_user(cas_user: CasUser):
    """Create or update a Django User and UserProfile from a validated CasUser."""
    username = cas_user.username.strip()
    if not username:
        raise CasError('INVALID_USER', 'CAS response did not include a username')

    User = get_user_model()
    user, created = User.objects.get_or_create(username=username)
    if created:
        user.set_unusable_password()

    full_name = (cas_user.nama or username).strip()
    first_name, _, last_name = full_name.partition(' ')
    user.first_name = first_name[:150]
    user.last_name = last_name[:150]
    if cas_user.email:
        user.email = cas_user.email
    user.save()

    profile, _ = UserProfile.objects.get_or_create(user=user)
    profile.npm = cas_user.npm
    profile.nip = cas_user.nip
    profile.role = cas_user.role
    profile.kd_org = cas_user.kd_org
    if cas_user.org is not None:
        profile.faculty = cas_user.org.faculty
        profile.short_faculty = cas_user.org.fak
        profile.study_program = cas_user.org.study_program
        profile.program_type = cas_user.org.program_type
    else:
        profile.faculty = ''
        profile.short_faculty = ''
        profile.study_program = ''
        profile.program_type = ''

    if not profile.display_name:
        profile.display_name = full_name[:150]

    profile.save()
    return user
