from django.db import models
from django.utils.translation import gettext_lazy as _

class Project(models.Model):
    """Model representing a recruitment project."""

    class Status(models.TextChoices):
        DRAFT = 'draft', _('Draft')
        OPEN = 'open', _('Open')
        CLOSED = 'closed', _('Closed')
        ARCHIVED = 'archived', _('Archived')

    title = models.CharField(_('title'), max_length=200)
    description = models.TextField(_('description'), blank=True)
    organization = models.CharField(_('organization'), max_length=200, blank=True)
    status = models.CharField(
        _('status'),
        max_length=20,
        choices=Status.choices,
        default=Status.DRAFT,
    )
    start_date = models.DateField(_('start date'), null=True, blank=True)
    end_date = models.DateField(_('end date'), null=True, blank=True)
    created_at = models.DateTimeField(_('created at'), auto_now_add=True)
    updated_at = models.DateTimeField(_('updated at'), auto_now=True)

    class Meta:
        verbose_name = _('project')
        verbose_name_plural = _('projects')
        ordering = ['-created_at']

    def __str__(self) -> str:
        return self.title

class OpenRole(models.Model):
    """Model representing an open role in a project."""
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name='roles')
    role_name = models.CharField(_('role name'), max_length=100)
    slots_available = models.PositiveIntegerField(_('slots available'), default=1)
    hours_per_week = models.PositiveIntegerField(_('hours per week'), default=10)
    description = models.TextField(_('description'), blank=True)
    skills_required = models.CharField(_('skills required'), max_length=500, help_text=_('Comma-separated list of skills'))
    is_open = models.BooleanField(_('is open'), default=True)

    class Meta:
        verbose_name = _('open role')
        verbose_name_plural = _('open roles')

    def __str__(self) -> str:
        return f"{self.role_name} - {self.project.title}"
