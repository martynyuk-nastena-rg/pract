from playwright.sync_api import sync_playwright
from pathlib import Path
import shutil
# Optional: pip install playwright; chromium must be installed. Start a fresh demo server first.
out=Path(__file__).resolve().parents[1]/'docs/figures'
with sync_playwright() as p:
 b=p.chromium.launch(headless=True,executable_path=shutil.which('chromium') or shutil.which('google-chrome'),args=['--no-sandbox']);page=b.new_page(viewport={'width':1280,'height':1000},device_scale_factor=1)
 page.goto('http://127.0.0.1:8765');page.get_by_text('Готовы к старту: 3, 5',exact=True).wait_for()
 page.screenshot(path=str(out/'app-initial.png'),full_page=True)
 cards=page.locator('.card');cards.nth(3).get_by_role('button',name='in_progress',exact=True).click();page.get_by_role('status').filter(has_text='Ошибка:').wait_for()
 page.screenshot(path=str(out/'app-blocked.png'),full_page=True)
 cards.nth(2).get_by_role('button',name='Вход: character v1',exact=True).click();page.get_by_text('Задача 3 → версия ID 1',exact=True).wait_for()
 cards.nth(2).get_by_role('button',name='in_progress',exact=True).click();cards.nth(2).get_by_role('button',name='review',exact=True).click()
 page.locator('#member').select_option('2');cards.nth(2).get_by_role('button',name='approved',exact=True).click()
 page.get_by_text('Готовы к старту: 4, 5',exact=True).wait_for();page.reload();page.get_by_text('Готовы к старту: 4, 5',exact=True).wait_for()
 page.screenshot(path=str(out/'app-approved.png'),full_page=True)
 print('Browser workflow passed: blocked successor, input binding, task approval, reload persistence.')
 b.close()
