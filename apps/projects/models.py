from django.db import models
from django.utils.translation import gettext_lazy as _
from django.utils.text import slugify


class Project(models.Model):
    """Model representing a recruitment project."""

    class Category(models.TextChoices):
        LOMBA = 'lomba', _('Lomba')
        HACKATHON = 'hackathon', _('Hackathon')
        PROYEK = 'proyek', _('Proyek Kuliah')
        RISET = 'riset', _('Riset & Publikasi')
        SIDEPROJECT = 'sideproject', _('Side Project / Startup')

    class Status(models.TextChoices):
        DRAFT = 'draft', _('Draft')
        OPEN = 'open', _('Open')
        CLOSED = 'closed', _('Closed')
        ARCHIVED = 'archived', _('Archived')

    title = models.CharField(_('title'), max_length=200)
    slug = models.SlugField(_('slug'), max_length=220, unique=True, blank=True)
    category = models.CharField(
        _('category'),
        max_length=20,
        choices=Category.choices,
        default=Category.PROYEK,
    )
    description = models.TextField(_('description'), blank=True)
    target_output = models.TextField(_('target output'), blank=True, help_text=_('e.g., "Juara 1 Gemastik", "MVP Aplikasi Web"'))
    organization = models.CharField(_('organization'), max_length=200, blank=True)
    status = models.CharField(
        _('status'),
        max_length=20,
        choices=Status.choices,
        default=Status.DRAFT,
    )
    start_date = models.DateField(_('start date'), null=True, blank=True)
    end_date = models.DateField(_('end date'), null=True, blank=True)
    creator = models.ForeignKey(
        'auth.User',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='created_projects'
    )
    is_creator_leader = models.BooleanField(_('is creator leader'), default=True)
    created_at = models.DateTimeField(_('created at'), auto_now_add=True)
    updated_at = models.DateTimeField(_('updated at'), auto_now=True)

    class Meta:
        verbose_name = _('project')
        verbose_name_plural = _('projects')
        ordering = ['-created_at']

    def __str__(self) -> str:
        return self.title

    def save(self, *args, **kwargs):
        if not self.slug:
            base_slug = slugify(self.title)
            slug = base_slug
            counter = 1
            while Project.objects.filter(slug=slug).exists():
                slug = f"{base_slug}-{counter}"
                counter += 1
            self.slug = slug
        super().save(*args, **kwargs)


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


class ProjectApplication(models.Model):
    """Model representing an application to an open role."""
    class Status(models.TextChoices):
        PENDING = 'pending', _('Pending')
        ACCEPTED = 'accepted', _('Accepted')
        REJECTED = 'rejected', _('Rejected')

    role = models.ForeignKey(OpenRole, on_delete=models.CASCADE, related_name='applications')
    applicant = models.ForeignKey(
        'auth.User',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='project_applications'
    )
    applicant_name = models.CharField(_('applicant name'), max_length=150)
    applicant_email = models.EmailField(_('applicant email'))
    applicant_faculty = models.CharField(_('applicant faculty'), max_length=100, default='Fasilkom UI')
    cover_letter = models.TextField(_('cover letter'))
    portfolio_url = models.URLField(_('portfolio URL'), blank=True)
    resume_url = models.URLField(_('resume URL'), blank=True)
    status = models.CharField(
        _('status'),
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
    )
    applied_at = models.DateTimeField(_('applied at'), auto_now_add=True)

    class Meta:
        verbose_name = _('project application')
        verbose_name_plural = _('project applications')
        ordering = ['-applied_at']

    def __str__(self) -> str:
        return f"{self.applicant_name} -> {self.role.role_name}"