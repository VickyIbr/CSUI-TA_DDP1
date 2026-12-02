"""Forms for editing user profiles, weekly availability, and competence skills."""

from django import forms
from django.core.exceptions import ValidationError

from apps.accounts.models import UserProfile
from apps.talents.models import SkillCategory
from apps.talents.validators import (
    validate_http_url,
    validate_public_slug,
    validate_social_links,
)

SOCIAL_FIELDS = ('github', 'linkedin', 'behance', 'dribbble', 'website')


class ProfileEditorForm(forms.ModelForm):
    """Profile handle, bio, and external social links editor."""

    github = forms.CharField(required=False, max_length=300, label='GitHub')
    linkedin = forms.CharField(required=False, max_length=300, label='LinkedIn')
    behance = forms.CharField(required=False, max_length=300, label='Behance')
    dribbble = forms.CharField(required=False, max_length=300, label='Dribbble')
    website = forms.CharField(required=False, max_length=300, label='Website')

    class Meta:
        model = UserProfile
        fields = ['slug', 'display_name', 'headline', 'bio']
        widgets = {
            'bio': forms.Textarea(attrs={'rows': 4}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['slug'].required = False
        social_links = getattr(self.instance, 'social_links', None) or {}
        for key in SOCIAL_FIELDS:
            self.fields[key].initial = social_links.get(key, '')

    def clean_slug(self):
        raw_slug = (self.cleaned_data.get('slug') or '').strip()
        if not raw_slug:
            return None
        normalized = validate_public_slug(raw_slug)
        duplicate_qs = UserProfile.objects.filter(slug=normalized)
        if self.instance and self.instance.pk:
            duplicate_qs = duplicate_qs.exclude(pk=self.instance.pk)
        if duplicate_qs.exists():
            raise ValidationError('Handle publik ini sudah digunakan oleh pengguna lain.')
        return normalized

    def clean(self):
        cleaned = super().clean()
        raw_links = {key: cleaned.get(key, '') for key in SOCIAL_FIELDS}
        try:
            cleaned['social_links'] = validate_social_links(raw_links)
        except ValidationError as exc:
            self.add_error(None, exc)
        return cleaned

    def save(self, commit=True):
        profile = super().save(commit=False)
        profile.social_links = self.cleaned_data.get('social_links', {})
        if commit:
            profile.save()
        return profile


class AvailabilityForm(forms.ModelForm):
    """Weekly hour capacity and busy notes editor."""

    class Meta:
        model = UserProfile
        fields = ['weekly_available_hours', 'busy_notes']
        widgets = {
            'weekly_available_hours': forms.NumberInput(attrs={'min': 0, 'max': 40}),
        }


class UserSkillForm(forms.Form):
    """Add or update a canonical skill on the user's competence matrix."""

    skill_name = forms.CharField(max_length=80, label='Keahlian')
    category = forms.ChoiceField(
        choices=SkillCategory.choices,
        initial=SkillCategory.TECH,
        required=False,
        label='Kategori',
    )
    proficiency = forms.IntegerField(min_value=1, max_value=5, initial=3, label='Kemahiran (1-5)')
    proof_url = forms.CharField(required=False, max_length=300, label='Tautan Bukti')

    def clean_skill_name(self):
        value = ' '.join((self.cleaned_data.get('skill_name') or '').strip().split())
        if not value:
            raise ValidationError('Nama keahlian tidak boleh kosong.')
        return value

    def clean_category(self):
        return self.cleaned_data.get('category') or SkillCategory.TECH

    def clean_proof_url(self):
        return validate_http_url(self.cleaned_data.get('proof_url', ''))
