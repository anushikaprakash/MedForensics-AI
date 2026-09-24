"""Run full regression or seal a source-bound, fail-closed closure audit."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import sys
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app.guidance.verification import source_fingerprint

OUT = ROOT/'outputs/closure-a'


def now():
    return datetime.now(timezone.utc).isoformat()


def save(path, obj):
    path.write_text(json.dumps(obj, indent=2)+'\n', encoding='utf-8')


def run_tests():
    OUT.mkdir(parents=True, exist_ok=True)
    save(OUT/'test-start.json', {'started_at': now(), 'source_sha256': source_fingerprint()})
    return subprocess.call([sys.executable, '-B', '-m', 'pytest', 'tests', 'self_ai/tests', '-q',
        '-p', 'no:cacheprovider', '--junitxml=outputs/closure-a/full-suite.xml'], cwd=ROOT)


def seal():
    from dotenv import load_dotenv
    load_dotenv(ROOT/'.env')
    from app import create_app
    from app.guidance.registry import FEATURES
    from app.mfai.history import training_history
    start = json.loads((OUT/'test-start.json').read_text())
    browser = json.loads((OUT/'browser-results.json').read_text())
    document = ET.parse(OUT/'full-suite.xml').getroot()
    suites = list(document.iter('testsuite'))
    counts = {k: sum(int(s.get(k, '0')) for s in suites) for k in ('tests','failures','errors','skipped')}
    if counts['tests'] < 2000 or counts['failures'] or counts['errors']:
        raise SystemExit('Refusing seal: full regression is incomplete or failed.')
    if start['source_sha256'] != source_fingerprint():
        raise SystemExit('Refusing seal: source changed since the full regression started.')
    if not browser['passed'] or not browser['results'] or not browser['linkChecks']:
        raise SystemExit('Refusing seal: live browser checks did not pass.')
    if datetime.fromisoformat(browser['verified_at'].replace('Z','+00:00')) < datetime.fromisoformat(start['started_at']):
        raise SystemExit('Refusing seal: browser check predates tested source.')
    app = create_app()
    with app.app_context():
        history = training_history()
        if not history['verified']: raise SystemExit('Refusing seal: v3 lineage verification failed.')
        receipt = {'passed': True, 'verified_at': now(), 'source_sha256': source_fingerprint(),
            'features': [row[0] for row in FEATURES if row[1]], 'suite': counts,
            'browser_visits': len(browser['results']), 'browser_links': len(browser['linkChecks']),
            'browser_skipped': browser['skipped'], 'training_lineage_checks': len(history['checks']),
            'model_sha256': history['hash'], 'scope': 'Local application regression and browser audit; runtime tools/configuration checked separately. Not real-hospital validation.'}
        save(ROOT/'docs/closure_a_verification.json', receipt)
        lines = ['# Phase A authoritative feature registry', '', f'Verified: {receipt["verified_at"]}', '',
            f'Source SHA-256: `{receipt["source_sha256"]}`', '',
            f'Full application + self_ai suite: {counts["tests"]-counts["skipped"]} passed, {counts["skipped"]} skipped, 0 failures, 0 errors.',
            f'Live browser: {receipt["browser_visits"]} rendered visits, {receipt["browser_links"]} guide links, no failed checks.', '',
            'Status applies to implemented application workflows. Runtime executables, optional settings, role/case permissions and current source-file availability are separate gates shown in Feature Status.', '',
            '| Feature / UI page | Route (entry) | Backend service | Database / record | User action → output | Test | Status |',
            '|---|---|---|---|---|---|---|']
        for name, endpoint, backend, model, action, test in FEATURES:
            route = next((str(r) for r in app.url_map.iter_rules(endpoint)), 'None') if endpoint else 'None'
            status = 'WORKING AND VISIBLE' if endpoint else 'NOT IMPLEMENTED'
            lines.append(f'| {name} | `{route}` | `{backend}` | {model} | {action} | `{test}` | {status} |')
        lines += ['', '## Audit interpretation', '',
            'Before this phase, training-history/lineage proof was working but hidden in release files; saved MFAI results lacked a dedicated inspect/review page; tools lacked case-selection launch links; case guidance did not expose the whole workflow. Those navigation and explanation gaps are now covered by closure tests and live checks.', '',
            'The live hospital connector remains NOT IMPLEMENTED. It has no pretend action. Optional assistant/configured research/edge workflows retain their configuration and role gates. Autopsy requires genuine desktop analysis and an attested export; Wireshark launch is not captured analysis. The test suite uses real installed CLI tools where specified and controlled fixtures/launch stubs for unsafe or interactive operations.', '',
            'No historical missing original was restored or forged. Current case counts are stored records, not fresh byte verification. The evidence page can reverify available originals. Training-history checks read manifests/aggregate records, not locked-test rows.', '',
            '## Verification artifacts', '',
            '- `outputs/closure-a/full-suite.xml`: complete test results.',
            '- `outputs/closure-a/test-start.json`: tested-source fingerprint and start time.',
            '- `outputs/closure-a/browser-results.json`: page, width, link and interactive control checks, including explicit skipped routes without stored representatives.',
            '- `docs/closure_a_verification.json`: machine-readable, source-bound receipt. Changes to application/test/tool source invalidate its green registry statuses.',
            '- Missing representative import/package pages are exercised by isolated integration tests; the browser audit does not claim a live visit to absent records.', '',
            'PHASE A COMPLETE — ALL IMPLEMENTED FEATURES VISIBLE AND USABLE', '',
            'This verdict concerns Phase A usability and verified application behavior, not new live-hospital capability, autonomous correctness or deployment certification. Phase B was not started.']
        (ROOT/'docs/FINAL_CLOSURE_A_REGISTRY.md').write_text('\n'.join(lines)+'\n', encoding='utf-8')
        print(json.dumps(receipt, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('test','seal'))
    args = parser.parse_args()
    if args.action == 'test': sys.exit(run_tests())
    seal()
