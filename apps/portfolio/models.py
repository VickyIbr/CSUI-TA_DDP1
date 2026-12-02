from django.conf import settings
from django.db import models


class PortfolioMode(models.TextChoices):
    PROFILE_CARD = 'PROFILE_CARD', 'Profil Sosial Standar'
    CUSTOM_HTML = 'CUSTOM_HTML', 'Halaman HTML Kustom'


class PortfolioPage(models.Model):
    """Public /@<slug>/ display configuration and sanitized static HTML payload."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='portfolio_page',
    )
    mode = models.CharField(
        max_length=16,
        choices=PortfolioMode.choices,
        default=PortfolioMode.PROFILE_CARD,
    )
    raw_html = models.TextField(blank=True, default='')
    sanitized_html = models.TextField(blank=True, default='')
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self) -> str:
        return f'{self.user.username} ({self.mode})'
