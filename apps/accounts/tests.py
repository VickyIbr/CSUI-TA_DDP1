from decimal import Decimal
import json
import urllib.error
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import reverse

from apps.accounts.cas import (
    CAS_BASE_DEFAULT,
    MAX_CAS_RESPONSE_BYTES,
    CasError,
    CasUser,
    build_login_url,
    build_logout_url,
    build_validate_url,
    normalize_cas_url,
    parse_cas_response,
    validate_ticket,
)
from apps.accounts.models import UserProfile
from apps.accounts.org_mapper import get_org_map, map_org_code
from apps.accounts.services import sync_sso_user


class _FakeHTTPResponse:
    def __init__(self, body: bytes, status: int = 200):
        self._body = body
        self.status = status

    def read(self, n: int = -1) -> bytes:
        if n < 0:
            return self._body
        return self._body[:n]

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False


class OrgMapperTests(SimpleTestCase):
    def test_resolves_full_and_short_csui_codes(self):
        full_cs = map_org_code('01.00.12.01')
        self.assertIsNotNone(full_cs)
        self.assertEqual(full_cs.fakultas, 'Fakultas Ilmu Komputer')
        self.assertEqual(full_cs.faculty, 'Fakultas Ilmu Komputer')
        self.assertEqual(full_cs.faculty_en, 'Faculty of Computer Science')
        self.assertEqual(full_cs.fak, 'Fasilkom')
        self.assertEqual(full_cs.fac, 'CS')
        self.assertEqual(full_cs.prodi, 'Ilmu Komputer')
        self.assertEqual(full_cs.major, 'Computer Science')
        self.assertEqual(full_cs.study_program, 'Ilmu Komputer')
        self.assertEqual(full_cs.program_type, 'S1')
        self.assertEqual(full_cs.educational_program, 'S1 Reguler (Undergraduate Program)')

        short_cs = map_org_code('12')
        self.assertIsNotNone(short_cs)
        self.assertEqual(short_cs.study_program, 'Ilmu Komputer')
        self.assertEqual(short_cs.program_type, 'S1')

        short_si = map_org_code('13')
        self.assertIsNotNone(short_si)
        self.assertEqual(short_si.study_program, 'Sistem Informasi')

        self.assertEqual(map_org_code('06.00.12.01').study_program, 'Sistem Informasi')
        self.assertIsNone(map_org_code('99.99.99.99'))
        self.assertIsNone(map_org_code(None))
        self.assertEqual(len(get_org_map()), 331)


class CasClientTests(SimpleTestCase):
    def test_url_builders(self):
        service = 'https://campumatch.cs.ui.ac.id/accounts/callback/'
        self.assertEqual(normalize_cas_url('https://sso.ui.ac.id/cas2/'), CAS_BASE_DEFAULT)

        login_url = build_login_url(CAS_BASE_DEFAULT, service)
        self.assertIn('https://sso.ui.ac.id/cas2/login?', login_url)
        self.assertIn('service=https%3A%2F%2Fcampumatch.cs.ui.ac.id%2Faccounts%2Fcallback%2F', login_url)

        renew_gateway = build_login_url(CAS_BASE_DEFAULT, service, renew=True, gateway=True)
        self.assertIn('renew=true', renew_gateway)
        self.assertIn('gateway=true', renew_gateway)

        logout_url = build_logout_url(CAS_BASE_DEFAULT, 'https://campumatch.cs.ui.ac.id/')
        self.assertEqual(
            logout_url,
            'https://sso.ui.ac.id/cas2/logout?url=https%3A%2F%2Fcampumatch.cs.ui.ac.id%2F',
        )

        self.assertIn('/cas2/validate?', build_validate_url('https://sso.ui.ac.id/cas2/', service, 'ST-1', '1.0'))
        self.assertIn('/cas2/serviceValidate?', build_validate_url(CAS_BASE_DEFAULT, service, 'ST-2', '2.0'))
        self.assertIn('/cas2/p3/serviceValidate?', build_validate_url(CAS_BASE_DEFAULT, service, 'ST-3', '3.0'))

        with self.assertRaises(CasError):
            normalize_cas_url('ftp://sso.ui.ac.id/cas2')

    def test_parses_cas2_namespaced_xml_and_leading_zero_npm(self):
        xml = """
        <cas:serviceResponse xmlns:cas="http://www.yale.edu/tp/cas">
          <cas:authenticationSuccess>
            <cas:user>budi.santoso</cas:user>
            <cas:attributes>
              <cas:nama>Budi Santoso</cas:nama>
              <cas:npm> 0606888572 </cas:npm>
              <cas:peran_user>mahasiswa</cas:peran_user>
              <cas:kd_org>01.00.12.01</cas:kd_org>
              <cas:email>budi@ui.ac.id</cas:email>
            </cas:attributes>
          </cas:authenticationSuccess>
        </cas:serviceResponse>
        """
        user = parse_cas_response(xml, '2.0')
        self.assertEqual(user.username, 'budi.santoso')
        self.assertEqual(user.nama, 'Budi Santoso')
        self.assertEqual(user.npm, '0606888572')
        self.assertEqual(user.nip, '')
        self.assertEqual(user.role, 'mahasiswa')
        self.assertEqual(user.kd_org, '01.00.12.01')
        self.assertEqual(user.email, 'budi@ui.ac.id')
        self.assertIsNotNone(user.org)
        self.assertEqual(user.org.study_program, 'Ilmu Komputer')

    def test_preserves_18_digit_nip_duplicate_mail_and_unmapped_org(self):
        xml = """
        <serviceResponse>
          <authenticationSuccess>
            <user>dr.staff</user>
            <attributes>
              <name>Dr. Staff</name>
              <nip>198001012005011009</nip>
              <role>dosen</role>
              <kd_org>99.99.99.99</kd_org>
              <mail>staff@ui.ac.id</mail>
              <mail>alt@ui.ac.id</mail>
            </attributes>
          </authenticationSuccess>
        </serviceResponse>
        """
        user = parse_cas_response(xml, '2.0')
        self.assertEqual(user.nip, '198001012005011009')
        self.assertEqual(user.email, 'staff@ui.ac.id')
        self.assertIsNone(user.org)
        self.assertEqual(user.kd_org, '99.99.99.99')

    def test_parses_cas1_plain_text_and_cas3_json(self):
        cas1 = parse_cas_response('yes\nraditya.dika\n', '1.0')
        self.assertEqual(cas1.username, 'raditya.dika')
        self.assertEqual(cas1.nama, 'raditya.dika')

        with self.assertRaises(CasError) as ctx:
            parse_cas_response('no\n', '1.0')
        self.assertEqual(ctx.exception.code, 'INVALID_TICKET')

        cas3_json = json.dumps(
            {
                'serviceResponse': {
                    'authenticationSuccess': {
                        'user': 'siti.aminah',
                        'attributes': {
                            'nama': ['Siti Aminah'],
                            'npm': ['2406123456'],
                            'kd_org': ['06.00.12.01'],
                        },
                    }
                }
            }
        )
        cas3 = parse_cas_response(cas3_json, '3.0')
        self.assertEqual(cas3.username, 'siti.aminah')
        self.assertEqual(cas3.org.study_program, 'Sistem Informasi')

    def test_parses_auth_failure_and_malformed_xml(self):
        failure_xml = """
        <cas:serviceResponse xmlns:cas="http://www.yale.edu/tp/cas">
          <cas:authenticationFailure code="INVALID_TICKET">Ticket ST-BAD not recognized</cas:authenticationFailure>
        </cas:serviceResponse>
        """
        with self.assertRaises(CasError) as ctx:
            parse_cas_response(failure_xml, '2.0')
        self.assertEqual(ctx.exception.code, 'INVALID_TICKET')
        self.assertIn('Ticket ST-BAD not recognized', str(ctx.exception))

        with self.assertRaises(CasError) as bad_xml:
            parse_cas_response('<cas:serviceResponse><broken>', '2.0')
        self.assertEqual(bad_xml.exception.code, 'INVALID_RESPONSE')

    def test_validate_ticket_handles_network_http_and_size_errors(self):
        service = 'https://campumatch.cs.ui.ac.id/accounts/callback/'

        with self.assertRaises(CasError):
            validate_ticket('', service)

        def opener_502(req, timeout):
            raise urllib.error.HTTPError(req.full_url, 502, 'Bad Gateway', hdrs=None, fp=None)

        with self.assertRaises(CasError) as err_502:
            validate_ticket('ST-502', service, opener=opener_502)
        self.assertIn('502', str(err_502.exception))

        def opener_timeout(req, timeout):
            raise urllib.error.URLError('timed out')

        with self.assertRaises(CasError) as err_timeout:
            validate_ticket('ST-TIME', service, opener=opener_timeout)
        self.assertEqual(err_timeout.exception.code, 'CAS_UNAVAILABLE')

        def opener_huge(req, timeout):
            return _FakeHTTPResponse(b'x' * (MAX_CAS_RESPONSE_BYTES + 1))

        with self.assertRaises(CasError) as err_huge:
            validate_ticket('ST-HUGE', service, opener=opener_huge)
        self.assertEqual(err_huge.exception.code, 'RESPONSE_TOO_LARGE')


class SyncSSOUserTests(TestCase):
    def test_first_login_provisions_user_with_unusable_password_and_profile(self):
        cas_user = CasUser(
            username='budi.santoso',
            nama='Budi Santoso',
            npm='2406123456',
            role='mahasiswa',
            kd_org='01.00.12.01',
            email='budi@ui.ac.id',
            org=map_org_code('01.00.12.01'),
        )
        user = sync_sso_user(cas_user)

        self.assertFalse(user.has_usable_password())
        self.assertEqual(user.first_name, 'Budi')
        self.assertEqual(user.last_name, 'Santoso')
        self.assertEqual(user.email, 'budi@ui.ac.id')
        self.assertEqual(user.profile.npm, '2406123456')
        self.assertEqual(user.profile.faculty, 'Fakultas Ilmu Komputer')
        self.assertEqual(user.profile.short_faculty, 'Fasilkom')
        self.assertEqual(user.profile.study_program, 'Ilmu Komputer')
        self.assertEqual(user.profile.program_type, 'S1')
        self.assertEqual(user.profile.display_name, 'Budi Santoso')

    def test_relogin_syncs_institutional_fields_but_preserves_display_name(self):
        User = get_user_model()
        user = User.objects.create_user(username='budi.santoso', password='!')
        UserProfile.objects.create(
            user=user,
            npm='2406123456',
            kd_org='01.00.12.01',
            display_name='Budi S.',
        )

        updated_cas = CasUser(
            username='budi.santoso',
            nama='Budi Santoso',
            npm='2406123456',
            role='mahasiswa',
            kd_org='06.00.12.01',
            org=map_org_code('06.00.12.01'),
        )
        synced = sync_sso_user(updated_cas)
        synced.profile.refresh_from_db()

        self.assertEqual(synced.profile.kd_org, '06.00.12.01')
        self.assertEqual(synced.profile.study_program, 'Sistem Informasi')
        self.assertEqual(synced.profile.display_name, 'Budi S.')

    def test_unmapped_kd_org_stores_raw_code_with_blank_org_metadata(self):
        cas_user = CasUser(
            username='guest.ui',
            nama='Guest UI',
            kd_org='99.99.99.99',
            org=None,
        )
        user = sync_sso_user(cas_user)
        self.assertEqual(user.profile.kd_org, '99.99.99.99')
        self.assertEqual(user.profile.faculty, '')
        self.assertEqual(user.profile.study_program, '')

    def test_blank_username_raises_cas_error(self):
        with self.assertRaises(CasError) as ctx:
            sync_sso_user(CasUser(username='   ', nama='No User'))
        self.assertEqual(ctx.exception.code, 'INVALID_USER')


class SSOAuthViewsTests(TestCase):
    @override_settings(DEBUG=False, SSO_UI_DEV_LOGIN=False)
    def test_login_redirects_to_cas_and_validates_next(self):
        response = self.client.get(reverse('accounts:login'), {'next': '/accounts/profile/'})
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response['Location'].startswith('https://sso.ui.ac.id/cas2/login?'))
        self.assertIn('service=', response['Location'])
        self.assertNotIn('next=', response['Location'].split('service=')[1])
        self.assertEqual(self.client.session['sso_next'], '/accounts/profile/')

        for unsafe_next in ('//evil.com', 'https://evil.com/phish'):
            self.client.get(reverse('accounts:login'), {'next': unsafe_next})
            self.assertEqual(self.client.session['sso_next'], '/accounts/profile/')

    def test_callback_missing_ticket_returns_400_with_alert(self):
        response = self.client.get(reverse('accounts:callback'))
        self.assertEqual(response.status_code, 400)
        self.assertIn('role="alert"', response.content.decode('utf-8'))

    def test_callback_cas_error_returns_401_with_alert(self):
        with patch('apps.accounts.views.validate_ticket', side_effect=CasError('INVALID_TICKET', 'bad')):
            response = self.client.get(reverse('accounts:callback'), {'ticket': 'ST-BAD'})
        self.assertEqual(response.status_code, 401)
        self.assertIn('role="alert"', response.content.decode('utf-8'))

    def test_callback_valid_ticket_logs_in_and_redirects_to_session_next(self):
        session = self.client.session
        session['sso_next'] = '/'
        session.save()

        cas_user = CasUser(
            username='budi.santoso',
            nama='Budi Santoso',
            npm='2406123456',
            role='mahasiswa',
            kd_org='01.00.12.01',
            email='budi@ui.ac.id',
            org=map_org_code('01.00.12.01'),
        )
        with patch('apps.accounts.views.validate_ticket', return_value=cas_user):
            response = self.client.get(reverse('accounts:callback'), {'ticket': 'ST-OK'})

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response['Location'], '/')
        self.assertTrue(response.wsgi_request.user.is_authenticated)
        self.assertEqual(response.wsgi_request.user.profile.study_program, 'Ilmu Komputer')

    def test_callback_inactive_user_returns_403_and_stays_anonymous(self):
        User = get_user_model()
        User.objects.create_user(username='blocked.user', password='!', is_active=False)

        cas_user = CasUser(username='blocked.user', nama='Blocked User')
        with patch('apps.accounts.views.validate_ticket', return_value=cas_user):
            response = self.client.get(reverse('accounts:callback'), {'ticket': 'ST-INACTIVE'})

        self.assertEqual(response.status_code, 403)
        self.assertIn('role="alert"', response.content.decode('utf-8'))
        self.assertIsNone(self.client.session.get('_auth_user_id'))

    def test_logout_requires_post_and_supports_local_and_cas_logout(self):
        self.assertEqual(self.client.get(reverse('accounts:logout')).status_code, 405)

        User = get_user_model()
        user = User.objects.create_user(username='budi.santoso', password='!')
        self.client.force_login(user)

        local_res = self.client.post(reverse('accounts:logout'))
        self.assertEqual(local_res.status_code, 302)
        self.assertEqual(local_res['Location'], '/')
        self.assertIsNone(self.client.session.get('_auth_user_id'))

        self.client.force_login(user)
        cas_res = self.client.post(reverse('accounts:logout'), {'cas_logout': '1'})
        self.assertEqual(cas_res.status_code, 302)
        self.assertTrue(cas_res['Location'].startswith('https://sso.ui.ac.id/cas2/logout?url='))

    def test_profile_requires_login_and_handles_superuser_without_profile(self):
        anon_res = self.client.get(reverse('accounts:profile'))
        self.assertEqual(anon_res.status_code, 302)
        self.assertEqual(anon_res['Location'], '/accounts/login/?next=/accounts/profile/')

        User = get_user_model()
        superuser = User.objects.create_superuser(username='admin.ui', email='admin@ui.ac.id', password='x')
        self.client.force_login(superuser)
        admin_profile_res = self.client.get(reverse('accounts:profile'))
        self.assertEqual(admin_profile_res.status_code, 200)
        self.assertIn('admin.ui', admin_profile_res.content.decode('utf-8'))

        sso_user = sync_sso_user(
            CasUser(
                username='siti.aminah',
                nama='Siti Aminah',
                npm='2406654321',
                role='mahasiswa',
                kd_org='06.00.12.01',
                org=map_org_code('06.00.12.01'),
            )
        )
        self.client.force_login(sso_user)
        profile_res = self.client.get(reverse('accounts:profile'))
        html = profile_res.content.decode('utf-8')
        self.assertEqual(profile_res.status_code, 200)
        self.assertIn('Siti Aminah', html)
        self.assertIn('2406654321', html)
        self.assertIn('Sistem Informasi', html)
        self.assertIn('Keluar', html)
        self.assertNotIn('Keluar dari SSO UI', html)
        self.assertNotIn('name="cas_logout"', html)

    @override_settings(DEBUG=False, SSO_UI_DEV_LOGIN=True)
    def test_dev_login_returns_404_when_debug_is_false(self):
        self.assertEqual(self.client.get(reverse('accounts:dev_login')).status_code, 404)

    @override_settings(DEBUG=True, SSO_UI_DEV_LOGIN=False)
    def test_dev_login_returns_404_when_flag_is_false(self):
        self.assertEqual(self.client.get(reverse('accounts:dev_login')).status_code, 404)

    @override_settings(DEBUG=True, SSO_UI_DEV_LOGIN=True)
    def test_dev_login_routes_through_cas_parser_and_provisions_user(self):
        get_res = self.client.get(reverse('accounts:dev_login'))
        self.assertEqual(get_res.status_code, 200)

        post_res = self.client.post(
            reverse('accounts:dev_login'),
            {
                'username': 'budi.dev',
                'nama': 'Budi Dev',
                'npm': '2406000001',
                'role': 'mahasiswa',
                'kd_org': '01.00.12.01',
                'email': 'budi.dev@ui.ac.id',
            },
        )
        self.assertEqual(post_res.status_code, 302)
        self.assertEqual(post_res['Location'], '/accounts/profile/')
        self.assertTrue(post_res.wsgi_request.user.is_authenticated)
        self.assertEqual(post_res.wsgi_request.user.profile.faculty, 'Fakultas Ilmu Komputer')

    @override_settings(DEBUG=True, SSO_UI_DEV_LOGIN=True)
    def test_accounts_templates_respect_anti_slop_guards(self):
        err_html = self.client.get(reverse('accounts:callback')).content.decode('utf-8')
        dev_html = self.client.get(reverse('accounts:dev_login')).content.decode('utf-8')

        User = get_user_model()
        user = User.objects.create_user(username='guard.user', password='!')
        self.client.force_login(user)
        prof_html = self.client.get(reverse('accounts:profile')).content.decode('utf-8')

        for html in (err_html, dev_html, prof_html):
            for forbidden in ('from-purple-', 'to-pink-', 'z-[9999]', '✨', 'text-['):
                self.assertNotIn(forbidden, html)


class UserProfileTalentFieldsTests(TestCase):
    def test_is_student_distinguishes_mahasiswa_from_dosen_and_staff(self):
        User = get_user_model()
        mhs = sync_sso_user(
            CasUser(
                username='mhs.ui',
                nama='Mahasiswa UI',
                npm='2406123456',
                role='mahasiswa',
            )
        )
        dosen = sync_sso_user(
            CasUser(
                username='dosen.ui',
                nama='Dosen UI',
                nip='198001012005011009',
                role='dosen',
            )
        )
        staff = User.objects.create_user(username='staff.ui', password='!')
        staff_profile = UserProfile.objects.create(user=staff, nip='199001012015011001', role='staf')

        self.assertTrue(mhs.profile.is_student)
        self.assertFalse(dosen.profile.is_student)
        self.assertFalse(staff_profile.is_student)

    def test_cold_start_reputation_and_effective_hours_floor(self):
        user = sync_sso_user(CasUser(username='tirta.ui', nama='Tirta', npm='2406000002', role='mahasiswa'))
        profile = user.profile

        self.assertEqual(profile.s_rep, Decimal('3.50'))
        self.assertEqual(profile.review_count, 0)
        self.assertEqual(profile.weekly_available_hours, 10)
        self.assertEqual(profile.effective_available_hours(4), 6)
        self.assertEqual(profile.effective_available_hours(15), 0)

    def test_slug_validation_and_blank_slug_uniqueness(self):
        u1 = sync_sso_user(CasUser(username='user.one', nama='User One', npm='2406000011'))
        u2 = sync_sso_user(CasUser(username='user.two', nama='User Two', npm='2406000012'))
        u1.profile.slug = ''
        u1.profile.save()
        u2.profile.slug = '   '
        u2.profile.save()
        u1.profile.refresh_from_db()
        u2.profile.refresh_from_db()
        self.assertIsNone(u1.profile.slug)
        self.assertIsNone(u2.profile.slug)

        u1.profile.slug = 'Tirta_01'
        u1.profile.full_clean()
        u1.profile.save()
        self.assertEqual(u1.profile.slug, 'tirta_01')

        for bad_slug in ('admin', 'Projects', 'ab', 'bad slug'):
            u2.profile.slug = bad_slug
            with self.assertRaises(ValidationError):
                u2.profile.full_clean()
