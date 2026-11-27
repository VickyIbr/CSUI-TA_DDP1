from django.conf import settings
from django.db import models


class UserProfile(models.Model):
    """Institutional SSO UI metadata linked 1:1 with Django's built-in User."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='profile',
    )
    npm = models.CharField(max_length=32, blank=True, db_index=True)
    nip = models.CharField(max_length=32, blank=True, db_index=True)
    role = models.CharField(max_length=64, blank=True)
    kd_org = models.CharField(max_length=32, blank=True)
    faculty = models.CharField(max_length=150, blank=True)
    short_faculty = models.CharField(max_length=64, blank=True)
    study_program = models.CharField(max_length=150, blank=True)
    program_type = models.CharField(max_length=64, blank=True)
    display_name = models.CharField(max_length=150, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    @property
    def full_name(self) -> str:
        """Return preferred display name, falling back to User full name or username."""
        return self.display_name or self.user.get_full_name() or self.user.username

    def __str__(self) -> str:
        identifier = self.npm or self.nip or 'SSO'
        return f'{self.user.username} ({identifier})'
