"""Final image specification: real forms and a shared authenticated skin."""
from pathlib import Path


def test_login_uses_final_composition(unauthenticated_client):
    html = unauthenticated_client.get('/login').get_data(as_text=True)
    for expected in ['login-spec.css', 'login-composition', 'Welcome <em>Back',
                     'name="username"', 'name="password"', 'method="post"',
                     'password-toggle']:
        assert expected in html
    assert 'Sign in with SSO' not in html
    assert 'Single sign-on is not configured' not in html
    assert 'class="login-or"' not in html
    assert 'MFAI_ACTIVE_TEMPLATE' not in html
    assert 'sidebar-nav' not in html


def test_shared_product_skin(client):
    for route in ['/', '/cases', '/admin/readiness', '/audit', '/account']:
        html = client.get(route).get_data(as_text=True)
        assert 'medforensics-shell-v3.css?v=20261010-3' in html
        assert 'medforensics-mono-v4.css?v=20261019-4' in html
        assert 'medforensics-clarity.css?v=20261019-4' in html
        assert 'product-spec.css' not in html
        assert 'ui-polish.css' not in html
        assert 'data-theme="light"' in html
        assert 'MFAI_ACTIVE_TEMPLATE' not in html
        assert html.count('class="mono-topbar"') == 1
        assert html.count('class="mono-dock"') == 1
        assert 'class="sidebar-nav"' not in html


def test_decorative_assets_are_local():
    directory = Path(__file__).resolve().parents[1] / 'app/static/images/medforensics'
    for name in ['login-hospital.webp', 'hero-hospital.webp', 'mountain-panorama.webp']:
        assert (directory / name).stat().st_size > 1000
