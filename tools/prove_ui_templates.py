"""Live HTTP template proof; never prints credentials or cookie values."""
import os
import re
import json
import urllib.request
import urllib.parse
import http.cookiejar

jar = http.cookiejar.CookieJar()
opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
base = 'http://127.0.0.1:5077'
login = opener.open(base + '/login').read().decode()
token = re.search(r'name="csrf_token"[^>]*value="([^"]+)"', login).group(1)
data = urllib.parse.urlencode(dict(username='admin', password=os.environ['MF_DEMO_PASSWORD'], csrf_token=token)).encode()
response = opener.open(base + '/login', data=data)
print(json.dumps({'login_marker': 'MFAI_ACTIVE_TEMPLATE_LOGIN' in login, 'login_destination': response.url, 'status': response.status, 'session_cookie_present': any(c.name == 'session' for c in jar)}))
for path in ['/', '/cases', '/admin/readiness', '/audit', '/account']:
    response = opener.open(base + path)
    html = response.read().decode()
    print(json.dumps({'path': path, 'status': response.status, 'auth_marker': 'MFAI_ACTIVE_TEMPLATE_AUTH' in html, 'sidebar': 'sidebar-nav' in html, 'styles': re.findall(r'href="([^"]+\.css[^"]*)"', html)}))
