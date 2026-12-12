"""The rebuilt monochrome dashboard uses scoped, real application data."""
from app.cases.services import create_case
from app.extensions import db


def test_shared_assets_and_dashboard_use_the_monochrome_design_system(client):
    dashboard = client.get('/').get_data(as_text=True)
    assert 'css/medforensics-shell-v3.css' in dashboard
    assert 'css/medforensics-mono-v4.css' in dashboard
    for legacy_css in ['css/dashboard.css', 'css/workspace.css', 'css/sidebar.css',
                       'css/product-spec.css', 'css/ui-polish.css', 'css/reference-ui.css',
                       'css/approved-ui.css']:
        assert legacy_css not in dashboard
    assert 'js/dashboard.js' in dashboard
    assert 'js/mono-shell.js' in dashboard
    assert 'original-heart-scene' in dashboard
    assert '<h1 id="command-title">MedForensics</h1>' in dashboard
    assert 'aria-label="Quick actions"' not in dashboard
    assert 'class="mono-dock"' in dashboard
    about = client.get('/about').get_data(as_text=True)
    assert 'css/medforensics-shell-v3.css' in about
    assert 'css/medforensics-mono-v4.css' in about
    assert 'images/mono-v4/heart-wireframe.png' not in about
    assert 'class="main-nav"' not in about
    for asset in [
        'css/medforensics-shell-v3.css',
        'css/medforensics-mono-v4.css',
        'js/dashboard.js',
        'js/mono-shell.js',
        'images/mono-v4/clinical-dna-bg.png',
        'images/mono-v4/heart-wireframe.png',
        'images/mono-v4/forensic-drive-banner.png',
        'images/mono-v4/report-hero.png',
        'images/mono-v4/investigator-avatar.png',
    ]:
        assert client.get('/static/' + asset).status_code == 200


def test_dashboard_does_not_fabricate_metrics_or_activity(client):
    html = client.get('/').get_data(as_text=True)
    for label in ['Active Cases', 'Recent Critical', 'Evidence Files', 'AI Analysis',
                  'Investigation Status', 'Risk Assessment', 'Recent Cases']:
        assert label in html
    for removed_label in ['Incident Timeline', 'Case Status', 'Recent Alerts', 'Recent Evidence',
                          'No authorized cases are available.']:
        assert removed_label not in html
    assert '98%' not in html
    assert '94%' not in html
    assert 'Dr. Alex Morgan' not in html
    assert 'Test Administrator' in html
    assert html.count('class="glass-card') >= 5


def test_case_listing_link_and_preserved_case_routes_are_real(app, client):
    with app.app_context():
        case = create_case(title='Synthetic <script>alert(1)</script>', hospital_name='Synthetic',
                           incident_type='Other', status='Open', priority='Low')
        db.session.commit()
        case_id = case.id
    html = client.get('/cases').get_data(as_text=True)
    assert '<script>alert(1)</script>' not in html
    assert '&lt;script&gt;' in html
    assert f'href="/cases/{case_id}"' in html
    assert '/cases-and-incidents' in html
    for suffix in ['evidence', 'findings', 'timeline', 'mfai', 'reports']:
        route = f'/cases/{case_id}/{suffix}'
        assert client.get(route).status_code == 200
    assert client.get('/search?q=Synthetic').status_code == 200


def test_dashboard_still_requires_authentication(unauthenticated_client):
    for route in ['/', '/investigation']:
        response = unauthenticated_client.get(route)
        assert response.status_code == 302
        assert 'login' in response.location
