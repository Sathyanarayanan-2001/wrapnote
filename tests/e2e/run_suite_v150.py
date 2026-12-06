"""WrapNote 1.5.0 browser tests: the Hub contract (backlog WN-1 and WN-3).

Each check states its input and the expected result worked out by hand. All names are made up.
Run: python tests/e2e/run_suite_v150.py [--base URL] [--chrome PATH] [--round NAME] [--out DIR]
"""
import argparse, json, os, sys, time
from urllib.parse import quote
from playwright.sync_api import sync_playwright

ap = argparse.ArgumentParser()
ap.add_argument('--base', default='http://localhost:8765/')
ap.add_argument('--chrome', default=os.environ.get('CHROME_PATH', ''))
ap.add_argument('--round', default='dev')
ap.add_argument('--out', default='tests/e2e/reports')
args = ap.parse_args()
BASE = args.base
INIT = "localStorage.setItem('wrapnote:quickDone','true');"
results = []
os.makedirs(args.out, exist_ok=True)


def check(name, given, expected, actual, ok=None):
    passed = (expected == actual) if ok is None else bool(ok)
    results.append({'name': name, 'input': given, 'expected': expected, 'actual': actual, 'pass': passed})
    print(('PASS ' if passed else 'FAIL ') + name + ('' if passed else f'  expected={expected!r} actual={actual!r}'))


def wait_js(page, expr, timeout=10000):
    end = time.time() + timeout / 1000
    while time.time() < end:
        try:
            if page.evaluate(expr): return True
        except Exception: pass
        page.wait_for_timeout(150)
    return False


def ready(page): wait_js(page, 'document.body.classList.contains("ready")')


def run(p):
    launch = {'headless': True}
    if args.chrome: launch['executable_path'] = args.chrome
    b = p.chromium.launch(**launch)
    ctx = b.new_context(viewport={'width': 1280, 'height': 900})
    ctx.add_init_script(INIT)
    page = ctx.new_page()
    errors = []
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.on('console', lambda m: errors.append(m.text) if m.type == 'error' else None)

    # A link without the Hub token must ask before creating anything.
    page.goto(BASE + '?add=' + quote('Grid code weekly') + '#home'); ready(page)
    page.wait_for_selector('dialog.dlg')
    check('S1 a plain link asks first', '?add=Grid code weekly, no token', 'Start new minutes?',
          page.locator('dialog.dlg h2').first.inner_text())
    check('S2 the address drops ?add= at once', 'same', '', page.evaluate('location.search'))
    page.locator('dialog.dlg').get_by_role('button', name='Cancel').click(); page.wait_for_timeout(300)
    page.goto(BASE + '#docs'); ready(page); page.wait_for_timeout(300)
    n_docs = page.evaluate("() => document.querySelectorAll('#page-docs tbody tr').length")
    check('S3 Cancel creates no document', 'Cancel in the dialog', 0, n_docs)

    # With the Hub's one-time token the minutes start at once.
    nonce = page.evaluate('() => Suite.issueNonce()')
    page.goto(BASE + '?add=' + quote('Grid code weekly') + '&n=' + nonce + '#home'); ready(page)
    ok = wait_js(page, "location.hash.startsWith('#edit/')")
    check('S4 the Hub token opens new minutes in the editor', 'valid token', True, ok)
    title = page.evaluate('document.title')
    check('S5 the title is the text sent', '"Grid code weekly"', True, title.startswith('Grid code weekly'))

    # Status line for the Hub: no actions yet.
    st = page.evaluate("() => JSON.parse(localStorage.getItem('suite:v1:status:wrapnote'))")
    check('S6 status line for the Hub', 'one new document, no actions', ['No open actions', '#dash'], [st['line'], st['href']])

    # Ctrl+K opens the palette; "mom Site visit" routes here and starts minutes in place.
    page.goto(BASE + '#home'); ready(page)
    page.keyboard.press('Control+K'); page.wait_for_selector('#suite-palette-list li')
    page.keyboard.type('mom Site visit')
    first = page.locator('#suite-palette-list li span').first.inner_text()
    page.keyboard.press('Enter')
    ok2 = wait_js(page, "document.title.startsWith('Site visit')")
    check('S7 Ctrl+K "mom Site visit" starts minutes here', 'Ctrl+K, type, Enter', ['New minutes in WrapNote', True], [first, ok2])
    check('S8 no page errors', 'all of the above', [], errors)
    b.close()


with sync_playwright() as p:
    run(p)
passed = sum(1 for r in results if r['pass'])
print(f'\n1.5.0 suite round {args.round}: {passed}/{len(results)} checks passed')
json.dump(results, open(os.path.join(args.out, f'suite-v150-{args.round}.json'), 'w'), indent=1)
sys.exit(0 if passed == len(results) else 1)
