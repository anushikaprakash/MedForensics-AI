"""Dashboard visual shell retains real routes, scope, escaping and safe empty states."""
from app.cases.services import create_case
from app.extensions import db


def test_shared_assets_and_dashboard_only_hero(client):
    dashboard = client.get('/').get_data(as_text=True)
    assert 'css/dashboard.css' in dashboard
    assert 'js/dashboard.js' in dashboard
    assert 'images/dashboard/heart.webp' in dashboard
    about = client.get('/about').get_data(as_text=True)
    assert 'css/dashboard.css' in about
    assert 'images/dashboard/heart.webp' not in about
    assert 'class="main-nav"' not in about
    for asset in ['css/dashboard.css', 'js/dashboard.js', 'images/dashboard/heart.webp',
                  'images/dashboard/hospital.webp', 'images/dashboard/mountains.webp']:
        assert client.get('/static/' + asset).status_code == 200


def test_dashboard_does_not_fabricate_metrics_or_activity(client):
    html = client.get('/').get_data(as_text=True)
    assert 'Not measured here' in html
    assert 'No case activity recorded.' in html
    assert 'No authorized cases yet.' in html
    assert '98%' not in html
    assert '94%' not in html
    assert 'Dr. Alex Morgan' not in html
    assert 'Test Administrator' in html
    assert html.count('class="mf-metric ') == 4


def test_dashboard_shortcuts_use_real_authorized_case_routes(app, client):
    with app.app_context():
        case = create_case(title='Synthetic <script>alert(1)</script>', hospital_name='Synthetic',
                           incident_type='Other', status='Open', priority='Low')
        db.session.commit()
        case_id = case.id
    html = client.get('/').get_data(as_text=True)
    assert '<script>alert(1)</script>' not in html
    assert '&lt;script&gt;' in html
    for suffix in ['evidence', 'findings', 'timeline', 'mfai', 'reports']:
        route = f'/cases/{case_id}/{suffix}'
        assert f'href="{route}"' in html
        assert client.get(route).status_code == 200
    assert client.get('/search?q=Synthetic').status_code == 200


def test_dashboard_still_requires_authentication(unauthenticated_client):
    for route in ['/', '/investigation']:
        response = unauthenticated_client.get(route)
        assert response.status_code == 302
        assert 'login' in response.location
