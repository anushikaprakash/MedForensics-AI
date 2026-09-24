"""Shared-shell and active-navigation regression checks."""
import re
import pytest


@pytest.mark.parametrize('route,active', [
    ('/', 'Command Center'),('/investigation','Command Center'),('/cases','Cases'),
    ('/cases/new','Cases'),('/admin/readiness','Readiness'),
    ('/security/status','System Health'),('/account','Settings'),
    ('/admin/users','Users'),('/audit','Audit'),('/search','Search'),
    ('/about','About'),('/detection/rules','Threat Detection'),
        ('/system-architecture','System Map'),
])
def test_authenticated_pages_share_shell(client, route, active):
    response = client.get(route)
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert html.count('class="mf-header"') == 1
    assert html.count('id="dashboard-sidebar"') == 1
    assert 'class="main-nav"' not in html
    assert 'class="site-header"' not in html
    assert 'brand-mark' not in html
    selected = re.findall(r'<a[^>]*aria-current="page"[^>]*>(.*?)</a>',html,re.S)
    assert len(selected) == 1
    assert active in re.sub('<[^>]+>','',selected[0])
    if route not in ('/','/investigation'):
        assert 'class="mf-hero"' not in html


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
    assert b'dashboard-sidebar' in response.data
    assert b'required' in response.data.lower()
