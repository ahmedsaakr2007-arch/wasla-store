import json
import os
import secrets
import sys
import tempfile
from pathlib import Path
from urllib.request import Request, urlopen


PRODUCT_PATH = '/p/fast-charger-33w'
PAGE_MARKERS = {
    '/': ('<h1', 'id="products"', PRODUCT_PATH),
    PRODUCT_PATH: ('<h1', 'class="product"', 'name="product_id"'),
}
PRODUCTION_URL = 'https://wasla-store-weld.vercel.app'
ROOT = Path(__file__).resolve().parent


def verify_vercel_routing():
    import tomllib

    config = json.loads((ROOT / 'vercel.json').read_text())
    allowed = {'$schema', 'buildCommand', 'functions'}
    unexpected = set(config) - allowed
    if unexpected:
        raise RuntimeError(f'Use native Flask routing; unverified Vercel config keys: {sorted(unexpected)}')
    if config.get('buildCommand') != 'python release_smoke.py':
        raise RuntimeError('Vercel must run this smoke check as its build command')
    with (ROOT / 'pyproject.toml').open('rb') as file:
        entrypoint = tomllib.load(file).get('tool', {}).get('vercel', {}).get('entrypoint')
    if entrypoint != 'api.index:app':
        raise RuntimeError(f'Expected Vercel Flask entrypoint api.index:app; got {entrypoint!r}')
    print('Vercel native Flask routing configuration verified', flush=True)


def verify(path, response_status, content_type, page):
    if response_status != 200 or 'text/html' not in content_type:
        raise RuntimeError(f'{path}: expected HTTP 200 HTML, got {response_status} {content_type}')
    missing = [marker for marker in PAGE_MARKERS[path] if marker not in page]
    if missing:
        raise RuntimeError(f'{path}: expected rendered content missing: {missing}')
    print(f'{path}: rendered HTML verified', flush=True)


def cold_start():
    verify_vercel_routing()
    if (ROOT / 'seed.db').exists():
        raise RuntimeError('Expected a clean checkout without seed.db')
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    with tempfile.TemporaryDirectory(prefix='wasla-release-') as directory:
        db = Path(directory) / 'store.db'
        os.environ.update(STORE_DB=str(db), STORE_SECRET=secrets.token_hex(32), STORE_PREVIEW='0', STORE_HTTPS='1')
        from api.index import app

        if not db.is_file():
            raise RuntimeError('Vercel entrypoint did not create a database')
        with app.test_client() as client:
            for path in PAGE_MARKERS:
                response = client.get(path, base_url='https://wasla-ci.invalid')
                verify(path, response.status_code, response.content_type, response.get_data(as_text=True))


def live():
    for path in PAGE_MARKERS:
        url = PRODUCTION_URL + path
        with urlopen(Request(url, headers={'User-Agent': 'Wasla release smoke check'}), timeout=20) as response:
            if response.geturl() != url:
                raise RuntimeError(f'{path}: unexpected redirect to {response.geturl()}')
            verify(path, response.status, response.headers.get('Content-Type', ''), response.read().decode('utf-8'))


if __name__ == '__main__':
    if sys.argv[1:] == ['--live']:
        live()
    elif not sys.argv[1:]:
        cold_start()
    else:
        raise SystemExit('Usage: release_smoke.py [--live]')
