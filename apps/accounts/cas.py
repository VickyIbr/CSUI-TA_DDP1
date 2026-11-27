"""Pure-stdlib CAS 1.0 / 2.0 / 3.0 client for SSO UI."""

from collections.abc import Callable
from dataclasses import dataclass, field
import json
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

from apps.accounts.org_mapper import OrgDetail, map_org_code

DEFAULT_CAS_URL = 'https://sso.ui.ac.id/cas2'
CAS_BASE_DEFAULT = DEFAULT_CAS_URL
MAX_CAS_RESPONSE_BYTES = 65_536


class CasError(Exception):
    """Raised when CAS URL construction, ticket validation, or parsing fails."""

    def __init__(self, code: str, message: str = ''):
        self.code = code
        super().__init__(f'{code}: {message}' if message else code)


@dataclass(frozen=True)
class CasUser:
    """Normalized user attributes returned from CAS ticket validation."""

    username: str
    nama: str
    npm: str = ''
    nip: str = ''
    role: str = ''
    kd_org: str = ''
    email: str = ''
    ldap_cn: str = ''
    org: OrgDetail | None = None
    raw_attributes: dict[str, str] = field(default_factory=dict)


def normalize_cas_url(url: str | None) -> str:
    """Normalize a CAS base URL and enforce http/https scheme."""
    cleaned = (url or DEFAULT_CAS_URL).strip().rstrip('/')
    parsed = urllib.parse.urlsplit(cleaned)
    if parsed.scheme not in {'http', 'https'} or not parsed.netloc:
        raise CasError('INVALID_CAS_URL', 'CAS URL must use http or https with a valid host')
    return cleaned


def build_login_url(
    cas_url: str,
    service_url: str,
    *,
    renew: bool = False,
    gateway: bool = False,
) -> str:
    """Build the CAS login redirect URL."""
    base = normalize_cas_url(cas_url)
    params: list[tuple[str, str]] = []
    if service_url:
        params.append(('service', service_url))
    if renew:
        params.append(('renew', 'true'))
    if gateway:
        params.append(('gateway', 'true'))
    query = urllib.parse.urlencode(params)
    return f'{base}/login?{query}' if query else f'{base}/login'


def build_logout_url(cas_url: str, return_url: str | None = None) -> str:
    """Build the CAS logout redirect URL."""
    base = normalize_cas_url(cas_url)
    if return_url:
        return f"{base}/logout?{urllib.parse.urlencode([('url', return_url)])}"
    return f'{base}/logout'


def build_validate_url(
    cas_url: str,
    service_url: str,
    ticket: str,
    version: str = '2.0',
) -> str:
    """Build the versioned CAS ticket validation URL."""
    base = normalize_cas_url(cas_url)
    if version == '1.0':
        path = '/validate'
    elif version == '3.0':
        path = '/p3/serviceValidate'
    else:
        path = '/serviceValidate'
    query = urllib.parse.urlencode([('ticket', ticket.strip()), ('service', service_url)])
    return f'{base}{path}?{query}'


def _local_tag(tag: str) -> str:
    return tag.rsplit('}', 1)[-1]


def _build_user(username: str, attrs: dict[str, str]) -> CasUser:
    def read(key: str) -> str:
        return attrs.get(key, '').strip()

    nama = read('nama') or read('name') or read('ldap_cn') or username
    npm = read('npm')
    nip = read('nip')
    role = read('peran_user') or read('role')
    kd_org = read('kd_org') or read('org_code')
    email = read('email') or read('mail')
    ldap_cn = read('ldap_cn')
    return CasUser(
        username=username,
        nama=nama,
        npm=npm,
        nip=nip,
        role=role,
        kd_org=kd_org,
        email=email,
        ldap_cn=ldap_cn,
        org=map_org_code(kd_org),
        raw_attributes=attrs,
    )


def _parse_json_response(trimmed: str) -> CasUser:
    try:
        data = json.loads(trimmed)
    except json.JSONDecodeError as exc:
        raise CasError('INVALID_RESPONSE', f'Malformed CAS JSON response: {exc}') from exc

    s_resp = data.get('serviceResponse', data) if isinstance(data, dict) else None
    if not isinstance(s_resp, dict):
        raise CasError('INVALID_RESPONSE', 'Invalid CAS JSON payload')

    failure = s_resp.get('authenticationFailure')
    if failure:
        if isinstance(failure, dict):
            code = str(failure.get('code') or 'INVALID_TICKET')
            desc = str(failure.get('description') or failure.get('message') or 'Ticket validation failed')
        else:
            code = 'INVALID_TICKET'
            desc = str(failure)
        raise CasError(code, desc)

    success = s_resp.get('authenticationSuccess')
    if not isinstance(success, dict):
        raise CasError('INVALID_TICKET', 'Missing authenticationSuccess in CAS JSON response')

    attrs: dict[str, str] = {}
    raw_attrs = success.get('attributes')
    if isinstance(raw_attrs, dict):
        for key, value in raw_attrs.items():
            first = value[0] if isinstance(value, list) and value else value
            if first is not None and not isinstance(first, list):
                attrs[str(key)] = str(first).strip()

    username = str(success.get('user') or attrs.get('nama') or attrs.get('name') or '').strip()
    return _build_user(username, attrs)


def parse_cas_response(body: str, version: str = '2.0') -> CasUser:
    """Parse a CAS 1.0, 2.0, or 3.0 response body (plain text, JSON, or XML)."""
    if version == '1.0':
        lines = [line.strip() for line in body.splitlines() if line.strip()]
        if len(lines) >= 2 and lines[0].lower() == 'yes':
            return _build_user(lines[1], {'username': lines[1]})
        raise CasError(
            'INVALID_TICKET',
            'CAS 1.0 ticket validation failed'
            if lines and lines[0].lower() == 'no'
            else 'Invalid CAS 1.0 response',
        )

    trimmed = body.strip()
    if trimmed.startswith('{') and trimmed.endswith('}'):
        return _parse_json_response(trimmed)

    try:
        root = ET.fromstring(trimmed)
    except ET.ParseError as exc:
        raise CasError('INVALID_RESPONSE', f'Malformed CAS XML response: {exc}') from exc

    resp = root
    if _local_tag(root.tag) != 'serviceResponse':
        for child in root:
            if _local_tag(child.tag) == 'serviceResponse':
                resp = child
                break

    success = next((c for c in resp if _local_tag(c.tag) == 'authenticationSuccess'), None)
    if success is None:
        failure = next((c for c in resp if _local_tag(c.tag) == 'authenticationFailure'), None)
        if failure is not None:
            code = failure.attrib.get('code') or 'INVALID_TICKET'
            msg = (failure.text or '').strip() or 'Ticket validation failed'
            raise CasError(code, msg)
        raise CasError('INVALID_TICKET', 'Missing authenticationSuccess in CAS XML response')

    attrs: dict[str, str] = {}
    attrs_elem = next((c for c in success if _local_tag(c.tag) == 'attributes'), None)
    if attrs_elem is not None:
        for child in attrs_elem:
            key = _local_tag(child.tag)
            if key not in attrs and child.text is not None:
                attrs[key] = child.text.strip()

    for child in success:
        key = _local_tag(child.tag)
        if key not in {'user', 'attributes'} and len(child) == 0 and key not in attrs and child.text is not None:
            attrs[key] = child.text.strip()

    user_elem = next((c for c in success if _local_tag(c.tag) == 'user'), None)
    username = (user_elem.text or '').strip() if user_elem is not None else ''
    return _build_user(username, attrs)


def validate_ticket(
    ticket: str,
    service_url: str,
    *,
    cas_url: str = DEFAULT_CAS_URL,
    version: str = '2.0',
    timeout: float = 10.0,
    opener: Callable[..., object] | None = None,
) -> CasUser:
    """Validate a CAS service ticket over HTTP(S) and return a normalized CasUser."""
    if not ticket or not ticket.strip():
        raise CasError('INVALID_TICKET', 'Ticket is required')
    if not service_url:
        raise CasError('INVALID_SERVICE', 'service_url is required')

    url = build_validate_url(cas_url, service_url, ticket, version)
    request = urllib.request.Request(
        url,
        method='GET',
        headers={'Accept': 'application/xml, application/json, text/plain'},
    )
    open_fn = opener or urllib.request.urlopen

    try:
        with open_fn(request, timeout=timeout) as response:
            raw = response.read(MAX_CAS_RESPONSE_BYTES + 1)
    except urllib.error.HTTPError as exc:
        raise CasError('CAS_HTTP_ERROR', f'CAS validate failed: {exc.code}') from exc
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise CasError('CAS_UNAVAILABLE', f'Unable to reach CAS server: {exc}') from exc

    if len(raw) > MAX_CAS_RESPONSE_BYTES:
        raise CasError('RESPONSE_TOO_LARGE', 'CAS response exceeded maximum allowed size')

    return parse_cas_response(raw.decode('utf-8', errors='replace'), version)
