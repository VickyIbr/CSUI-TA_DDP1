from decimal import Decimal

from django.conf import settings
from django.core.validators import MaxValueValidator
from django.db import models

from apps.talents.validators import validate_public_slug, validate_social_links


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
    slug = models.CharField(
        max_length=30,
        unique=True,
        null=True,
        blank=True,
        validators=[validate_public_slug],
    )
    headline = models.CharField(max_length=140, blank=True, default='')
    bio = models.TextField(max_length=1000, blank=True, default='')
    social_links = models.JSONField(
        default=dict,
        blank=True,
        validators=[validate_social_links],
    )
    weekly_available_hours = models.PositiveSmallIntegerField(
        default=10,
        validators=[MaxValueValidator(40)],
    )
    busy_notes = models.CharField(max_length=200, blank=True, default='')
    s_rep = models.DecimalField(
        max_digits=3,
        decimal_places=2,
        default=Decimal('3.50'),
    )
    review_count = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def clean(self):
        super().clean()
        if self.slug is not None:
            cleaned_slug = self.slug.strip().lower()
            self.slug = cleaned_slug or None

    def save(self, *args, **kwargs):
        if self.slug is not None:
            cleaned_slug = self.slug.strip().lower()
            self.slug = cleaned_slug or None
        super().save(*args, **kwargs)

    @property
    def is_student(self) -> bool:
        """Return True for UI mahasiswa accounts, False for dosen/staff without NPM."""
        return bool(self.npm.strip()) or self.role.strip().lower() == 'mahasiswa'

    def effective_available_hours(self, committed_hours: int = 0) -> int:
        """Return remaining weekly capacity after subtracting active project commitments."""
        return max(0, self.weekly_available_hours - max(0, committed_hours))

    @property
    def full_name(self) -> str:
        """Return preferred display name, falling back to User full name or username."""
        return self.display_name or self.user.get_full_name() or self.user.username

    def __str__(self) -> str:
        identifier = self.npm or self.nip or 'SSO'
        return f'{self.user.username} ({identifier})'
