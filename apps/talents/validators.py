"""Shared validation helpers for public handles and external links."""

import re
import urllib.parse

from django.core.exceptions import ValidationError

RESERVED_SLUGS: frozenset[str] = frozenset({
    'admin',
    'accounts',
    'api',
    'login',
    'logout',
    'callback',
    'dev-login',
    'projects',
    'talents',
    'execution',
    'portfolio',
    'static',
    'media',
    'settings',
    'staff',
    'support',
    'campumatch',
    'about',
    'help',
    'health',
})

SLUG_RE = re.compile(r'^[a-z0-9_-]{3,30}$')
ALLOWED_SOCIAL_LINK_KEYS: frozenset[str] = frozenset({
    'github',
    'linkedin',
    'behance',
    'dribbble',
    'website',
})


def validate_public_slug(value: str) -> str:
    """Normalize and validate a public /@<slug>/ handle."""
    normalized = (value or '').strip().lower()
    if not SLUG_RE.match(normalized):
        raise ValidationError(
            'Handle harus 3–30 karakter dan hanya boleh huruf kecil, angka, tanda hubung (-), atau garis bawah (_).'
        )
    if normalized in RESERVED_SLUGS:
        raise ValidationError('Handle tersebut dicadangkan oleh sistem dan tidak dapat digunakan.')
    return normalized


def validate_http_url(value: str) -> str:
    """Ensure an external link uses http or https with a valid host."""
    cleaned = (value or '').strip()
    if not cleaned:
        return ''
    parsed = urllib.parse.urlsplit(cleaned)
    if parsed.scheme.lower() not in {'http', 'https'} or not parsed.netloc:
        raise ValidationError('Tautan harus berupa URL http:// atau https:// yang valid.')
    return cleaned


def validate_social_links(links: dict[str, str]) -> dict[str, str]:
    """Validate social link mapping keys and http(s) URL values."""
    if links is None:
        return {}
    if not isinstance(links, dict):
        raise ValidationError('Tautan sosial harus berupa objek key-value.')

    cleaned: dict[str, str] = {}
    for raw_key, raw_url in links.items():
        key = str(raw_key).strip().lower()
        if key not in ALLOWED_SOCIAL_LINK_KEYS:
            raise ValidationError(f'Kunci tautan sosial tidak diizinkan: {key}.')
        if raw_url is None:
            continue
        if not isinstance(raw_url, str):
            raise ValidationError(f'URL untuk {key} harus berupa teks.')
        normalized_url = validate_http_url(raw_url)
        if normalized_url:
            cleaned[key] = normalized_url
    return cleaned
