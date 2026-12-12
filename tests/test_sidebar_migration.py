"""Sidebar ordering, route access, and permission regression checks."""
import re
import pytest
from app.extensions import db
from app.models import User


def sidebar(html):
    return html.split('<nav aria-label="Primary navigation"', 1)[1].split('</nav>', 1)[0]


def secondary(html):
    return html.split('<nav aria-label="Secondary navigation"', 1)[1].split('</nav>', 1)[0]


def test_sidebar_order_and_real_links(client):
    html = client.get('/').get_data(as_text=True)
    nav = sidebar(html)
    labels = re.findall(r'<span>(.*?)</span>', nav)
    assert labels == [
        'Dashboard', 'Start Investigation', 'Cases / Incidents',
        'AI Analysis', 'Forensic Tools', 'Reports',
    ]
    assert re.findall(r'<h2>(.*?)</h2>', nav) == ['PRIMARY']
    for href in re.findall(r'href="([^"]+)"', nav):
        assert href.startswith('/') and href != '#'
        assert client.get(href, follow_redirects=True).status_code == 200
    sec = secondary(html)
    sec_labels = re.findall(r'<span>(.*?)</span>', sec)
    assert sec_labels == [
        'Evidence', 'Live Monitoring', 'Incident Inbox', 'Audit Trail',
        'Model &amp; Training', 'System Health', 'Settings',
        'Create Manual Case', 'Search', 'Threat Detection', 'System Map',
        'Users', 'Readiness', 'About',
    ]
    for href in re.findall(r'href="([^"]+)"', sec):
        assert href.startswith('/') and href != '#'
        assert client.get(href, follow_redirects=True).status_code == 200
    utility = sec
    for label in ['Create Manual Case', 'Search', 'Threat Detection', 'System Map',
                  'Users', 'Readiness', 'About']:
        assert f'<span>{label}</span>' in utility
    # Logout is deliberately available from both the rail footer and the account popover.
    assert len(re.findall(r'action="/(?:auth/)?logout"', html)) == 2
    assert 'action="/presentation-mode"' not in html


@pytest.mark.parametrize('role', ['Investigator', 'Reviewer', 'Auditor'])
def test_sidebar_respects_roles(app, client, role):
    user = db.session.scalar(db.select(User))
    user.role = role
    db.session.commit()
    html = client.get('/').get_data(as_text=True)
    nav, sec, utility = sidebar(html), secondary(html), secondary(html)
    assert ('<span>Start Investigation</span>' in nav) == (role == 'Investigator')
    for label in ['Users', 'Readiness']:
        assert '<span>' + label + '</span>' not in utility
    assert ('<span>Audit Trail</span>' in sec) == (role == 'Auditor')
    for label in ['Cases / Incidents', 'AI Analysis', 'Forensic Tools', 'Reports']:
        assert '<span>' + label + '</span>' in nav
    for label in ['Evidence', 'Live Monitoring', 'Incident Inbox',
                  'Model &amp; Training', 'System Health', 'Settings']:
        assert '<span>' + label + '</span>' in sec
    assert client.get('/admin/users').status_code == 403
    assert client.get('/admin/readiness').status_code == 403


def test_utility_actions_still_work(client):
    assert client.get('/presentation-mode').status_code == 405
    assert client.get('/auth/logout').status_code == 405
    response = client.post('/presentation-mode', data={'next': '/'}, follow_redirects=True)
    assert b'presentation-mode' in response.data
    assert b'<span>Start Investigation</span>' in response.data
    response = client.post('/auth/logout', follow_redirects=True)
    assert b'dashboard-sidebar' not in response.data
    assert client.get('/cases').status_code == 302
