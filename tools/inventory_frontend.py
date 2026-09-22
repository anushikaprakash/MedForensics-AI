"""Generate the actual route/template inventory; database reads only."""
import ast
import inspect
import json
from pathlib import Path
import re
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import create_app
from app.extensions import db
from sqlalchemy import text

app = create_app()
out = Path('outputs/unified-ui')
out.mkdir(parents=True, exist_ok=True)
with app.app_context():
    db.session.execute(text('PRAGMA query_only=ON'))
    ids = {}
    for mapper in db.Model.registry.mappers:
        model = mapper.class_
        if hasattr(model, 'id'):
            try:
                statement = db.select(model.id)
                if model.__name__ == 'ReportGenerationRun':
                    statement = statement.where(model.status.in_(('Completed', 'Completed With Warnings')))
                ids[model.__name__] = db.session.scalar(statement.limit(1))
            except Exception:
                pass
    routes=[]
    for rule in sorted(app.url_map.iter_rules(), key=lambda r: r.rule):
        view=app.view_functions[rule.endpoint]
        try: source=inspect.getsource(view)
        except (OSError,TypeError): source=''
        templates=re.findall(r'render_template\(\s*["\']([^"\']+)',source)
        routes.append(dict(rule=rule.rule,endpoint=rule.endpoint,methods=sorted(rule.methods-{'OPTIONS','HEAD'}),arguments=sorted(rule.arguments),templates=templates))
    templates=[]
    for p in sorted(Path('app/templates').rglob('*.html')):
        content=p.read_text(encoding='utf-8')
        templates.append(dict(file=p.as_posix(),extends=re.findall(r'extends\s+["\']([^"\']+)',content),standalone='<html' in content,legacy_nav='class="main-nav"' in content))
    (out/'inventory.json').write_text(json.dumps(dict(routes=routes,templates=templates,representative_ids=ids),indent=2),encoding='utf-8')
    lines = ['# Registered MedForensics routes and template inventory', '',
             'Meridian is a separate Flask application and is not registered in this runtime.', '',
             '| Route | Endpoint | Methods | Direct template |', '|---|---|---|---|']
    lines.extend(f"| {r['rule']} | {r['endpoint']} | {', '.join(r['methods'])} | {', '.join(r['templates']) or 'Helper, redirect, API, or file response'} |" for r in routes)
    lines += ['', '## Template inheritance', '', '| Template | Parent |', '|---|---|']
    lines.extend(f"| {t['file']} | {', '.join(t['extends']) or 'Standalone shell or partial'} |" for t in templates)
    (out/'inventory.md').write_text('\n'.join(lines),encoding='utf-8')
    db.session.rollback()
print(f'{len(routes)} registered routes; {len(templates)} HTML templates inventoried.')
