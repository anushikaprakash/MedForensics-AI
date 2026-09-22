"""Verify normal login redirects and actual sidebar URLs without logging secrets."""
import http.cookiejar
import json
import os
import re
import urllib.parse
import urllib.request
from pathlib import Path

class Redirects(urllib.request.HTTPRedirectHandler):
    records = []
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        self.records.append({'method': req.get_method(), 'status': code,
                             'location': headers.get('Location')})
        return super().redirect_request(req, fp, code, msg, headers, newurl)

base = 'http://127.0.0.1:5077'
jar = http.cookiejar.CookieJar()
redirects = Redirects()
opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar), redirects)
login = opener.open(base + '/login').read().decode()
token = re.search(r'name="csrf_token"[^>]*value="([^"]+)"', login).group(1)
response = opener.open(base + '/login', urllib.parse.urlencode({
    'username': 'admin', 'password': os.environ['MF_DEMO_PASSWORD'], 'csrf_token': token
}).encode())
html = response.read().decode()
nav = html.split('<nav aria-label="Main navigation"', 1)[1].split('</nav>', 1)[0]
rows = []
for href in re.findall(r'href="([^"]+)"', nav):
    page = opener.open(base + href)
    content = page.read().decode()
    rows.append({'route': href, 'status': page.status, 'authenticated': '/login' not in page.url,
                 'shared_skin': 'product-spec.css' in content,
                 'active_count': content.count('aria-current="page"')})
result = {'redirects': redirects.records, 'session_created': any(c.name == 'session' for c in jar),
          'csrf_enabled_form': bool(token), 'routes': rows}
target = Path('outputs/ui-spec')
target.mkdir(parents=True, exist_ok=True)
(target / 'http-checks.json').write_text(json.dumps(result, indent=2))
print(json.dumps(result))
assert all(r['status'] == 200 and r['authenticated'] and r['shared_skin'] and r['active_count'] == 1 for r in rows)
