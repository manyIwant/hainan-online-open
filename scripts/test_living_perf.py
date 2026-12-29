"""Exercise the original and patched renderer in Chrome on an isolated triangle.

Run with a V preview directory before living_perf.apply. An explicit Chromium
path can be supplied with --chrome. Requires Playwright and WebGPU hardware.
"""
import argparse
import shutil
import tempfile
from pathlib import Path
from urllib.parse import urlsplit

if __package__:
    from .living_perf import apply, RENDERER, HUMAN, MOTOR, SOURCE
else:
    from living_perf import apply, RENDERER, HUMAN, MOTOR, SOURCE


def exercise(browser, base, overlay=None):
    page = browser.new_page()
    requests = []
    errors = []

    def serve(route):
        name = urlsplit(route.request.url).path.lstrip('/')
        if not name:
            return route.fulfill(content_type='text/html', body='<title>GPU fixture</title>')
        file = (base / name).resolve()
        if not file.is_relative_to(base) or not file.is_file():
            return route.abort()
        if overlay and (overlay / name).is_file():
            file = overlay / name
        if name.endswith('.glb'):
            requests.append(name)
        route.fulfill(path=file)

    page.route('**/*', serve)
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.goto('http://127.0.0.1/')
    try:
        probe = (SOURCE / 'probe.mjs').read_text()
        result = page.evaluate(probe, bool(overlay))
        assert not errors, errors
        for step in result:
            if overlay:
                assert step['error'] is None and step['retired'] > 0 and step['left'] == 0, step
            else:
                assert 'used in submit while destroyed' in (step['error'] or ''), step
        print('patched' if overlay else 'baseline', result)
        if overlay:
            assert sorted(requests) == ['native/m01.glb', 'native/m05.glb', 'native/v5.glb'], requests
            print('one request per rig', requests)
    finally:
        page.close()


def verify(base, chrome):
    from playwright.sync_api import sync_playwright
    with tempfile.TemporaryDirectory() as temp, sync_playwright() as playwright:
        site = Path(temp)
        for name in (RENDERER, HUMAN, MOTOR, 'sw.js'):
            (site / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(base / name, site / name)
        files = apply(site)
        assert files == {RENDERER, HUMAN, MOTOR}
        browser = playwright.chromium.launch(executable_path=chrome, headless=True,
            args=['--enable-gpu', '--ignore-gpu-blocklist'])
        try:
            exercise(browser, base)
            exercise(browser, base, site)
        finally:
            browser.close()


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('preview', type=Path)
    cli.add_argument('--chrome')
    args = cli.parse_args()
    verify(args.preview.resolve(), args.chrome)
