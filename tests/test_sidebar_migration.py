"""Sidebar ordering, route access, and permission regression checks."""
import re
import pytest
from app.extensions import db
from app.models import User


def sidebar(html):
    return html.split('<nav aria-label="Main navigation"', 1)[1].split('</nav>', 1)[0]


def test_sidebar_order_and_real_links(client):
    html = client.get('/').get_data(as_text=True)
    nav = sidebar(html)
    labels = re.findall(r'<span>(.*?)</span>', nav)
    expected = ['Command Center', 'Live Monitoring', 'Incident Inbox', 'How It Works', 'Cases', 'Evidence', 'Analysis', 'Timelines',
                'AI Insights', 'Readiness', 'Audit', 'Forensic Tools', 'Research &amp; Evaluation',
                'Edge Lab', 'Search', 'Feature Status', 'System Map', 'Model Information',
                'Training History', 'Meridian Workflow', 'Demonstration Mode', 'Users', 'Demo Center', 'Reports',
                'Threat Detection', 'System Health', 'Project Administrator',
                'About', 'Settings']
    # Feature flags may omit research and edge; preserve ordering of enabled items.
    assert labels == [x for x in expected if x in labels]
    assert len(labels) >= 17
    assert re.findall(r'<h2>(.*?)</h2>', nav) == ['MAIN', 'INVESTIGATION', 'SYSTEM', 'ADMIN']
    for href in re.findall(r'href="([^"]+)"', nav):
        assert href.startswith('/') and href != '#'
        assert client.get(href).status_code == 200
    assert len(re.findall(r'action="/(?:auth/)?logout"', html)) == 1
    assert html.count('action="/presentation-mode"') == 1


@pytest.mark.parametrize('role', ['Investigator', 'Reviewer', 'Auditor'])
def test_sidebar_respects_roles(app, client, role):
    user = db.session.scalar(db.select(User))
    user.role = role
    db.session.commit()
    nav = sidebar(client.get('/').get_data(as_text=True))
    for label in ['Users', 'Readiness', 'Demo Center', 'Project Administrator']:
        assert '<span>' + label + '</span>' not in nav
    assert ('<span>Audit</span>' in nav) == (role == 'Auditor')
    assert client.get('/admin/users').status_code == 403
    assert client.get('/admin/readiness').status_code == 403


def test_utility_actions_still_work(client):
    assert client.get('/presentation-mode').status_code == 405
    assert client.get('/auth/logout').status_code == 405
    response = client.post('/presentation-mode', data={'next': '/'}, follow_redirects=True)
    assert b'dashboard-page presentation-mode' in response.data
    response = client.post('/auth/logout', follow_redirects=True)
    assert b'dashboard-sidebar' not in response.data
    assert client.get('/cases').status_code == 302
