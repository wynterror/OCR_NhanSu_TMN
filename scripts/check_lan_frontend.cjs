'use strict';
// Read-only browser smoke on the live LAN app. No personnel screenshots/logs.
const { chromium } = require('playwright');
const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const path = require('node:path');

(async () => {
  const base = process.env.OCR_LAN_URL || 'http://192.168.2.188:8001';
  const origin = new URL(base).origin;
  if (!['192.168.2.188', '127.0.0.1', 'localhost'].includes(new URL(base).hostname)) throw new Error('Unapproved smoke target');
  const channel = process.env.BROWSER_CHANNEL || 'msedge';
  const synthetic = process.env.OCR_SYNTHETIC_REPORT
    ? JSON.parse(await fs.readFile(process.env.OCR_SYNTHETIC_REPORT, 'utf8')) : null;
  if (synthetic && (!synthetic.passed || !synthetic.synthetic_record_created || !/^[a-f0-9-]{36}$/.test(synthetic.synthetic_document_id))) throw new Error('Invalid synthetic acceptance record');
  const expectedRevoked = synthetic ? 1 : 0;
  const browser = await chromium.launch({ headless: true, channel });
  const report = { base_url: base, channel, browser_version: browser.version(),
    test_location: 'server browser using LAN URL; not a remote client/VLAN', production_mutations: 0 };
  let attemptedWrites = 0, syntheticWrites = 0;
  let context;
  try {
    context = await browser.newContext();
    // Inspect the REAL app's TSV payload in memory without putting personnel
    // data on the OS clipboard or into screenshots/logs. API/DOM remain real.
    await context.addInitScript(() => {
      Object.defineProperty(navigator, 'clipboard', { configurable: true, value: {
        writeText: async (text) => {
          const rows = text.split(/\r?\n/).map((row) => row.split('\t'));
          window.__copySummary = { calls: (window.__copySummary?.calls || 0) + 1,
            rows: rows.length, sevenColumns: rows.every((row) => row.length === 7),
            containsSynthetic: text.includes('__DEPLOYMENT_TEST__'),
            emailHeader: rows[0].some((cell) => cell.toUpperCase() === 'EMAIL'),
            syntheticPhoneText: rows.length === 1 && rows[0][3] === '0000000000' };
        },
      } });
    });
    await context.route('**/*', (route) => {
      const request = route.request();
      if (!['GET', 'HEAD'].includes(request.method())) {
        if (synthetic && request.method() === 'POST' && new URL(request.url()).origin === origin &&
            ['/revoke','/restore'].some((action) => new URL(request.url()).pathname === '/api/documents/' + synthetic.synthetic_document_id + action)) {
          syntheticWrites++;
          return route.continue();
        }
        attemptedWrites++;
        return route.abort();
      }
      return new URL(request.url()).origin === origin ? route.continue() : route.abort();
    });
    const page = await context.newPage();
    const pageErrors = [];
    page.on('pageerror', (error) => pageErrors.push(error.name));
    const response = await page.goto(base);
    assert.equal(response.status(), 200);
    await page.waitForFunction(() => document.getElementById('historyState').textContent.startsWith('Đã tải'));
    const initialCount = await page.locator('#historyBody tr[data-index]').count();
    assert.equal(await page.locator('#stateFilter').inputValue(), 'active');
    assert.deepEqual(await page.locator('#stateFilter option').evaluateAll((nodes) => nodes.map((node) => node.value)), ['active', 'revoked', 'all']);
    assert.equal(await page.locator('#reviewForm input, #reviewForm textarea').count(), 6);
    assert.equal(await page.locator('[name="email"]').count(), 0);
    await page.locator('#copyAllBtn').click();
    await page.waitForFunction(() => window.__copySummary?.calls === 1);
    const initialCopy = await page.evaluate(() => window.__copySummary);
    assert.equal(initialCopy.rows, initialCount + 1);
    assert.equal(initialCopy.sevenColumns, true);
    assert.equal(initialCopy.containsSynthetic, false);
    assert.equal(initialCopy.emailHeader, false);
    if (initialCount) {
      await page.locator('#historyBody .row-open').first().click();
      await page.locator('#documentImageLink').waitFor({ state: 'visible' });
      await page.locator('#revokeBtn').click();
      assert.equal(await page.locator('#lifecycleDialog').evaluate((node) => node.open), true);
      assert.equal(await page.locator('#revokeReason').evaluate((node) => node.required), true);
      await page.locator('#revokeReason').fill('Kiểm tra giao diện, không gửi thao tác');
      await page.locator('#cancelLifecycleBtn').click();
      assert.equal(await page.locator('#lifecycleDialog').evaluate((node) => node.open), false);
      await page.locator('#revokeBtn').click();
      await page.keyboard.press('Escape');
      assert.equal(await page.locator('#lifecycleDialog').evaluate((node) => node.open), false);
    }
    await page.locator('#stateFilter').selectOption('revoked');
    await page.waitForFunction((count) => document.getElementById('historyState').textContent.startsWith(`Đã tải ${count}`), expectedRevoked);
    assert.equal(await page.locator('#copyAllBtn').isDisabled(), true);
    if (synthetic) {
      const id = synthetic.synthetic_document_id;
      await page.locator(`#historyBody tr:has(a[href="/api/documents/${id}/image"]) .row-open`).click();
      await page.locator('#restoreBtn').waitFor({ state: 'visible' });
      assert.equal(await page.locator('#hoTen').isDisabled(), true);
      assert.match(await page.locator('#hoTen').inputValue(), /^__DEPLOYMENT_TEST__/);
      await page.locator('#restoreBtn').click();
      await page.locator('#confirmLifecycleBtn').click();
      await page.waitForFunction(() => !document.getElementById('saveBtn').disabled);
      await page.locator('#copyOneBtn').click();
      await page.waitForFunction(() => window.__copySummary?.calls === 2);
      const singleCopy = await page.evaluate(() => window.__copySummary);
      assert.equal(singleCopy.rows, 1);
      assert.equal(singleCopy.sevenColumns, true);
      assert.equal(singleCopy.syntheticPhoneText, true);
      await page.locator('#revokeBtn').click();
      await page.locator('#confirmLifecycleBtn').click();
      assert.equal(syntheticWrites, 1, 'Required reason must prevent the second POST');
      await page.locator('#revokeReason').fill('Kết thúc kiểm thử giao diện bằng dữ liệu giả lập');
      await page.locator('#confirmLifecycleBtn').click();
      await page.waitForFunction(() => document.getElementById('resultStatus').textContent === 'Đã thu hồi' && document.getElementById('lifecycleForm').getAttribute('aria-busy') === 'false');
      assert.equal(syntheticWrites, 2);
      report.real_ui_synthetic_restore_revoke = true;
      report.synthetic_final_state = 'revoked';
    }
    await page.locator('#stateFilter').selectOption('all');
    await page.waitForFunction((count) => document.querySelectorAll('#historyBody tr[data-index]').length === count && document.getElementById('historyState').textContent.startsWith('Đã tải'), initialCount + expectedRevoked);
    assert.equal(await page.locator('#historyBody [data-lifecycle="revoke"]').count(), initialCount);
    await page.locator('#copyAllBtn').click();
    await page.waitForFunction((calls) => window.__copySummary?.calls === calls, synthetic ? 3 : 2);
    const allCopy = await page.evaluate(() => window.__copySummary);
    assert.equal(allCopy.rows, initialCount + 1);
    assert.equal(allCopy.sevenColumns, true);
    assert.equal(allCopy.containsSynthetic, false);
    assert.deepEqual(pageErrors, []);
    assert.equal(attemptedWrites, 0);
    report.active_rows = initialCount;
    report.default_active_filter = true;
    report.three_filters = true;
    report.six_fields_no_email = true;
    report.revoke_dialog_required_cancel_escape = true;
    report.synthetic_mutations = syntheticWrites;
    report.tsv_seven_columns_revoked_excluded = true;
    report.clipboard_boundary = 'payload captured in memory; OS clipboard unchanged';
    report.passed = true;
  } catch (error) {
    report.passed = false;
    report.error_type = error.name;
  } finally {
    if (synthetic && !report.passed && context) {
      try {
        const endpoint = origin + '/api/documents/' + synthetic.synthetic_document_id;
        const state = await (await context.request.get(endpoint)).json();
        if (!state.document.ho_ten.startsWith('__DEPLOYMENT_TEST__')) throw new Error('Synthetic identity mismatch');
        if (!state.document.revoked_at) {
          const result = await context.request.post(endpoint + '/revoke', {
            headers: { 'X-OCR-Action': 'confirm' }, data: { reason: 'Thu hồi bản ghi giả lập sau bài nghiệm thu UI chưa đạt' },
          });
          if (!result.ok()) throw new Error('Synthetic cleanup failed');
        }
        report.synthetic_final_state = 'revoked';
      } catch { report.synthetic_cleanup_needs_review = true; }
    }
    await browser.close();
  }
  const destination = process.env.OCR_LAN_REPORT || path.join(__dirname, '..', '.cache', `lan-smoke-${channel}-${Date.now()}.json`);
  await fs.writeFile(destination, JSON.stringify(report, null, 2), 'utf8');
  console.log(JSON.stringify(report, null, 2));
  console.log('Private report:', destination);
  process.exitCode = report.passed ? 0 : 1;
})().catch((error) => { console.error('LAN smoke blocked:', error.name); process.exitCode = 1; });
