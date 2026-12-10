"""Full local browser E2E smoke using a disposable SQLite database and Chromium.

Usage: python scripts/run_e2e.py
Set E2E_CHROMIUM_EXECUTABLE=/usr/bin/chromium if Playwright browser is not installed.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.request import urlopen
from urllib import request as urllib_request, error as urllib_error

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / 'evidence' / 'final'
OUTPUT.mkdir(parents=True, exist_ok=True)
PORT = 18765
BASE = f'http://127.0.0.1:{PORT}'


def wait_for_server() -> None:
    for _ in range(70):
        try:
            with urlopen(BASE + '/health', timeout=0.5) as response:
                if json.load(response)['database'] == 'connected':
                    return
        except Exception:
            time.sleep(.25)
    raise RuntimeError('StudyTrack E2E server did not become healthy')


def main() -> None:
    with tempfile.TemporaryDirectory(prefix='studytrack-e2e-') as temp:
        env = dict(os.environ)
        env['DATABASE_URL'] = 'sqlite:///' + str(Path(temp) / 'e2e.db')
        env['SESSION_SECRET'] = 'temporary-local-e2e-only-secret'
        env['COOKIE_SECURE'] = 'false'
        process = subprocess.Popen(
            [sys.executable, '-m', 'uvicorn', 'app.main:app', '--host', '127.0.0.1', '--port', str(PORT)],
            cwd=ROOT, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
        )
        try:
            wait_for_server()
            with sync_playwright() as pw:
                executable = os.environ.get('E2E_CHROMIUM_EXECUTABLE')
                browser = pw.chromium.launch(headless=True, executable_path=executable if executable else None,
                                             args=['--no-sandbox'])
                context = browser.new_context(viewport={'width': 1440, 'height': 900}, accept_downloads=True)
                page = context.new_page()
                # Optional route bridge for restricted localhost networking.
                # Requests still use the real application endpoints.
                def bridge(route):
                    req = route.request
                    body = req.post_data_buffer
                    request = urllib_request.Request(req.url, data=body, method=req.method,
                        headers={key: value for key, value in req.headers.items()
                                 if key.lower() not in {'host', 'content-length', 'accept-encoding'}})
                    try:
                        response = urllib_request.urlopen(request, timeout=10)
                    except urllib_error.HTTPError as exc:
                        response = exc
                    content = response.read()
                    headers = {key: value for key, value in response.headers.items()
                               if key.lower() not in {'transfer-encoding', 'content-encoding', 'content-length'}}
                    route.fulfill(status=response.status, headers=headers, body=content)
                if os.environ.get('E2E_HTTP_BRIDGE', '0') == '1':
                    page.route(BASE + '/**', bridge)
                page.goto(BASE, wait_until='networkidle')
                page.screenshot(path=str(OUTPUT / '01_login.png'), full_page=True)
                page.locator('#registerMode').click()
                page.locator('#authName').fill('Demo Student')
                page.locator('#authEmail').fill('student@example.org')
                page.locator('#authPassword').fill('demo-pass-2026')
                page.locator('#authSubmit').click()
                page.locator('#dashboard').wait_for(state='visible')
                page.screenshot(path=str(OUTPUT / '02_empty_dashboard.png'), full_page=True)
                page.locator('#course').fill('COMP 425')
                page.locator('#title').fill('Milestone 6 Final Report')
                page.locator('#dueDate').fill('2026-12-11')
                page.locator('#difficulty').select_option('Hard')
                page.locator('#time').select_option(label='3 hours')
                page.locator('#submitForm').click()
                page.get_by_text('Assignment saved in the database.').wait_for(state='visible')
                assert page.locator('.assignment').count() == 1
                page.screenshot(path=str(OUTPUT / '03_assignment_saved.png'), full_page=True)
                page.get_by_role('button', name='Edit Milestone 6 Final Report').click()
                page.locator('#title').fill('Final documentation and report')
                page.locator('#submitForm').click()
                page.get_by_text('Assignment updated in the database.').wait_for(state='visible')
                assert page.get_by_text('Final documentation and report').count() >= 1
                page.get_by_role('button', name='Complete Final documentation and report').click()
                page.get_by_role('button', name='Reopen Final documentation and report').wait_for(state='visible')
                page.screenshot(path=str(OUTPUT / '04_completed.png'), full_page=True)
                page.get_by_role('button', name='Reopen Final documentation and report').click()
                page.get_by_role('button', name='Complete Final documentation and report').wait_for(state='visible')
                page.locator('#planMinutes').select_option('60')
                page.locator('#planForm button[type=submit]').click()
                page.locator('.plan-item').first.wait_for(state='visible')
                page.screenshot(path=str(OUTPUT / '05_local_ml_plan.png'), full_page=True)
                mode_note = page.locator('.plan-notice').inner_text()
                page.reload(wait_until='networkidle')
                assert page.locator('.assignment').count() == 1
                page.screenshot(path=str(OUTPUT / '06_persisted_reload.png'), full_page=True)
                # Width checks include an actual saved assignment and interactive form.
                for width in (360, 730, 1130, 1920):
                    page.set_viewport_size({'width': width, 'height': 900})
                    assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth'), f'Horizontal overflow at {width}px'
                    page.locator('#course').wait_for(state='visible')
                    page.locator('#submitForm').wait_for(state='visible')
                    if width in (360, 1920):
                        page.screenshot(path=str(OUTPUT / f'viewport_{width}.png'), full_page=True)
                print('PASS: responsive dashboard width checks at 360, 730, 1130 and 1920 px')
                page.set_viewport_size({'width': 1440, 'height': 900})
                page.evaluate('document.activeElement.blur()')
                expected_ids = {'logoutBtn', 'openForm', 'course', 'title', 'dueDate', 'time',
                                'difficulty', 'submitForm', 'planMinutes', 'allowAI'}
                reached = set()
                for _ in range(45):
                    page.keyboard.press('Tab')
                    state = page.evaluate("""() => {
                      const a = document.activeElement;
                      const s = getComputedStyle(a);
                      return {id: a.id, tag: a.tagName, focus: (a.matches(':focus') || a.matches(':focus-within')), outline: s.outlineStyle, width: parseFloat(s.outlineWidth)};
                    }""")
                    if state['id'] in expected_ids:
                        assert state['focus'] and state['outline'] != 'none' and state['width'] > 0, state
                        reached.add(state['id'])
                    if expected_ids <= reached:
                        break
                assert expected_ids <= reached, f'Unreachable controls: {expected_ids - reached}'
                print('PASS: keyboard reachability and visible focus for main dashboard controls')

                page.once('dialog', lambda dlg: dlg.accept())
                page.get_by_role('button', name='Delete Final documentation and report').click()
                page.get_by_text('No assignments yet.').wait_for(state='visible')
                page.screenshot(path=str(OUTPUT / '07_deleted.png'), full_page=True)
                page.locator('#logoutBtn').click()
                page.locator('#authScreen').wait_for(state='visible')
                browser.close()
                print('PASS: register, save, edit, complete/reopen, local ML plan, reload, delete, logout')
                print('Plan notice:', mode_note)
                print('Screenshots:', str(OUTPUT))
        finally:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()

if __name__ == '__main__':
    main()
