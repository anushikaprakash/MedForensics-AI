"""Final image specification: real forms and a shared authenticated skin."""
from pathlib import Path


def test_login_uses_final_composition(unauthenticated_client):
    html = unauthenticated_client.get('/login').get_data(as_text=True)
    for expected in ['login-spec.css', 'login-composition', 'Welcome <em>Back',
                     'name="username"', 'name="password"', 'method="post"',
                     'password-toggle', 'disabled title="Single sign-on is not configured"']:
        assert expected in html
    assert 'MFAI_ACTIVE_TEMPLATE' not in html
    assert 'sidebar-nav' not in html


def test_shared_product_skin(client):
    for route in ['/', '/cases', '/admin/readiness', '/audit', '/account']:
        html = client.get(route).get_data(as_text=True)
        assert 'product-spec.css?v=20260912-1' in html
        assert 'ui-polish.css?v=20260923-1' in html
        assert 'data-theme="light"' in html
        assert 'MFAI_ACTIVE_TEMPLATE' not in html
        assert html.count('class="sidebar-nav"') == 1


def test_decorative_assets_are_local():
    directory = Path(__file__).resolve().parents[1] / 'app/static/images/medforensics'
    for name in ['login-hospital.webp', 'hero-hospital.webp', 'mountain-panorama.webp']:
        assert (directory / name).stat().st_size > 1000
