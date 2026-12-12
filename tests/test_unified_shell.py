"""Shared monochrome-shell regression checks."""
import pytest


@pytest.mark.parametrize('route', [
    '/', '/investigation', '/cases', '/cases/new', '/admin/readiness',
    '/security/status', '/account', '/admin/users', '/audit', '/search',
    '/about', '/detection/rules', '/training-history', '/system-architecture',
])
def test_authenticated_pages_share_shell(client, route):
    response = client.get(route)
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert html.count('class="mono-topbar"') == 1
    assert html.count('class="mono-dock"') == 1
    assert 'medforensics-mono-v4.css' in html
    assert 'id="global-search"' in html
    assert 'class="mf-header"' not in html
    assert 'id="dashboard-sidebar"' not in html
    assert 'class="main-nav"' not in html
    assert 'class="site-header"' not in html
    assert 'class="brand-mark"' not in html


def test_readiness_keeps_all_checks(client):
    html = client.get('/admin/readiness').get_data(as_text=True)
    for label in ['Application version','Environment','Debug disabled','CSRF protection',
                  'Secure cookies','Login throttling','Database','Evidence storage',
                  'Report storage','Backup storage','Investigation package storage','AI service']:
        assert label in html
    assert 'readiness-rows' in html


def test_existing_case_form_still_validates(client):
    response = client.post('/cases/new', data={}, follow_redirects=True)
    assert response.status_code == 200
    assert b'mono-dock' in response.data
    assert b'required' in response.data.lower()
