"""Form for selecting portfolio mode and uploading/pasting sanitized HTML."""

from django import forms
from django.core.exceptions import ValidationError

from apps.portfolio.models import PortfolioMode, PortfolioPage
from apps.portfolio.sanitizer import (
    MAX_HTML_BYTES,
    PortfolioValidationError,
    sanitize_portfolio_html,
)


class PortfolioEditorForm(forms.ModelForm):
    """Configure PROFILE_CARD vs CUSTOM_HTML mode with single-file HTML validation."""

    html_file = forms.FileField(
        required=False,
        label='Unggah berkas index.html (maks. 256 KB)',
    )

    class Meta:
        model = PortfolioPage
        fields = ['mode', 'raw_html']
        widgets = {
            'raw_html': forms.Textarea(attrs={'rows': 10}),
        }

    def clean(self):
        cleaned = super().clean()
        uploaded = cleaned.get('html_file')
        raw_html = cleaned.get('raw_html') or ''

        if uploaded is not None:
            if uploaded.size > MAX_HTML_BYTES:
                raise ValidationError(
                    f'Ukuran berkas HTML melebihi batas maksimum {MAX_HTML_BYTES // 1024} KB.'
                )
            try:
                raw_html = uploaded.read().decode('utf-8')
            except UnicodeDecodeError as exc:
                raise ValidationError('Berkas HTML harus menggunakan encoding UTF-8.') from exc

        try:
            cleaned['raw_html'] = raw_html
            cleaned['sanitized_html'] = sanitize_portfolio_html(raw_html) if raw_html else ''
        except PortfolioValidationError as exc:
            raise ValidationError(str(exc)) from exc

        cleaned['mode'] = cleaned.get('mode') or PortfolioMode.PROFILE_CARD
        return cleaned
