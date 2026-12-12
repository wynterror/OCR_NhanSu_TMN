'use strict';

// Real browser tests against the static frontend. API routes are mocked;
// these tests neither start OCR nor connect to PostgreSQL.
const { test, before, after, beforeEach, afterEach } = require('node:test');
const assert = require('node:assert/strict');
const http = require('node:http');
const fs = require('node:fs/promises');
const path = require('node:path');
const { chromium } = require('playwright');

const ROOT = path.resolve(__dirname, '..');
const PNG = 'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAIAAACQd1PeAAAADElEQVR4nGP4//8/AAX+Av4N70a4AAAAAElFTkSuQmCC';
const IMAGE = { name: 'quyet-dinh.png', mimeType: 'image/png', buffer: Buffer.from(PNG, 'base64') };
const RECORD = {
  id: '03b6fdae-2091-46c7-99af-000000000001', status: 'SUCCESS', warnings: [],
  document_type: 'TRANSFER_DECISION', classification_status: 'CONFIRMED',
  ho_ten: 'Nguyễn Văn An', chuc_vu: 'Chỉ huy phó', so_dien_thoai: '0901234567',
  cong_trinh_hien_tai: 'Công trình A', cong_trinh_dieu_chuyen: 'Công trình B',
  ngay_dieu_chuyen: '2026-11-23', article1_text: 'Điều 1. Điều chuyển Nguyễn Văn An.',
  raw_text: 'Điều 1. Điều chuyển Nguyễn Văn An. Điều 2. Thực hiện.',
};
let server, browser, base, context, page, errors;

before(async () => {
  server = http.createServer(async (request, response) => {
    const assets = { '/': ['index.html', 'text/html'], '/static/app.js': ['app.js', 'text/javascript'], '/static/style.css': ['style.css', 'text/css'] };
    const asset = assets[request.url];
    if (!asset) { response.writeHead(404).end(); return; }
    response.setHeader('Content-Type', asset[1] + '; charset=utf-8');
    response.end(await fs.readFile(path.join(ROOT, 'static', asset[0])));
  });
  await new Promise((resolve) => server.listen(0, '127.0.0.1', resolve));
  base = `http://127.0.0.1:${server.address().port}`;
  browser = await chromium.launch({ headless: true, ...(process.env.BROWSER_CHANNEL ? { channel: process.env.BROWSER_CHANNEL } : {}) });
  console.log(`Browser: ${process.env.BROWSER_CHANNEL || 'chromium'} ${browser.version()}`);
});
after(async () => {
  await browser?.close();
  if (server) await new Promise((resolve) => server.close(resolve));
});
beforeEach(async () => {
  context = await browser.newContext({ viewport: { width: 1366, height: 900 }, permissions: ['clipboard-read', 'clipboard-write'] });
  page = await context.newPage();
  errors = [];
  page.on('pageerror', (error) => errors.push(error.message));
  await page.route('**/api/**', (route) => {
    const url = new URL(route.request().url());
    const json = url.pathname === '/api/health' ? { database: 'postgresql:ok', ocr: 'ready' }
      : route.request().method() === 'POST' ? { duplicate: false, document: RECORD }
      : route.request().method() === 'PATCH' ? { document: { ...RECORD, ...route.request().postDataJSON(), status: 'VERIFIED' } }
      : /^\/api\/documents\/[^/]+$/.test(url.pathname) ? { document: RECORD }
      : { documents: [RECORD] };
    return route.fulfill({ json });
  });
});
afterEach(async () => {
  await context.close();
  assert.deepEqual(errors, [], 'No uncaught JavaScript errors');
});

async function boot() {
  await page.goto(base);
  await page.waitForFunction(() => document.getElementById('historyState').textContent.startsWith('Đã tải'));
}
async function transferTab() {
  await page.locator('[name="documentType"][value="TRANSFER_DECISION"]').check();
  await page.waitForFunction(() => document.querySelectorAll('#historyHead th').length === 11);  // 9 sheet columns + status + actions
}
async function rowAction(action) {
  const menu = page.locator('#historyBody .row-menu').first();
  if (!await menu.evaluate((node) => node.open)) await menu.locator('summary').click();
  await menu.locator(`[data-lifecycle="${action}"]`).click();
}
async function validity(value) {
  if (await page.locator('#stateFilter').isVisible()) await page.locator('#stateFilter').selectOption(value);
  else await page.locator(`[name="validity"][value="${value}"]`).check();
}
async function selected() {
  await page.waitForFunction(() => !document.getElementById('submitBtn').disabled);
}
async function openResult() {
  await page.getByRole('button', { name: 'Mở kết quả:' }).click();
  await page.waitForFunction(() => document.getElementById('hoTen').value !== '' && !document.getElementById('saveBtn').disabled);
}
async function drop(files, target = '#dropzone') {
  await page.evaluate(({ files, target }) => {
    const transfer = new DataTransfer();
    for (const file of files) transfer.items.add(new File([Uint8Array.from(atob(file.data), (c) => c.charCodeAt(0))], file.name, { type: file.type }));
    const zone = document.querySelector(target);
    for (const type of ['dragenter', 'dragover', 'drop']) zone.dispatchEvent(new DragEvent(type, { bubbles: true, cancelable: true, dataTransfer: transfer }));
  }, { files, target });
}
const dropImage = { name: IMAGE.name, type: IMAGE.mimeType, data: PNG };

async function pasteFiles(files, {itemsOnly = false, target = 'body'} = {}) {
  return page.evaluate(({files, itemsOnly, target}) => {
    const transfer = new DataTransfer();
    for (const file of files) {
      transfer.items.add(new File([Uint8Array.from(atob(file.data), c => c.charCodeAt(0))], file.name, {type:file.type}));
    }
    const event = new ClipboardEvent('paste', {bubbles:true, cancelable:true, clipboardData:transfer});
    if (itemsOnly) Object.defineProperty(event, 'clipboardData', {value:{files:[], items:transfer.items}});
    document.querySelector(target).dispatchEvent(event);
    return event.defaultPrevented;
  }, {files, itemsOnly, target});
}

function pasteImage(n, name = 'paste-'+n+'.png') {
  const data = Buffer.concat([IMAGE.buffer, Buffer.from(String(n))]).toString('base64');
  return {name, type:'image/png', data};
}

test('file picker, same-file reselection, image dimensions and native preview dialog', async () => {
  await boot();
  await page.locator('#fileInput').setInputFiles(IMAGE);
  await selected();
  assert.match(await page.locator('#fileDetails').textContent(), /1 × 1 px/);
  await page.locator('#enlargeBtn').focus();
  await page.keyboard.press('Enter');
  assert.equal(await page.locator('#previewDialog').evaluate((node) => node.open), true);
  assert.equal(await page.locator('#previewDialog').evaluate((node) => node.contains(document.activeElement)), true);
  await page.keyboard.press('Escape');
  assert.equal(await page.locator('#enlargeBtn').evaluate((node) => node === document.activeElement), true);
  await page.locator('#fileInput').setInputFiles(IMAGE);
  await selected();
  assert.equal(await page.locator('#fileInput').inputValue(), '');
});

test('browse button opens exactly one picker with Enter and Space', async () => {
  await boot();
  await page.evaluate(() => {
    window.pickerClicks = 0;
    document.getElementById('fileInput').click = () => window.pickerClicks++;
  });
  await page.locator('#browseBtn').focus();
  await page.keyboard.press('Enter');
  await page.keyboard.press('Space');
  assert.equal(await page.evaluate(() => window.pickerClicks), 2);
});

test('the visible picker keeps the first preview when adding one image, including after later selections', async () => {
  await boot();
  const browse = page.locator('#browseBtn');
  const choose = async (button, names) => {
    const [picker] = await Promise.all([page.waitForEvent('filechooser'), button.click()]);
    assert(picker.isMultiple());
    await picker.setFiles(names.map(name => ({...IMAGE, name:name+'.png'})));
  };
  assert.equal(await browse.textContent(), 'Chọn ảnh');
  await choose(browse, ['initial']);
  await selected();
  await choose(page.locator('#changeBtn'), ['replacement']);
  await page.waitForFunction(() => document.querySelector('#fileDetails').textContent.startsWith('replacement.png'));
  assert.equal(await browse.textContent(), 'Thêm ảnh');
  await choose(browse, ['added']);
  const files = page.locator('#batchItems > li strong');
  assert.deepEqual(await files.allTextContents(), ['replacement.png', 'added.png']);
  assert.equal(await page.locator('#batchItems .batch-size').count(), 2);
  await drop(Array.from({length:5}, (_,i) => ({...dropImage, name:'drop-'+i+'.png'})));
  await page.getByRole('button', {name:'Nhận diện tất cả 7 ảnh'}).waitFor();
  await choose(browse, Array.from({length:13}, (_,i) => 'pick-'+i));
  const before = await files.allTextContents();
  assert.equal(before.length, 20);
  await page.setViewportSize({width:390,height:844});
  assert(await page.evaluate(() => document.querySelector('#submitBtn').getBoundingClientRect().bottom
    < document.querySelector('#batchPanel').getBoundingClientRect().top));
  await choose(browse, ['over-limit']);
  assert.match(await page.locator('#notice').textContent(), /tối đa 20 ảnh/);
  assert.deepEqual(await files.allTextContents(), before);
  await page.getByRole('button', {name:'Bỏ ảnh added.png'}).click();
  assert.equal(await files.count(), 19);
  await page.locator('#clearBatch').click();
  await page.locator('#batchPanel').waitFor({state:'hidden'});
  assert.equal(await browse.textContent(), 'Chọn ảnh');
  await choose(browse, ['single']);
  await selected();
  await page.locator('#removeImageBtn').click();
  assert.equal(await browse.textContent(), 'Chọn ảnh');
  assert(await page.locator('#submitBtn').isDisabled());
});

test('drop accepts an image and nested dragleave does not flicker', async () => {
  await boot();
  await page.evaluate(() => {
    const transfer = new DataTransfer();
    transfer.items.add(new File(['x'], 'test.png', { type: 'image/png' }));
    const zone = document.getElementById('dropzone');
    for (const target of [zone, document.getElementById('browseBtn')]) target.dispatchEvent(new DragEvent('dragenter', { bubbles: true, cancelable: true, dataTransfer: transfer }));
    document.getElementById('browseBtn').dispatchEvent(new DragEvent('dragleave', { bubbles: true, dataTransfer: transfer }));
  });
  assert.match(await page.locator('#dropzone').getAttribute('class'), /dragover/);
  await drop([dropImage]);
  await selected();
  assert.doesNotMatch(await page.locator('#dropzone').getAttribute('class'), /dragover/);
});

test('drop rejects a non-image and batches over the limit, and prevents navigation outside target', async () => {
  await boot();
  await drop([{ name: 'notes.txt', type: 'text/plain', data: btoa('text') }]);
  assert.match(await page.locator('#notice').textContent(), /Chỉ hỗ trợ/);
  await drop(Array.from({length:21}, (_,i) => ({...dropImage, name:`photo-${i}.png`})));
  assert.match(await page.locator('#notice').textContent(), /tối đa 20 ảnh/);
  await drop([dropImage], 'body');
  assert.match(await page.locator('#notice').textContent(), /vùng Nguồn/);
  assert.equal(page.url(), base + '/');
});

test('three trusted Ctrl+V image events append to one queue and one click uploads all', async () => {
  const uploads = [];
  await page.route('**/api/documents', route => {
    if (route.request().method() !== 'POST') return route.fallback();
    uploads.push(route.request().postData());
    return route.fulfill({json:{document:RECORD}});
  });
  await boot();
  await page.locator('h1').click();
  for (const [index, color] of ['red','blue','green'].entries()) {
    await page.evaluate(async fill => {
      const canvas = document.createElement('canvas');
      canvas.width = canvas.height = 12;
      const context = canvas.getContext('2d');
      context.fillStyle = fill;
      context.fillRect(0,0,12,12);
      const blob = await new Promise(resolve => canvas.toBlob(resolve,'image/png'));
      await navigator.clipboard.write([new ClipboardItem({'image/png':blob})]);
    }, color);
    await page.keyboard.press('Control+V');
    await page.getByText('Đã thêm 1 ảnh. Tổng cộng '+(index+1)+' ảnh.',{exact:true}).waitFor();
  }
  assert.equal(uploads.length, 0);
  assert.equal(await page.locator('#batchItems > li').count(), 3);
  await page.getByRole('button',{name:'Nhận diện tất cả 3 ảnh'}).click();
  await page.getByText('Đã xử lý 3 tệp. Mở được 3 hồ sơ, 0 tệp lỗi.').waitFor();
  assert.equal(uploads.length, 3);
});

test('clipboard appends to a picker preview, accepts drop after paste and preserves queue through reload', async () => {
  await boot();
  await page.locator('#fileInput').setInputFiles(IMAGE);
  await selected();
  assert(await pasteFiles([pasteImage(1)]));
  await page.getByText('Đã thêm 1 ảnh. Tổng cộng 2 ảnh.',{exact:true}).waitFor();
  await selected();
  await drop([pasteImage(2), pasteImage(3), pasteImage(4)]);
  await page.getByRole('button',{name:'Nhận diện tất cả 5 ảnh'}).waitFor();
  assert(await pasteFiles([pasteImage(5, '')],{itemsOnly:true}));
  await page.getByText('Đã thêm 1 ảnh. Tổng cộng 6 ảnh.',{exact:true}).waitFor();
  await page.locator('#batchItems img:not([hidden])').nth(5).waitFor();
  const names = page.locator('#batchItems > li strong');
  assert.deepEqual(await names.allTextContents(), [IMAGE.name,'paste-1.png','paste-2.png','paste-3.png','paste-4.png','anh-clipboard-6.png']);
  await page.reload();
  await page.getByText(/Đã khôi phục danh sách/).waitFor();
  await selected();
  assert(await pasteFiles([pasteImage(5,'different-name.png')]));
  await page.getByText('Bỏ qua 1 ảnh trùng.',{exact:true}).waitFor();
  assert.equal(await names.count(), 6);
});

test('one clipboard event uses FileList once, skips invalid files and rejects an over-limit paste atomically', async () => {
  await boot();
  const invalid = {name:'broken.png',type:'image/png',data:btoa('not an image')};
  const unsupported = {name:'notes.txt',type:'text/plain',data:btoa('notes')};
  assert(await pasteFiles([pasteImage(1),invalid,unsupported,pasteImage(2),pasteImage(2,'same-data.png')]));
  await page.getByText(/Đã thêm 2 ảnh. Tổng cộng 2 ảnh. Bỏ qua 1 ảnh trùng. Bỏ qua 2 tệp ảnh không hợp lệ/).waitFor();
  await selected();
  await drop(Array.from({length:17},(_,i)=>pasteImage(i+3)));
  assert.equal(await page.locator('#batchItems > li').count(),19);
  assert(await pasteFiles([pasteImage(20),pasteImage(21)]));
  await page.getByText(/Danh sách hiện tại được giữ nguyên/).waitFor();
  assert.equal(await page.locator('#batchItems > li').count(), 19);
  assert(await pasteFiles([pasteImage(20)]));
  await page.getByText('Đã thêm 1 ảnh. Tổng cộng 20 ảnh.',{exact:true}).waitFor();
  assert(await pasteFiles([pasteImage(21)]));
  await page.getByText(/Hãy bỏ bớt ảnh hoặc bắt đầu lượt mới/).waitFor();
  assert.equal(await page.locator('#batchItems > li').count(), 20);
});

test('Ctrl+V leaves text inputs, textarea, text-only clipboard and open dialogs alone', async () => {
  await boot();
  await transferTab();
  await openResult();
  const text = 'Nội dung từ clipboard';
  await page.evaluate(value => navigator.clipboard.writeText(value), text);
  for (const field of ['#hoTen','#congTrinhCu','#search']) {
    await page.locator(field).fill('');
    await page.locator(field).focus();
    await page.keyboard.press('Control+V');
    assert.equal(await page.locator(field).inputValue(), text);
  }
  await page.locator('h1').click();
  await page.keyboard.press('Control+V');
  assert.equal(await page.locator('#batchItems > li').count(),0);
  await page.locator('#revokeBtn').click();
  assert(await page.locator('#lifecycleDialog').evaluate(dialog => dialog.open));
  assert.equal(await pasteFiles([pasteImage(1)],{target:'#lifecycleTitle'}),false);
  assert.equal(await page.locator('#batchItems > li').count(),0);
});

test('paste preserves nested contenteditable and handles null clipboard files', async () => {
  await boot();
  const result = await page.evaluate(() => {
    const editable = document.createElement('div');
    editable.contentEditable = 'true';
    editable.innerHTML = '<span>Nhập văn bản</span>';
    document.body.append(editable);
    const clipboard = new DataTransfer();
    clipboard.items.add(new File(['x'], 'fake.png', { type: 'image/png' }));
    const event = new ClipboardEvent('paste', { bubbles: true, cancelable: true, clipboardData: clipboard });
    editable.firstChild.dispatchEvent(event);
    editable.remove();
    const nullEvent = new Event('paste', { bubbles: true, cancelable: true });
    Object.defineProperty(nullEvent, 'clipboardData', { value: { items: [{ kind: 'file', getAsFile: () => null }], files: [] } });
    document.body.dispatchEvent(nullEvent);
    return event.defaultPrevented;
  });
  assert.equal(result, false);
  assert.match(await page.locator('#notice').textContent(), /Clipboard chưa cung cấp/);
});

test('invalid files retain the previous image; MIME-less Windows files work', async () => {
  await boot();
  await page.locator('#fileInput').setInputFiles({ ...IMAGE, mimeType: '' });
  await selected();
  const source = await page.locator('#preview').getAttribute('src');
  for (const bad of [
    { name: 'empty.png', mimeType: 'image/png', buffer: Buffer.alloc(0) },
    { name: 'huge.png', mimeType: 'image/png', buffer: Buffer.alloc(15 * 1024 * 1024 + 1) },
    { name: 'broken.png', mimeType: 'image/png', buffer: Buffer.from('not an image') },
    { name: 'unsafe.svg', mimeType: 'image/svg+xml', buffer: Buffer.from('<svg/>') },
  ]) {
    await page.locator('#fileInput').setInputFiles(bad);
    await page.waitForFunction(() => document.getElementById('notice').classList.contains('bad'));
    assert.equal(await page.locator('#preview').getAttribute('src'), source);
    assert.equal(await page.locator('#submitBtn').isEnabled(), true);
  }
});

test('rejects images over 20 million pixels before submitting', async () => {
  await boot();
  await page.evaluate(async () => {
    const canvas = document.createElement('canvas');
    canvas.width = 5001; canvas.height = 4000;
    const blob = await new Promise((resolve) => canvas.toBlob(resolve));
    const transfer = new DataTransfer();
    transfer.items.add(new File([blob], 'too-many-pixels.png', { type: 'image/png' }));
    const input = document.getElementById('fileInput');
    input.files = transfer.files;
    input.dispatchEvent(new Event('change'));
  });
  await page.waitForFunction(() => document.getElementById('notice').textContent.includes('20 triệu pixel'));
  assert.equal(await page.locator('#submitBtn').isDisabled(), true);
});

test('TIFF has an explicit preview fallback while upload stays available', async () => {
  await boot();
  await page.locator('#fileInput').setInputFiles({ name: 'scan.tiff', mimeType: 'image/tiff', buffer: Buffer.from('TIFF placeholder: server validates contents') });
  await selected();
  assert.equal(await page.locator('#previewUnavailable').isVisible(), true);
  assert.equal(await page.locator('#enlargeBtn').isDisabled(), true);
  assert.equal(await page.locator('#originalLink').getAttribute('href').then((value) => value.startsWith('blob:')), true);
});

test('upload cannot be repeated or replaced while pending; API errors allow retry', async () => {
  await boot();
  let release;
  let posts = 0;
  await page.route('**/api/documents', async (route) => {
    if (route.request().method() !== 'POST') return route.fallback();
    posts++;
    await new Promise((resolve) => { release = resolve; });
    await route.fulfill({ status: 422, json: { detail: 'Ảnh không hợp lệ.' } });
  });
  await page.locator('#fileInput').setInputFiles(IMAGE);
  await selected();
  await page.locator('#submitBtn').click();
  await page.waitForFunction(() => document.getElementById('uploadCard').getAttribute('aria-busy') === 'true');
  await page.locator('#submitBtn').dispatchEvent('click');
  await drop([{ ...dropImage, name: 'other.png' }]);
  assert.equal(posts, 1);
  assert.match(await page.locator('#fileDetails').textContent(), /quyet-dinh.png/);
  release();
  await page.waitForFunction(() => document.getElementById('notice').textContent.includes('Ảnh không hợp lệ'));
  await selected();
  assert.equal(await page.locator('#changeBtn').isEnabled(), true);
});

test('successful OCR renders returned Article 1 and form without changing API payload', async () => {
  await boot();
  await page.locator('#fileInput').setInputFiles(IMAGE);
  await selected();
  const post = page.waitForRequest((request) => request.method() === 'POST');
  await page.locator('#submitBtn').click();
  assert.match((await post).headers()['content-type'], /multipart\/form-data/);
  await page.waitForFunction(() => document.getElementById('hoTen').value === 'Nguyễn Văn An');
  assert.equal(await page.locator('#articleText').textContent(), RECORD.article1_text);
  assert.equal(await page.locator('#dienThoai').inputValue(), '0901234567');
  assert.equal(await page.locator('#ngayDieuChuyen').inputValue(), '23/11/2026');
});

test('keyboard opens history and invalid dates are described; save sends the transfer fields', async () => {
  await boot();
  await page.getByRole('button', { name: 'Mở kết quả:' }).focus();
  await page.keyboard.press('Enter');
  await page.waitForFunction(() => !document.getElementById('hoTen').matches(':disabled'));
  assert.equal(await page.locator('#hoTen').isEnabled(), true);
  for (const date of ['31/02/2026', '2026-02-31']) {
    await page.locator('#ngayDieuChuyen').fill(date);
    await page.locator('#saveBtn').click();
    assert.equal(await page.locator('#ngayDieuChuyen').getAttribute('aria-invalid'), 'true');
    assert.equal(await page.locator('#dateError').isVisible(), true);
    assert.equal(await page.locator('#ngayDieuChuyen').evaluate((node) => node === document.activeElement), true);
  }
  await page.locator('#ngayDieuChuyen').fill('24/11/2026');
  const patch = page.waitForRequest((request) => request.method() === 'PATCH');
  await page.locator('#saveBtn').click();
  const body = (await patch).postDataJSON();
  assert.equal(body.ngay_dieu_chuyen, '2026-11-24');
  // Six exported fields + current role + email, plus the approve flag (no updated_at token in the fake).
  assert.equal(Object.keys(body).length, 9);
  assert.equal(body.chuc_vu_cu, '');
  assert.equal(body.email, '');
  assert.equal(body.verify, true);
  assert.equal(body.so_dien_thoai, '0901234567');
  await page.waitForFunction(() => document.getElementById('resultStatus').textContent === 'Đã xác nhận');
});

test('copy uses TSV in native command and older-browser fallback paths', async () => {
  for (const legacyCommands of [false, true]) {
    if (legacyCommands) await page.addInitScript(() => { delete window.CommandEvent; });
    await boot();
    await page.evaluate(() => {
      window.copies = [];
      Object.defineProperty(navigator, 'clipboard', { configurable: true, value: { writeText: async (text) => window.copies.push(text) } });
    });
    await openResult();
    await page.locator('#copyOneBtn').click();
    await transferTab();
    await page.locator('#copyAllBtn').click();
    await page.waitForFunction(() => window.copies.length === 2);
    const copies = await page.evaluate(() => window.copies);
    assert.equal(copies.length, 2);
    assert.equal(copies[0].split('\t').length, 9);
    assert.match(copies[0], /0901234567/);
    assert.match(copies[1], /^STT\tHỌ TÊN/);
  }
});

test('clipboard fallback restores focus and never reports success on failure', async () => {
  await boot();
  await openResult();
  await page.evaluate(() => {
    Object.defineProperty(navigator, 'clipboard', { configurable: true, value: undefined });
    document.execCommand = () => false;
  });
  await page.locator('#copyOneBtn').focus();
  await page.keyboard.press('Enter');
  await page.waitForFunction(() => document.getElementById('notice').textContent.includes('Không copy được'));
  assert.match(await page.locator('#notice').textContent(), /Không copy được/);
  assert.equal(await page.locator('#copyOneBtn').evaluate((node) => node === document.activeElement), true);
  assert.equal(await page.locator('.clipboard-fallback').count(), 0);
  await page.evaluate(() => { document.execCommand = () => true; });
  await page.keyboard.press('Enter');
  await page.waitForFunction(() => document.getElementById('notice').textContent.includes('Đã copy'));
  assert.match(await page.locator('#notice').textContent(), /Đã copy/);
});

test('eight editable transfer fields; TSV follows the 9-column Điều chuyển sheet', async () => {
  await boot();
  await openResult();
  assert.equal(await page.locator('#reviewForm input:visible, #reviewForm textarea:visible').count(), 8);
  // Current role and email are optional form fields (Article 1) and Excel columns 3 and 9.
  assert.equal(await page.locator('#chucVuCuLabel').textContent(), 'CHỨC VỤ HIỆN TẠI');
  assert.equal(await page.locator('#chucVuLabel').textContent(), 'CHỨC VỤ SAU ĐIỀU CHUYỂN');
  assert.equal(await page.locator('[name="email"]').isEnabled(), true);
  assert.equal(await page.locator('[name="email"]').evaluate((node) => node.required), false);
  assert.equal(await page.locator('#chucVuCu').evaluate((node) => node.required), false);
  await page.locator('#chucVuCu').fill('Kỹ sư');
  await page.locator('[name="email"]').fill('synthetic@example.invalid');
  await page.locator('#chucVu').fill('');
  await page.locator('#congTrinhCu').fill('');
  await page.locator('#congTrinhMoi').fill('Dự án\nkiểm thử\tX');
  await page.locator('#dienThoai').fill('0901234567');
  await page.evaluate(() => {
    window.copies = [];
    Object.defineProperty(navigator, 'clipboard', { configurable: true, value: { writeText: async (text) => window.copies.push(text) } });
  });
  await page.locator('#copyOneBtn').click();
  await page.waitForFunction(() => window.copies.length === 1);
  const copied = await page.evaluate(() => window.copies[0]);
  const cells = copied.split('\t');
  assert.equal(cells.length, 9);
  assert.equal(cells[2], 'Kỹ sư');
  assert.equal(cells[3], '');
  assert.equal(cells[4], '');
  assert.equal(cells[5], 'Dự án kiểm thử X');
  assert.equal(cells[6], '23/11/2026');
  assert.equal(cells[7], '0901234567');
  assert.equal(cells[8].trim(), 'synthetic@example.invalid');
});

test('new search supersedes an older slow response', async () => {
  await boot();
  let release;
  let slowStarted = false;
  await page.route('**/api/documents?**', async (route) => {
    const query = new URL(route.request().url()).searchParams.get('q');
    if (query === 'old') {
      slowStarted = true;
      await new Promise((resolve) => { release = resolve; });
      await route.fulfill({ json: { documents: [{ ...RECORD, ho_ten: 'Old result' }] } }).catch(() => {});
    } else if (query === 'new') {
      await route.fulfill({ json: { documents: [{ ...RECORD, ho_ten: 'New result' }] } });
    } else await route.fallback();
  });
  await page.locator('#search').fill('old');
  while (!slowStarted) await new Promise((resolve) => setTimeout(resolve, 20));
  await page.locator('#search').fill('new');
  await page.getByRole('button', { name: 'Mở kết quả: New result' }).waitFor();
  release();
  await page.waitForTimeout(100);
  assert.match(await page.locator('#historyBody').textContent(), /New result/);
  assert.doesNotMatch(await page.locator('#historyBody').textContent(), /Old result/);
});

test('1000-row history, accessible labels, reduced motion and 320px layout', async () => {
  await page.route('**/api/documents?**', (route) => route.fulfill({ json: { documents: Array.from({ length: 1000 }, (_, i) => ({ ...RECORD, id: String(i) })) } }));
  await boot();
  assert.equal(await page.locator('#historyBody tr').count(), 1000);
  assert.equal(await page.locator('main').count(), 1);
  assert.equal(await page.locator('th:not([scope="col"])').count(), 0);
  const unlabeled = await page.locator('input:not([hidden]), textarea').evaluateAll((nodes) => nodes.filter((node) => !node.labels.length && !node.getAttribute('aria-label')).length);
  assert.equal(unlabeled, 0);
  await page.emulateMedia({ reducedMotion: 'reduce' });
  await page.setViewportSize({ width: 320, height: 800 });
  assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true);
  await page.locator('#fileInput').setInputFiles({ ...IMAGE, name: 'quyet-dinh-'.repeat(30) + '.png' });
  await selected();
  assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true);
  await page.locator('#enlargeBtn').click();
  await page.keyboard.press('Escape');
  await page.emulateMedia({ forcedColors: 'active' });
  await page.locator('#changeBtn').focus();
  assert.notEqual(await page.locator('#changeBtn').evaluate((node) => getComputedStyle(node).outlineStyle), 'none');
});

async function lifecycleApi(initial = [RECORD]) {
  const records = initial.map((record) => ({ ...record, lifecycle_history: [] }));
  const calls = [];
  await page.route('**/api/**', async (route) => {
    const request = route.request();
    const url = new URL(request.url());
    const match = url.pathname.match(/^\/api\/documents\/([^/]+)(?:\/(revoke|restore))?$/);
    if (url.pathname === '/api/health') return route.fallback();
    if (match) {
      const record = records.find((item) => item.id === match[1]);
      if (request.method() === 'GET') return route.fulfill({ json: { document: record } });
      calls.push({ action: match[2], body: request.postDataJSON(), headers: request.headers() });
      const action = match[2];
      record.revoked_at = action === 'revoke' ? '2026-11-18T08:00:00+07:00' : null;
      record.revoked_reason = action === 'revoke' ? request.postDataJSON().reason : null;
      record.revoked_by = null;
      record.lifecycle_history.push({ action, reason: record.revoked_reason, actor_id: null, created_at: '2026-11-18T08:00:00+07:00' });
      return route.fulfill({ json: { document: record } });
    }
    if (url.pathname === '/api/documents' && request.method() === 'POST') {
      return route.fulfill({ json: { duplicate: true, document: records[0] } });
    }
    if (url.pathname === '/api/documents') {
      const state = url.searchParams.get('state') || 'active';
      const documents = records.filter((record) => state === 'all' || Boolean(record.revoked_at) === (state === 'revoked'));
      return route.fulfill({ json: { documents, active_count: records.filter((record) => !record.revoked_at).length, total: documents.length } });
    }
    return route.fallback();
  });
  return calls;
}

const REVOKED_RECORD = {...RECORD, revoked_at: '2026-11-28T02:00:00Z', revoked_reason: 'Giả lập'};

async function permanentDeleteApi({allowed = true, documents = [REVOKED_RECORD], status = 200, delayed = false, batchLimit} = {}) {
  const rows = [...documents];
  const requests = [], searches = [];
  let release;
  const gate = new Promise(resolve => { release = resolve; });
  await page.route('**/api/documents**', async route => {
    const request = route.request();
    const url = new URL(request.url());
    const target = url.pathname.match(/^\/api\/documents\/([^/]+)\/permanent$/);
    if (target && request.method() === 'DELETE') {
      requests.push({id: target[1], body: request.postDataJSON(), headers: request.headers()});
      if (delayed) await gate;
      if (status >= 400) return route.fulfill({status, json: {detail: 'Trạng thái thu hồi đã thay đổi.'}});
      const index = rows.findIndex(row => row.id === target[1]);
      if (index !== -1) rows.splice(index, 1);
      return route.fulfill({status, json: {document_id: target[1], cleanup_status: status === 202 ? 'PENDING' : 'DELETED'}});
    }
    if (url.pathname !== '/api/documents') return route.fallback();
    // The background review-queue request is not a history-table search.
    if (url.searchParams.get('review') === 'true') return route.fulfill({json: {documents: [], total: 0, active_count: 0}});
    const state = url.searchParams.get('state') || 'active';
    const q = url.searchParams.get('q') || '';
    const offset = Number(url.searchParams.get('offset') || 0);
    searches.push({state, q, offset});
    const filtered = rows.filter(row => (state === 'all' || Boolean(row.revoked_at) === (state === 'revoked')) && row.ho_ten.includes(q));
    return route.fulfill({json: {documents: filtered.slice(offset, offset + 50), total: filtered.length,
      active_count: rows.filter(row => !row.revoked_at).length, permissions: {permanent_delete: allowed, permanent_delete_batch_limit: batchLimit}}});
  });
  return {requests, searches, release};
}

async function openDelete() {
  await page.locator('.row-menu summary').first().click();
  await page.getByRole('button', {name: 'Xóa hẳn', exact: true}).click();
  await page.getByRole('dialog', {name: 'Xóa vĩnh viễn hồ sơ này?'}).waitFor();
}

async function bulkDeleteApi(documents, status = 202, delayed = false) {
  await permanentDeleteApi({documents, batchLimit: 100});
  const previews = [], commits = [];
  const batchId = '11b5a368-11ce-4fba-84f7-900b3dca2ca1';
  let release, selected = [];
  const gate = new Promise(resolve => { release = resolve; });
  await page.route('**/api/permanent-deletions/batches/**', async route => {
    const request = route.request();
    const body = request.postDataJSON();
    if (request.url().endsWith('/preview')) {
      previews.push(body);
      selected = documents.filter(row => row.revoked_at && (body.match ? row.ho_ten.includes(body.match.q) :
        body.items.some(item => item.id === row.id && item.revoked_at === row.revoked_at)));
      return route.fulfill({json:{batch_id:batchId, count:selected.length, estimated_images:selected.length,
        sample:selected.slice(0,8).map(row => ({id:row.id, name:row.ho_ten})), document_ids:selected.map(row => row.id)}});
    }
    commits.push(body);
    if (delayed) await gate;
    if (status === 409) return route.fulfill({status, json:{detail:'Phạm vi thu hồi đã thay đổi.'}});
    await permanentDeleteApi({documents:documents.filter(row => !selected.includes(row)), batchLimit:100});
    return route.fulfill({status, json:{batch_id:batchId, deleted:selected.length, failed:0, pending:1,
      results:selected.map(row => ({document_id:row.id, cleanup_status:'PENDING'}))}});
  });
  return {previews, commits, release};
}

const batchRows = count => Array.from({length: count}, (_, index) => ({...REVOKED_RECORD,
  id:'03b6fdae-2091-46c7-99af-'+String(index+1).padStart(12,'0'), ho_ten:`Giả lập ${index}`}));

test('bulk select uses indeterminate page checkbox and resets when page, search or filter changes', async () => {
  const rows = batchRows(51);
  const fake = await bulkDeleteApi([...rows, {...RECORD, revoked_at:null, id:'03b6fdae-2091-46c7-99af-000000000053'}]);
  await boot();
  assert.equal(await page.locator('#selectRevokedPage').count(), 0);
  await validity('revoked');
  const all = page.getByRole('checkbox', {name:'Chọn tất cả trên trang'});
  await all.waitFor();
  const one = page.locator('[data-select-revoked]').first();
  await one.check();
  assert.equal(await all.evaluate(node => node.indeterminate), true);
  assert.match(await page.locator('#bulkSelectionScope').textContent(), /Đã chọn 1/);
  await all.check();
  assert.equal(await page.locator('[data-select-revoked]:checked').count(), 50);
  await all.uncheck();
  assert.equal(await page.locator('[data-select-revoked]:checked').count(), 0);
  await all.check();
  await page.locator('#nextPage').click();
  await page.waitForFunction(() => document.getElementById('pageInfo').textContent.startsWith('Trang 2'));
  assert.equal(await page.locator('[data-select-revoked]:checked').count(), 0);
  await one.check();
  await page.locator('#search').fill('Giả lập 50');
  assert.equal(await page.locator('[data-select-revoked]:checked').count(), 0);
  await page.waitForFunction(() => document.getElementById('pageInfo').textContent.includes('1 hồ sơ'));
  await one.check();
  await validity('active');
  await page.waitForFunction(() => !document.getElementById('selectRevokedPage'));
  assert.equal(fake.previews.length, 0);
  assert.equal(fake.commits.length, 0);
});

test('bulk cross-page selection freezes server preview and confirms one request on mobile', async () => {
  const fake = await bulkDeleteApi(batchRows(51), 202, true);
  await page.setViewportSize({width:390,height:844});
  await boot();
  await validity('revoked');
  await page.getByRole('button', {name:'Chọn tất cả 51 hồ sơ khớp bộ lọc'}).click();
  await page.getByText('Đã chọn 51 hồ sơ khớp bộ lọc.').waitFor();
  assert.equal(fake.commits.length, 0);
  await page.getByRole('button', {name:'Xóa hẳn 51 hồ sơ đã chọn'}).click();
  await page.getByRole('dialog', {name:'Xóa vĩnh viễn 51 hồ sơ?'}).waitFor();
  assert.match(await page.locator('#permanentDeleteRecord').textContent(), /Dự kiến dọn 51 ảnh/);
  assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
  await page.locator('#permanentDeletePhrase').fill('XÓA');
  assert(await page.locator('#confirmPermanentDelete').isDisabled());
  await page.locator('#permanentDeletePhrase').fill('XÓA VĨNH VIỄN');
  await page.locator('#confirmPermanentDelete').click();
  try {
    assert(await page.locator('#confirmPermanentDelete').isDisabled());
    await page.locator('#permanentDeleteForm').evaluate(form => form.dispatchEvent(new Event('submit', {cancelable:true})));
  } finally { fake.release(); }
  await page.waitForFunction(() => document.getElementById('bulkDeleteResult').textContent.includes('Chờ dọn 1 ảnh'));
  await page.waitForFunction(() => document.getElementById('pageInfo').textContent.includes('0 hồ sơ'));
  assert.deepEqual(fake.previews, [{match:{q:'', document_type:null}}]);
  assert.deepEqual(fake.commits, [{confirmation:'XÓA VĨNH VIỄN'}]);
  assert.equal(await page.locator('#stateFilter').inputValue(), 'revoked');
});

test('bulk explicit UUID preview and stale commit clears selection without hiding remaining records', async () => {
  const rows = batchRows(3);
  const fake = await bulkDeleteApi(rows, 409);
  await boot();
  await validity('revoked');
  const checks = page.locator('[data-select-revoked]');
  await checks.nth(0).check();
  await checks.nth(2).check();
  await page.getByRole('button', {name:'Xóa hẳn 2 hồ sơ đã chọn'}).click();
  await page.getByRole('dialog', {name:'Xóa vĩnh viễn 2 hồ sơ?'}).waitFor();
  assert.deepEqual(fake.previews,[{items:[rows[0],rows[2]].map(({id,revoked_at})=>({id,revoked_at}))}]);
  await page.locator('#permanentDeletePhrase').fill('XÓA VĨNH VIỄN');
  await page.locator('#confirmPermanentDelete').click();
  await page.waitForFunction(() => document.getElementById('bulkDeleteResult').textContent.includes('Không xóa 2'));
  assert.equal(await page.locator('tr[data-index]').count(), 3);
  assert.equal(await page.locator('[data-select-revoked]:checked').count(), 0);
});

test('permanent delete is offered without login in revoked filter, never for active rows', async () => {
  const active = {...RECORD, id: '03b6fdae-2091-46c7-99af-000000000002'};
  await permanentDeleteApi({documents:[REVOKED_RECORD, active]});
  await boot();
  assert.equal(await page.locator('[data-permanent-delete]').count(), 0);
  await validity('all');
  await page.locator('tr[data-index="1"]').waitFor();
  assert.equal(await page.locator('[data-permanent-delete]').count(), 0);
  await validity('revoked');
  await page.locator('[data-permanent-delete]').waitFor({state:'attached'});
  assert.equal(await page.locator('[data-permanent-delete]').count(), 1);
  await permanentDeleteApi({allowed:false, documents:[REVOKED_RECORD]});
  await page.locator('#refreshBtn').click();
  await page.waitForFunction(() => document.getElementById('historyTable').getAttribute('aria-busy') === 'false');
  assert.equal(await page.locator('[data-permanent-delete]').count(), 0);
});

test('permanent delete requires typed confirmation, blocks repeat submit and updates pagination without losing filters', async () => {
  const documents = Array.from({length:51}, (_, index) => ({...REVOKED_RECORD,
    id:'03b6fdae-2091-46c7-99af-'+String(index+1).padStart(12,'0'), ho_ten:'Nguyễn Giả Lập '+index}));
  const fake = await permanentDeleteApi({documents, delayed:true});
  await boot();
  await validity('revoked');
  await page.locator('#search').fill('Giả Lập');
  await page.waitForFunction(() => document.getElementById('pageInfo').textContent.includes('51 hồ sơ'));
  await page.locator('#nextPage').click();
  await page.waitForFunction(() => document.getElementById('pageInfo').textContent.startsWith('Trang 2'));
  await openDelete();
  assert.equal(await page.locator('#cancelPermanentDelete').evaluate(node => node === document.activeElement), true);
  assert.match(await page.locator('#permanentDeleteRecord').textContent(), /Giả Lập 50.*Đã thu hồi/);
  assert(await page.locator('#confirmPermanentDelete').isDisabled());
  await page.locator('#permanentDeletePhrase').fill('Xóa');
  assert(await page.locator('#confirmPermanentDelete').isDisabled());
  await page.locator('#cancelPermanentDelete').click();
  assert.equal(fake.requests.length, 0);
  await page.getByRole('button', {name:'Xóa hẳn',exact:true}).click();
  await page.locator('#permanentDeletePhrase').fill('XÓA VĨNH VIỄN');
  await page.locator('#confirmPermanentDelete').click();
  try {
    await page.locator('#confirmPermanentDelete').waitFor();
    assert(await page.locator('#confirmPermanentDelete').isDisabled());
    assert.match(await page.locator('#confirmPermanentDelete').textContent(), /Đang xóa/);
    await page.locator('#permanentDeleteForm').evaluate(form => form.dispatchEvent(new Event('submit', {cancelable:true})));
    await page.keyboard.press('Escape');
    assert(await page.locator('#permanentDeleteDialog').isVisible());
  } finally {
    fake.release();
  }
  await page.waitForFunction(() => document.getElementById('pageInfo').textContent.includes('Trang 1 · 50 hồ sơ'));
  assert.equal(fake.requests.length, 1);
  assert.deepEqual(fake.requests[0].body, {confirmation:'XÓA VĨNH VIỄN', revoked_at:REVOKED_RECORD.revoked_at});
  assert.equal(fake.requests[0].headers['x-ocr-action'], 'permanent-delete');
  assert.deepEqual(fake.searches.at(-1), {state:'revoked', q:'Giả Lập', offset:0});
});

test('permanent delete conflict keeps row, and pending image cleanup reports its receipt', async () => {
  await permanentDeleteApi({status:409});
  await boot();
  await validity('revoked');
  await page.locator('[data-permanent-delete]').waitFor({state:'attached'});
  await openDelete();
  await page.locator('#permanentDeletePhrase').fill('XÓA VĨNH VIỄN');
  await page.locator('#confirmPermanentDelete').click();
  await page.waitForFunction(() => document.getElementById('permanentDeleteError').textContent.includes('đã thay đổi'));
  assert.equal(await page.locator('tr[data-index]').count(), 1);
  assert(await page.locator('#permanentDeleteDialog').isVisible());
  await page.locator('#cancelPermanentDelete').click();
  await permanentDeleteApi({status:202});
  await page.locator('#refreshBtn').click();
  await page.waitForFunction(() => document.getElementById('historyTable').getAttribute('aria-busy') === 'false');
  await page.setViewportSize({width:390, height:844});
  await openDelete();
  assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
  await page.locator('#permanentDeletePhrase').fill('XÓA VĨNH VIỄN');
  await page.locator('#confirmPermanentDelete').click();
  await page.waitForFunction(() => document.getElementById('notice').textContent.includes('Dọn ảnh chưa hoàn tất'));
  assert.match(await page.locator('#notice').textContent(), new RegExp(RECORD.id));
  await page.waitForFunction(() => document.querySelectorAll('tr[data-index]').length === 0);
});

test('revoke dialog requires reason; Cancel/Escape never send a request and restore focus', async () => {
  const calls = await lifecycleApi();
  await boot();
  const rowButton = page.locator('#historyBody [data-lifecycle="revoke"]');
  await rowAction('revoke');
  assert.equal(await page.locator('#lifecycleDialog').evaluate((node) => node.open), true);
  assert.equal(await page.locator('#cancelLifecycleBtn').evaluate((node) => node === document.activeElement), true);
  await page.locator('#confirmLifecycleBtn').click();
  assert.equal(calls.length, 0);
  await page.locator('#revokeReason').fill('   ');
  await page.locator('#confirmLifecycleBtn').click();
  assert.match(await page.locator('#lifecycleError').textContent(), /nhập lý do/);
  assert.equal(calls.length, 0);
  await page.locator('#cancelLifecycleBtn').click();
  assert.equal(await page.locator('#lifecycleDialog').evaluate((node) => node.open), false);
  assert.equal(await rowButton.evaluate((node) => node === document.activeElement), true);
  await rowButton.click();
  await page.keyboard.press('Escape');
  assert.equal(calls.length, 0);
});

test('revoke from detail hides default history, locks six fields and keeps original accessible', async () => {
  const calls = await lifecycleApi();
  await boot();
  await openResult();
  await page.locator('#revokeBtn').click();
  await page.locator('#revokeReason').fill('Lý do <img src=x onerror=alert(1)>');
  await page.locator('#confirmLifecycleBtn').click();
  await page.waitForFunction(() => document.getElementById('resultStatus').textContent === 'Đã thu hồi' && document.getElementById('historyState').textContent.startsWith('Đã tải 0'));
  assert.equal(calls.length, 1);
  assert.deepEqual(Object.keys(calls[0].body), ['reason']);
  assert.equal(calls[0].headers['x-ocr-action'], 'confirm');
  assert.equal(await page.locator('#hoTen').isDisabled(), true);
  assert.equal(await page.locator('#saveBtn').isDisabled(), true);
  assert.equal(await page.locator('#copyOneBtn').isDisabled(), true);
  assert.equal(await page.locator('#copyAllBtn').isDisabled(), true);
  assert.equal(await page.locator('#restoreBtn').isVisible(), true);
  assert.equal(await page.locator('#documentImageLink').getAttribute('href'), `/api/documents/${RECORD.id}/image`);
  assert.equal(await page.locator('#lifecycleInfo img').count(), 0);
  assert.match(await page.locator('#lifecycleInfo').textContent(), /<img/);
  assert.equal(await page.locator('#resultTitle').evaluate((node) => node === document.activeElement), true);
});

test('revoked/all filters label status, restore requires confirmation and preserves audit display', async () => {
  const calls = await lifecycleApi([{ ...RECORD, revoked_at: '2026-11-18T01:00:00Z', revoked_reason: 'Test' }]);
  await boot();
  assert.equal(await page.locator('#historyBody [data-lifecycle]').count(), 0);
  await validity('revoked');
  await page.locator('#historyBody [data-lifecycle="restore"]').waitFor({state:'attached'});
  assert.match(await page.locator('#historyBody').textContent(), /Đã thu hồi/);
  await rowAction('restore');
  assert.equal(await page.locator('#reasonLabel').isHidden(), true);
  await page.locator('#cancelLifecycleBtn').click();
  assert.equal(calls.length, 0);
  await page.locator('#historyBody [data-lifecycle="restore"]').click();
  await page.locator('#confirmLifecycleBtn').click();
  await page.waitForFunction(() => document.getElementById('notice').textContent.includes('Đã khôi phục'));
  assert.deepEqual(calls[0].body, {});
  await page.waitForFunction(() => !document.getElementById('saveBtn').disabled);
  assert.equal(await page.locator('#hoTen').isEnabled(), true);
  await validity('all');
  await page.locator('#historyBody [data-lifecycle="revoke"]').waitFor({state:'attached'});
  await openResult();
  assert.match(await page.locator('#lifecycleEvents').textContent(), /Khôi phục/);
});

test('all-filter Copy uses the nine transfer columns and excludes revoked rows from count and TSV', async () => {
  await lifecycleApi([RECORD, { ...RECORD, id: '03b6fdae-2091-46c7-99af-000000000002', ho_ten: 'Bản đã thu hồi', revoked_at: '2026-11-18T01:00:00Z', revoked_reason: 'Test' }]);
  await boot();
  await validity('all');
  await page.waitForFunction(() => document.querySelectorAll('#historyBody tr[data-index]').length === 2);
  await transferTab();
  await page.evaluate(() => {
    window.copies = [];
    Object.defineProperty(navigator, 'clipboard', { configurable: true, value: { writeText: async (text) => window.copies.push(text) } });
  });
  await page.locator('#copyAllBtn').click();
  await page.waitForFunction(() => window.copies.length === 1);
  const text = await page.evaluate(() => window.copies[0]);
  assert.equal(text.split('\r\n').length, 2);
  assert.equal(text.split('\r\n')[1].split('\t').length, 9);
  assert.match(text, /0901234567/);
  assert.match(text.split('\r\n')[0], /\tEMAIL$/);
  assert.doesNotMatch(text, /Bản đã thu hồi/);
  assert.match(await page.locator('#count').textContent(), /1 đang có hiệu lực · 2 khớp/);
});

test('duplicate upload of revoked original warns without restoring or unlocking', async () => {
  const calls = await lifecycleApi([{ ...RECORD, revoked_at: '2026-11-18T01:00:00Z', revoked_reason: 'Test' }]);
  await boot();
  await page.locator('#fileInput').setInputFiles(IMAGE);
  await selected();
  await page.locator('#submitBtn').click();
  await page.waitForFunction(() => document.getElementById('notice').textContent.includes('OCR không chạy lại'));
  assert.equal(calls.length, 0);
  assert.equal(await page.locator('#hoTen').isDisabled(), true);
  assert.equal(await page.locator('#restoreBtn').isVisible(), true);
});

test('revoke failure keeps reason/dialog and allows retry without claiming success', async () => {
  await lifecycleApi();
  await boot();
  await page.route('**/revoke', (route) => route.fulfill({ status: 403, json: { detail: 'Yêu cầu không được chấp nhận.' } }));
  await rowAction('revoke');
  await page.locator('#revokeReason').fill('Giữ lý do này');
  await page.locator('#confirmLifecycleBtn').click();
  await page.waitForFunction(() => document.getElementById('lifecycleError').textContent !== '');
  assert.equal(await page.locator('#lifecycleDialog').evaluate((node) => node.open), true);
  assert.equal(await page.locator('#revokeReason').inputValue(), 'Giữ lý do này');
  await page.waitForFunction(() => !document.getElementById('confirmLifecycleBtn').disabled);
  assert.match(await page.locator('#notice').textContent(), /không được chấp nhận/);
});

test('copy rechecks server state when another client revoked a previously active row', async () => {
  await lifecycleApi();
  await boot();
  await openResult();
  await page.evaluate(() => {
    window.copies = [];
    Object.defineProperty(navigator, 'clipboard', { configurable: true, value: { writeText: async (text) => window.copies.push(text) } });
  });
  await page.route(`**/api/documents/${RECORD.id}`, (route) => route.fulfill({ json: { document: { ...RECORD, revoked_at: '2026-11-18T01:00:00Z', revoked_reason: 'Test' } } }));
  await page.locator('#copyOneBtn').click();
  await page.waitForFunction(() => document.getElementById('notice').textContent.includes('Không copy sang Excel'));
  assert.deepEqual(await page.evaluate(() => window.copies), []);
  assert.equal(await page.locator('#hoTen').isDisabled(), true);
});

test('pending revoke submits once, remains safe if dismissed, and supports a narrow viewport', async () => {
  await lifecycleApi();
  await boot();
  let release, posts = 0;
  await page.route('**/revoke', async (route) => {
    posts++;
    await new Promise((resolve) => { release = resolve; });
    await route.fulfill({ json: { document: { ...RECORD, revoked_at: '2026-11-18T01:00:00Z', revoked_reason: 'Test' } } });
  });
  await page.setViewportSize({ width: 320, height: 640 });
  await rowAction('revoke');
  assert.equal(await page.locator('#lifecycleDialog').evaluate((node) => node.getBoundingClientRect().width <= innerWidth), true);
  await page.locator('#revokeReason').fill('Test');
  await page.locator('#confirmLifecycleBtn').click();
  await page.waitForFunction(() => document.getElementById('lifecycleForm').getAttribute('aria-busy') === 'true');
  await page.locator('#confirmLifecycleBtn').dispatchEvent('click');
  assert.equal(posts, 1);
  await page.keyboard.press('Escape');
  while (!release) await new Promise((resolve) => setTimeout(resolve, 10));
  release();
  await page.waitForFunction(() => document.getElementById('resultStatus').textContent === 'Đã thu hồi');
  assert.equal(posts, 1);
});

test('save conflict reloads a record revoked by another client and locks editing', async () => {
  await lifecycleApi();
  await boot();
  await openResult();
  await page.route(`**/api/documents/${RECORD.id}`, (route) => route.fulfill(route.request().method() === 'PATCH'
    ? { status: 409, json: { detail: 'Quyết định đã thu hồi.' } }
    : { json: { document: { ...RECORD, revoked_at: '2026-11-18T01:00:00Z', revoked_reason: 'Test' } } }));
  await page.locator('#saveBtn').click();
  await page.waitForFunction(() => document.getElementById('resultStatus').textContent === 'Đã thu hồi');
  assert.equal(await page.locator('#saveBtn').isDisabled(), true);
  assert.equal(await page.locator('#hoTen').isDisabled(), true);
});

const EMPLOYEE = {cap_bac:'4A',grade_status:'CONFIRMED',grade_source:'MANUAL',id:'03b6fdae-2091-46c7-99af-000000000003', document_type:'NEW_EMPLOYEE', classification_status:'CONFIRMED', status:'SUCCESS', ho_ten:'Nhân Viên Giả Lập',chuc_vu:'Kỹ sư QA - QC',ngay_gia_nhap:'2026-11-20',raw_text:'Họ tên: Nhân Viên Giả Lập\nChức vụ: Kỹ sư QA - QC\nNgày gia nhập: 2026-11-20',warnings:[]};
test('grade suggestion updates on title edit, requires explicit confirmation and keeps manual override',async()=>{
  const calls=await typedApi([{...EMPLOYEE,chuc_vu:'Chỉ huy trưởng',cap_bac:'2D',grade_status:'SUGGESTED',grade_source:'TITLE_MAPPING',status:'REVIEW',grade_suggestion:{cap_bac:'2D'}}]);
  await boot();await openResult();
  assert.match(await page.locator('#gradeState').textContent(),/cần xác nhận/);
  assert.equal(await page.locator('#copyOneBtn').isDisabled(),true);
  assert.equal(await page.locator('#capBac option').count(),11);
  await page.locator('#chucVu').fill('Chuyên viên chính QS');
  await page.waitForFunction(()=>document.getElementById('capBac').value==='3B');
  assert.match(await page.locator('#gradeState').textContent(),/Đề xuất/);
  await page.locator('#capBac').selectOption('6');
  await page.locator('#chucVu').fill('Chỉ huy trưởng');
  await page.waitForFunction(()=>document.getElementById('gradeHint').textContent.includes('Cấp 2D'));
  assert.equal(await page.locator('#capBac').inputValue(),'6');
  assert.match(await page.locator('#gradeState').textContent(),/MANUAL.*cần xác nhận lại/);
  await page.locator('#confirmGradeBtn').click();
  assert.match(await page.locator('#gradeState').textContent(),/CHƯA LƯU/);
  assert.equal(await page.locator('#saveBtn').textContent(),'Lưu & xác nhận');
  await page.locator('#saveBtn').click();
  await page.waitForFunction(()=>document.getElementById('notice').textContent.includes('Đã xác nhận đã duyệt'));
  assert.equal(calls[0].verify,true);
  assert.deepEqual(calls[0].grade,{cap_bac:'6',confirm:'manual'});
});

test('unknown grade allows draft save and never becomes exportable without confirmation',async()=>{
  const calls=await typedApi([{...EMPLOYEE,cap_bac:null,grade_status:'REVIEW',grade_source:null,status:'REVIEW'}]);
  await boot();await openResult();
  await page.locator('#chucVu').fill('Kỹ sư');
  await page.waitForFunction(()=>document.getElementById('gradeHint').textContent.includes('Chưa có quy tắc'));
  assert.equal(await page.locator('#capBac').inputValue(),'');
  await page.locator('#ngayDieuChuyen').fill('');
  // A draft edit is saved with "Lưu thay đổi", which never approves the record.
  assert.equal(await page.locator('#saveDraftBtn').isEnabled(),true);
  await page.locator('#saveDraftBtn').click();
  await page.waitForFunction(()=>document.getElementById('notice').textContent.includes('Đã lưu thay đổi'));
  assert.equal(calls[0].ngay_gia_nhap,'');assert(!calls[0].grade);assert.equal(calls[0].verify,false);
});

test('legacy record may preview a title suggestion without backfilling or confirming on read',async()=>{
  const calls=await typedApi([{...EMPLOYEE,cap_bac:null,grade_status:null,grade_source:null,chuc_vu:'Chỉ huy trưởng',grade_suggestion:{cap_bac:'2D',grade_status:'SUGGESTED'}}]);
  await boot();await openResult();
  assert.equal(await page.locator('#capBac').inputValue(),'2D');
  assert.match(await page.locator('#gradeState').textContent(),/Đề xuất.*cần xác nhận/);
  assert.equal(calls.length,0);assert(await page.locator('#copyOneBtn').isDisabled());
});

test('duplicate employee with OCR review offers grade 3A while keeping the prior draft and export lock', async () => {
  const review = {...EMPLOYEE, chuc_vu:'Chỉ huy phó cơ điện', status:'REVIEW', cap_bac:null, grade_status:'REVIEW',
    grade_source:null, grade_suggestion:{cap_bac:'3A',grade_status:'SUGGESTED',title_review_required:true},
    employee_information:{field_review:{chuc_vu:true}}};
  const calls = await typedApi([review]);
  await page.route('**/api/documents', route => route.request().method() === 'POST'
    ? route.fulfill({json:{duplicate:true,document:review}}) : route.fallback());
  await boot();
  await page.locator('#fileInput').setInputFiles(IMAGE);
  await selected();
  await page.locator('#submitBtn').click();
  await page.waitForFunction(() => document.getElementById('capBac').value === '3A');
  assert.match(await page.locator('#notice').textContent(),/Ảnh đã tồn tại.*OCR không chạy lại/);
  assert.match(await page.locator('#gradeState').textContent(),/Cấp 3A.*cần xác nhận/);
  assert.match(await page.locator('#gradeHint').textContent(),/đối chiếu với ảnh gốc/);
  assert.match(await page.locator('#fieldReviewInfo').textContent(),/Chức vụ/);
  assert(await page.locator('#copyOneBtn').isDisabled());
  assert.equal(calls.length, 0);
  await page.locator('[name="documentType"][value="NEW_EMPLOYEE"]').check();
  assert.equal(await page.locator('#historyBody .grade-badge').textContent(), 'Cấp 3A');
});

test('employee desktop tablet and mobile keep core and biography fields, grade beside title and eight history columns',async()=>{
  await typedApi();await boot();await page.locator('[name="documentType"][value="NEW_EMPLOYEE"]').check();
  await page.waitForFunction(()=>document.querySelectorAll('#historyHead th').length===14);await openResult();
  for(const [width,height] of [[1920,1080],[1366,768],[768,1024],[390,844]]){
    await page.setViewportSize({width,height});
    assert.equal(await page.locator('#reviewForm input:visible,#reviewForm textarea:visible,#reviewForm select:visible').count(),10);
    assert(await page.locator('#employeeImagePanel').isVisible());
    assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
  }
  const order=await page.locator('#reviewForm input:visible,#reviewForm textarea:visible,#reviewForm select:visible').evaluateAll(nodes=>nodes.map(n=>n.name));
  assert.deepEqual(order,['ho_ten','chuc_vu','cap_bac','ngay_sinh','chuyen_nganh','kinh_nghiem','so_dien_thoai','ngay_gia_nhap','cong_trinh_hien_tai','ngay_bat_dau_cong_tac']);
});
test('backend proposal auto-selects grade 5 and updates to 4A after correcting job title',async()=>{
  await typedApi([{...EMPLOYEE,chuc_vu:'Nhân viên QA - QC',cap_bac:'5',grade_status:'SUGGESTED',grade_source:'TITLE_MAPPING',status:'REVIEW'}]);
  await boot();await openResult();
  assert.equal(await page.locator('#capBac').inputValue(),'5');
  assert.match(await page.locator('#gradeState').textContent(),/tự động theo chức vụ/);
  await page.locator('#chucVu').fill('Chuyên viên QA - QC');
  await page.waitForFunction(()=>document.getElementById('capBac').value==='4A');
  assert(await page.locator('#copyOneBtn').isDisabled());
});
test('typed legacy employee under classification review still shows grade',async()=>{
  await typedApi([{...EMPLOYEE,classification_status:undefined,cap_bac:null,grade_status:null}]);
  await boot();
  await page.getByRole('button',{name:'Mở kết quả:'}).click();
  await page.locator('#capBac').waitFor();
  assert(await page.locator('#capBac').isVisible());
  assert.equal(await page.locator('#capBac').inputValue(),'');
  assert(await page.locator('#saveBtn').isDisabled());
});
test('confirmed mapped grade stays selected until the user adopts the updated suggestion',async()=>{
  const calls=await typedApi([{...EMPLOYEE,cap_bac:'5',grade_source:'TITLE_MAPPING',chuc_vu:'Nhân viên QA - QC'}]);
  await boot();await openResult();
  await page.locator('#chucVu').fill('Chuyên viên QA - QC');
  await page.locator('#useGradeSuggestionBtn').waitFor();
  assert.equal(await page.locator('#capBac').inputValue(),'5');
  await page.locator('#useGradeSuggestionBtn').click();
  assert.equal(await page.locator('#capBac').inputValue(),'4A');
  await page.locator('#confirmGradeBtn').click();
  await page.locator('#saveBtn').click();
  assert.deepEqual(calls[0].grade,{cap_bac:'4A',confirm:'suggestion'});
});
async function typedApi(records = [RECORD, EMPLOYEE]) {
  const calls = [];
  await page.route('**/api/**', (route) => {
    const req = route.request(), url = new URL(req.url());
    if (url.pathname === '/api/employee-grade/suggest') {
      const title=req.postDataJSON().chuc_vu;
      const grade={'Chỉ huy trưởng':'2D','Chuyên viên chính QS':'3B','Nhân viên QA - QC':'5','Chuyên viên QA - QC':'4A'}[title]||null;
      return route.fulfill({json:{cap_bac:grade,grade_status:grade?'SUGGESTED':'REVIEW',grade_source:grade?'TITLE_MAPPING':null}});
    }
    if (url.pathname === '/api/statistics') return route.fulfill({json:{total:records.length,transfer:records.filter(r=>r.document_type==='TRANSFER_DECISION').length,new_employee:records.filter(r=>r.document_type==='NEW_EMPLOYEE').length,revoked:records.filter(r=>r.revoked_at).length}});
    if (url.pathname === '/api/documents') {
      const type=url.searchParams.get('document_type'), state=url.searchParams.get('state');
      const filtered=records.filter(r=>(!type||type===r.document_type)&&(state==='all'||Boolean(r.revoked_at)===(state==='revoked')));
      return route.fulfill({json:{documents:filtered,total:filtered.length,active_count:filtered.filter(r=>!r.revoked_at).length}});
    }
    const id=url.pathname.match(/^\/api\/documents\/([^/]+)(?:\/classify)?$/)?.[1];
    if (id) {
      const record=records.find(r=>r.id===id);
      if (req.method()!=='GET') calls.push(req.postDataJSON());
      return route.fulfill({json:{document:{...record,...(req.method()==='PATCH'?req.postDataJSON():{}),status:req.method()==='PATCH'?'VERIFIED':record.status}}});
    }
    return route.fallback();
  });
  return calls;
}
test('new employee shows core and biography fields, copies the same 11 columns as Excel and ISO dates', async () => {
  const calls=await typedApi([RECORD,{...EMPLOYEE,ngay_sinh:'1992-06-06',ngay_bat_dau_cong_tac:'2026-11-23',so_dien_thoai:'0941 964 131'}]);
  await boot();
  await page.locator('[name="documentType"][value="NEW_EMPLOYEE"]').check();
  await page.waitForFunction(()=>document.querySelectorAll('#historyHead th').length===14);
  await openResult();
  // 3 core fields + grade + 6 optional biography fields (v0.6.6).
  assert.equal(await page.locator('#reviewForm input:visible, #reviewForm textarea:visible, #reviewForm select:visible').count(),10);
  assert.equal(await page.locator('#dienThoai').isDisabled(),false);
  assert.equal(await page.locator('#congTrinhCuLabel').textContent(),'CÔNG TÁC TẠI');
  await page.locator('#ngayDieuChuyen').fill('21/11/2026');
  await page.locator('#ngaySinh').fill('06/06/1992');
  await page.locator('#ngayBatDau').fill('23/11/2026');
  await page.locator('#dienThoai').fill('0941 964 131');
  await page.locator('#saveBtn').click();
  await page.waitForFunction(()=>document.getElementById('resultStatus').textContent==='Đã xác nhận');
  assert.deepEqual(Object.keys(calls[0]),['ho_ten','chuc_vu','ngay_gia_nhap','ngay_sinh','chuyen_nganh','kinh_nghiem','cong_trinh_hien_tai','ngay_bat_dau_cong_tac','so_dien_thoai','verify']);
  assert.equal(calls[0].ngay_gia_nhap,'2026-11-21');
  // Birth and work-start dates stay separate from the joining date.
  assert.equal(calls[0].ngay_sinh,'1992-06-06');
  assert.equal(calls[0].ngay_bat_dau_cong_tac,'2026-11-23');
  assert.equal(calls[0].so_dien_thoai,'0941 964 131');
  await page.evaluate(()=>{window.copies=[];Object.defineProperty(navigator,'clipboard',{configurable:true,value:{writeText:async text=>window.copies.push(text)}});});
  await page.locator('#copyAllBtn').click();
  await page.waitForFunction(()=>window.copies.length===1);
  const rows=(await page.evaluate(()=>window.copies[0])).split('\r\n').map(r=>r.split('\t'));
  assert.deepEqual(rows[0],['STT','HỌ TÊN','CHỨC VỤ','NGÀY GIA NHẬP','CẤP BẬC','NGÀY SINH','CHUYÊN NGÀNH','KINH NGHIỆM','CÔNG TÁC TẠI','NGÀY BẮT ĐẦU CÔNG TÁC','SỐ ĐIỆN THOẠI']);
  assert(rows.every(r=>r.length===11));
  // Same order as the Excel sheet: dates dd/mm/yyyy, phone kept as typed (leading zero).
  assert.deepEqual(rows[1].slice(3,11),['20/11/2026','Cấp 4A','06/06/1992','','','','23/11/2026','0941 964 131']);
});
test('type and validity filters stay independent; totals are real API values', async () => {
  await typedApi([RECORD,EMPLOYEE,{...EMPLOYEE,id:'03b6fdae-2091-46c7-99af-000000000004',revoked_at:'2026-11-21T00:00:00Z'}]);
  await boot();
  await page.locator('[name="documentType"][value="NEW_EMPLOYEE"]').check();
  await validity('revoked');
  await page.waitForFunction(()=>document.querySelectorAll('#historyBody tr[data-index]').length===1&&document.getElementById('filterSummary').textContent.includes('Đã thu hồi'));
  assert.equal(await page.locator('[name="documentType"][value="NEW_EMPLOYEE"]').isChecked(),true);
  assert.equal(await page.locator('#statTotal').textContent(),'3');
  assert.equal(await page.locator('#statEmployee').textContent(),'2');
  await page.locator('[name="documentType"][value="APPOINTMENT_DECISION"]').check();
  await page.getByText('Chưa có hồ sơ nào khớp bộ lọc.',{exact:true}).waitFor();
  assert.equal(await page.locator('[name="validity"][value="revoked"]').isChecked(),true);
});

const APPOINTMENT_RECORD = {id:'03b6fdae-2091-46c7-99af-000000000008', document_type:'APPOINTMENT_DECISION',
  classification_status:'CONFIRMED', status:'SUCCESS', ho_ten:'Nhân Sự Bổ Nhiệm',
  chuc_vu_cu:'Kỹ sư', chuc_vu_moi:'Trưởng nhóm', cap_bac:'3B', ngay_ky:'2026-11-21', ngay_hieu_luc:'2026-11-24',
  so_dien_thoai:'0901234567', article1_text:'Điều 1. Bổ nhiệm nhân sự thử nghiệm.', warnings:[]};

test('the appointment tab opens six fields, hides the signing date and copies eight columns with a fallback', async () => {
  const UNSIGNED = {...APPOINTMENT_RECORD, id:'03b6fdae-2091-46c7-99af-000000000010', ho_ten:'Nhân Sự Chưa Ký', ngay_ky:null, ngay_hieu_luc:'2026-11-28'};
  const calls = await typedApi([RECORD, APPOINTMENT_RECORD, UNSIGNED]);
  await boot();
  await page.locator('[name="documentType"][value="APPOINTMENT_DECISION"]').check();
  await page.getByRole('columnheader',{name:'CHỨC VỤ MỚI'}).waitFor();
  await page.getByRole('button', { name: 'Mở kết quả:' }).first().click();
  await page.waitForFunction(() => document.getElementById('hoTen').value === 'Nhân Sự Bổ Nhiệm' && !document.getElementById('saveBtn').disabled);
  assert.equal(await page.locator('#reviewForm input:visible, #reviewForm select:visible').count(), 6);
  assert.equal(await page.locator('#ngayKy').isVisible(), false);
  assert.equal(await page.locator('[name="so_quyet_dinh"]').count(),0);
  assert.equal(await page.locator('#capBac').inputValue(), '3B');
  assert.equal(await page.locator('#confirmGradeBtn').isVisible(), false);
  assert.equal(await page.locator('#ngayDieuChuyen').inputValue(), '24/11/2026');
  assert.match(await page.locator('#signingValue').textContent(), /Ngày ký OCR đã đọc: 21\/11\/2026/);
  await page.locator('#ngayDieuChuyen').fill('31/11/2026');
  await page.locator('#saveBtn').click();
  assert.equal(await page.locator('#ngayDieuChuyen').getAttribute('aria-invalid'), 'true');
  assert.deepEqual(calls, []);
  await page.locator('#ngayDieuChuyen').fill('25/11/2026');
  await page.locator('#saveBtn').click();
  await page.waitForFunction(() => document.getElementById('resultStatus').textContent === 'Đã xác nhận');
  // The signing date is never sent, so a value OCR read cannot be erased.
  assert.equal('ngay_ky' in calls[0], false);
  assert.deepEqual([calls[0].ngay_hieu_luc, calls[0].cap_bac], ['2026-11-25','3B']);
  await page.evaluate(() => { window.copies=[];Object.defineProperty(navigator,'clipboard',{configurable:true,value:{writeText:async text=>window.copies.push(text)}}); });
  await page.locator('#copyAllBtn').click();
  await page.waitForFunction(() => window.copies.length === 1);
  const rows = (await page.evaluate(() => window.copies[0])).split('\r\n').map(row => row.split('\t'));
  assert(rows.every(row => row.length === 8));
  assert.equal(rows[0][5], 'NGÀY KÝ');
  const signed = rows.find(row => row[1] === 'Nhân Sự Bổ Nhiệm'), unsigned = rows.find(row => row[1] === 'Nhân Sự Chưa Ký');
  assert.deepEqual([signed[5], signed[6], signed[7]], ['21/11/2026', '24/11/2026', '0901234567']);  // list rows come from the (unchanged) fake server
  assert.deepEqual([unsigned[5], unsigned[6]], ['28/11/2026', '28/11/2026']);
});

for (const source of ['picker','drop']) {
  test(`${source} batch isolates an error, serializes uploads and opens independent typed results`, async () => {
    await typedApi([RECORD, EMPLOYEE, APPOINTMENT_RECORD]);
    let active = 0, peak = 0;
    const received = [];
    await page.route('**/api/documents', async route => {
      if (route.request().method() !== 'POST') return route.fallback();
      const name = /filename="([^"]+)"/.exec(route.request().postData())[1];
      received.push(name);
      peak = Math.max(peak, ++active);
      try {
        await new Promise(resolve => setTimeout(resolve, 80));
        if (name === 'corrupt.png') return await route.fulfill({status:422,json:{detail:'Ảnh không hợp lệ'}});
        const record = {'appointment.png':APPOINTMENT_RECORD,'transfer.png':RECORD,'employee.png':EMPLOYEE}[name];
        return await route.fulfill({json:{duplicate:name === 'employee.png',document:record}});
      } finally { --active; }
    });
    const names = ['appointment.png','corrupt.png','transfer.png','employee.png'];
    await boot();
    if (source === 'picker') await page.locator('#fileInput').setInputFiles(names.map(name => ({...IMAGE,name})));
    else await drop(names.map(name => ({...dropImage,name})));
    await selected();
    await page.locator('#submitBtn').click();
    await page.locator('#uploadProgress').waitFor({state:'visible'});
    assert.equal(await page.locator('#ocrProgress').getAttribute('max'), '4');
    await page.getByText('Đã xử lý 4 tệp. Mở được 3 hồ sơ, 1 tệp lỗi.').waitFor();
    assert.deepEqual(received,names);
    assert.equal(peak,1);
    assert.match(await page.locator('#batchItems > li').nth(1).textContent(),/Ảnh không hợp lệ/);
    assert.match(await page.locator('#batchItems > li').nth(3).textContent(),/Ảnh đã tồn tại/);
    await page.getByRole('button',{name:'Mở hồ sơ employee.png'}).click();
    await page.getByRole('heading',{name:'Thông tin nhân viên mới'}).waitFor();
    await page.getByRole('button',{name:'Mở hồ sơ appointment.png'}).click();
    await page.getByRole('heading',{name:'Thông tin bổ nhiệm'}).waitFor();
    await page.setViewportSize({width:390,height:844});
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth),true);
  });
}
test('unknown draft requires explicit classification and blocks editing and copy', async () => {
  const unknown={...EMPLOYEE,document_type:'UNKNOWN',classification_status:'REVIEW',status:'REVIEW',ho_ten:null};
  const calls=await typedApi([unknown]);
  await boot();
  await page.locator('.row-open').click();
  await page.waitForFunction(()=>document.getElementById('documentTypeLabel').textContent==='Chưa xác định');
  assert.equal(await page.locator('#hoTen').isDisabled(),true);
  assert.equal(await page.locator('#copyOneBtn').isDisabled(),true);
  assert.equal(await page.locator('#classifyBtn').isEnabled(),true);
  await page.locator('#manualType').selectOption('NEW_EMPLOYEE');
  page.once('dialog',dialog=>dialog.dismiss());
  await page.locator('#classifyBtn').click();
  assert.deepEqual(calls,[]);
});
test('responsive dashboard screenshots use synthetic fixtures only, without page overflow', async () => {
  await typedApi([RECORD,EMPLOYEE,{...RECORD,id:'03b6fdae-2091-46c7-99af-000000000004',ho_ten:'Hồ Sơ Giả Lập Đã Thu Hồi',revoked_at:'2026-11-21T00:00:00Z'}]);
  await boot();
  await validity('all');
  const directory=path.join(ROOT,'.cache','workspace-screenshots-'+(process.env.BROWSER_CHANNEL||'chromium'));
  await fs.mkdir(directory,{recursive:true});
  for (const [width,height] of [[1920,1080],[1366,768],[768,1024],[390,844]]) {
    await page.setViewportSize({width,height});
    await page.evaluate(()=>window.scrollTo(0,0));
    assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true,`${width}px page does not overflow`);
    assert.equal(await page.locator('#historyHead th').count(),7);
    await page.screenshot({path:path.join(directory,`${width}x${height}.png`)});
  }
});
test('image viewer supports zoom, fit and Escape with keyboard focus restoration',async()=>{
  await boot();await page.locator('#fileInput').setInputFiles(IMAGE);await selected();
  await page.locator('#enlargeBtn').click();
  await page.locator('#zoomIn').click();assert.equal(await page.locator('#zoomValue').textContent(),'75%');
  await page.locator('#zoomFit').click();assert.equal(await page.locator('#zoomValue').textContent(),'Vừa khung');
  await page.keyboard.press('Escape');assert.equal(await page.locator('#enlargeBtn').evaluate(n=>n===document.activeElement),true);
});

test('workflow DOM and visual order are 01 upload, 02 classification, 03 results, 04 history',async()=>{
  await boot();
  assert.deepEqual(await page.locator('main > section[data-step]').evaluateAll(nodes=>nodes.map(n=>n.dataset.step)),['01','02','03','04']);
  assert.equal(await page.locator('main > section').first().getAttribute('id'),'uploadCard');
  assert.equal(await page.locator('main > section').last().getAttribute('id'),'historyCard');
  assert.equal(await page.locator('#historyTable').count(),1);
  for (const [width,height] of [[1920,1080],[1366,768],[768,1024],[390,844]]) {
    await page.setViewportSize({width,height});
    const bounds=await page.locator('main > section[data-step]').evaluateAll(nodes=>nodes.map(n=>({y:n.getBoundingClientRect().top+scrollY,order:getComputedStyle(n).order})));
    assert(bounds.every(b=>b.order==='0'),'DOM order is used without CSS order');
    assert(bounds.every((b,i)=>!i||b.y>bounds[i-1].y));
    if(width>=1366) assert(bounds[0].y<300,'Upload begins in first desktop viewport');
  }
});
test('selecting a new image clears old ID, fields, type, source and lifecycle state',async()=>{
  await boot();await openResult();
  assert.equal(await page.locator('#workspace').getAttribute('data-document-id'),RECORD.id);
  await page.locator('#fileInput').setInputFiles(IMAGE);await selected();
  assert.equal(await page.locator('#workspace').getAttribute('data-workflow-state'),'IMAGE_SELECTED');
  assert.equal(await page.locator('#workspace').getAttribute('data-document-id'),'');
  assert.equal(await page.locator('#workspace').getAttribute('data-document-type'),'UNKNOWN');
  assert.equal(await page.locator('#hoTen').inputValue(),'');
  assert.equal(await page.locator('#rawText').textContent(),'');
  assert.equal(await page.locator('#articleText').textContent(),'');
  assert.equal(await page.locator('#revokeBtn').isHidden(),true);
  assert.equal(await page.locator('#restoreBtn').isHidden(),true);
  assert.equal(await page.locator('#reviewForm').isHidden(),true);
  assert.equal(await page.locator('#resultContent').isHidden(),true);
});
test('UNKNOWN plus stale SUCCESS never shows success or a guessed transfer form',async()=>{
  await typedApi([{...RECORD,document_type:'UNKNOWN',classification_status:'REVIEW',extraction_status:'SUCCESS'}]);
  await boot();await page.locator('.row-open').click();
  await page.waitForFunction(()=>document.getElementById('workspace').dataset.workflowState==='CLASSIFICATION_REVIEW');
  assert.equal(await page.locator('#resultStatus').textContent(),'Chờ xác nhận loại');
  assert.equal(await page.locator('#resultStatus').getAttribute('class'),'status review');
  assert.equal(await page.locator('#reviewForm').isHidden(),true);
  assert.equal(await page.locator('#classifyForm').isVisible(),true);
  assert.equal(await page.locator('#hoTen').inputValue(),'');
});
test('legacy missing type requires review even if employee fields and SUCCESS are present',async()=>{
  await typedApi([{...EMPLOYEE,document_type:undefined}]);
  await boot();await page.locator('.row-open').click();
  await page.waitForFunction(()=>document.getElementById('workspace').dataset.workflowState==='CLASSIFICATION_REVIEW');
  assert.equal(await page.locator('#documentTypeLabel').textContent(),'Chưa xác định');
  assert.equal(await page.locator('#reviewForm').isHidden(),true);
  assert.equal(await page.locator('#copyOneBtn').isDisabled(),true);
});
test('upload renders nested employee data with core and biography fields and no manual confirmation',async()=>{
  await boot();
  const record={id:EMPLOYEE.id,document_type:'NEW_EMPLOYEE',classification_status:'CONFIRMED',status:'SUCCESS',extracted_data:{ho_ten:EMPLOYEE.ho_ten,chuc_vu:EMPLOYEE.chuc_vu,ngay_gia_nhap:EMPLOYEE.ngay_gia_nhap},warnings:[]};
  await page.route('**/api/documents',route=>route.request().method()==='POST'?route.fulfill({json:{duplicate:false,document:record}}):route.fallback());
  await page.locator('#fileInput').setInputFiles(IMAGE);await selected();
  assert.equal(await page.locator('#revokeBtn').isHidden(),true);
  await page.locator('#submitBtn').click();
  await page.waitForFunction(()=>document.getElementById('workspace').dataset.workflowState==='SAVED');
  assert.equal(await page.locator('#documentTypeLabel').textContent(),'Nhân viên mới');
  assert.equal(await page.locator('#classificationStatus').textContent(),'Đã xác định');
  assert.equal(await page.locator('#classifyForm').isHidden(),true);
  assert.equal(await page.locator('#reviewForm input:visible, #reviewForm textarea:visible, #reviewForm select:visible').count(),10);
  assert.equal(await page.locator('#hoTen').inputValue(),EMPLOYEE.ho_ten);
  assert.doesNotMatch(await page.locator('#resultCard').innerText(),/Nội dung Điều 1|CÔNG TRÌNH HIỆN TẠI|CÔNG TRÌNH ĐIỀU CHUYỂN|NGÀY ĐIỀU CHUYỂN/);
  await page.locator('#hoTen').fill('Tên Giả Lập Đã Chỉnh');
  assert.equal(await page.locator('#workspace').getAttribute('data-workflow-state'),'READY_TO_SAVE');
  assert.equal(await page.locator('#persistenceStatus').textContent(),'Có thay đổi chưa lưu');
});
test('manual confirmation dispatch response replaces UNKNOWN state and form',async()=>{
  await typedApi([{...EMPLOYEE,document_type:'UNKNOWN',classification_status:'REVIEW',status:'REVIEW'}]);
  await boot();await page.locator('.row-open').click();
  await page.locator('#classifyForm').waitFor({state:'visible'});
  await page.route('**/classify',route=>{
    assert.deepEqual(route.request().postDataJSON(),{document_type:'NEW_EMPLOYEE'});
    return route.fulfill({json:{document:EMPLOYEE}});
  });
  await page.locator('#manualType').selectOption('NEW_EMPLOYEE');
  page.once('dialog',dialog=>dialog.accept());await page.locator('#classifyBtn').click();
  await page.waitForFunction(()=>document.getElementById('workspace').dataset.documentType==='NEW_EMPLOYEE');
  assert.equal(await page.locator('#classifyForm').isHidden(),true);
  assert.equal(await page.locator('#hoTen').inputValue(),EMPLOYEE.ho_ten);
  assert.equal(await page.locator('#reviewForm input:visible, #reviewForm textarea:visible, #reviewForm select:visible').count(),10);
});
test('duplicate revoked employee restores persisted type without unlocking or reclassifying',async()=>{
  await boot();
  await page.route('**/api/documents',route=>route.request().method()==='POST'?route.fulfill({json:{duplicate:true,document:{...EMPLOYEE,revoked_at:'2026-11-21T00:00:00Z'}}}):route.fallback());
  await page.locator('#fileInput').setInputFiles(IMAGE);await selected();await page.locator('#submitBtn').click();
  await page.waitForFunction(()=>document.getElementById('resultStatus').textContent==='Đã thu hồi');
  assert.equal(await page.locator('#documentTypeLabel').textContent(),'Nhân viên mới');
  assert.equal(await page.locator('#classifyForm').isHidden(),true);
  assert.equal(await page.locator('#hoTen').isDisabled(),true);
  assert.equal(await page.locator('#restoreBtn').isVisible(),true);
});
test('CSS and JS return 200, computed controls are styled and no IDs are duplicated',async()=>{
  const assets=[];page.on('response',response=>{if(/\/static\/(app\.js|style\.css)/.test(response.url()))assets.push(response.status());});
  await boot();assert.deepEqual(assets.sort(),[200,200]);
  const audit=await page.evaluate(()=>({
    duplicated:[...document.querySelectorAll('[id]')].map(n=>n.id).filter((v,i,a)=>a.indexOf(v)!==i),
    button:getComputedStyle(document.getElementById('submitBtn')).backgroundColor,
    radius:getComputedStyle(document.getElementById('uploadCard')).borderRadius,
    radio:getComputedStyle(document.querySelector('[name="validity"]')).position,
  }));
  assert.deepEqual(audit.duplicated,[]);assert.equal(audit.button,'rgb(11, 119, 158)');assert.equal(audit.radius,'12px');assert.equal(audit.radio,'absolute');
});

test('out-of-order image decoding never restores an older selection or document',async()=>{
  await boot();await openResult();
  await page.evaluate(()=>{window.pendingDecodes=[];window.Image=class{set src(value){this.naturalWidth=20;this.naturalHeight=20;window.pendingDecodes.push(()=>this.onload());}};});
  await page.locator('#fileInput').setInputFiles({...IMAGE,name:'older.png'});
  await page.locator('#fileInput').setInputFiles({...IMAGE,name:'newer.png'});
  await page.waitForFunction(()=>window.pendingDecodes.length===2);
  await page.evaluate(()=>window.pendingDecodes[1]());await selected();
  await page.evaluate(()=>window.pendingDecodes[0]());
  assert.match(await page.locator('#fileDetails').textContent(),/^newer\.png/);
  assert.equal(await page.locator('#workspace').getAttribute('data-document-id'),'');
  assert.equal(await page.locator('#hoTen').inputValue(),'');
});

test('opening history clears an unrelated pending image instead of pairing it with saved fields',async()=>{
  await boot();await page.locator('#fileInput').setInputFiles(IMAGE);await selected();
  await openResult();
  assert.equal(await page.locator('#imagePreview').isHidden(),true);
  assert.equal(await page.locator('#submitBtn').isDisabled(),true);
  assert.equal(await page.locator('#workspace').getAttribute('data-document-id'),RECORD.id);
  assert.equal(await page.locator('#documentImageLink').getAttribute('href'),`/api/documents/${RECORD.id}/image`);
});

test('visual result snapshots show employee fields and classification review separately',async()=>{
  const directory=path.join(ROOT,'.cache','workflow-visual-after-'+(process.env.BROWSER_CHANNEL||'chromium'));
  await fs.mkdir(directory,{recursive:true});
  await page.emulateMedia({reducedMotion:'reduce'});
  await typedApi([EMPLOYEE]);await boot();await openResult();
  await page.evaluate(()=>{window.scrollTo(0,0);document.activeElement?.blur();});
  await page.screenshot({path:path.join(directory,'employee-result.png'),fullPage:true});
  await page.route(`**/api/documents/${EMPLOYEE.id}`,route=>route.fulfill({json:{document:{...EMPLOYEE,document_type:'UNKNOWN',classification_status:'REVIEW',status:'SUCCESS'}}}));
  await page.locator('.row-open').click();
  await page.locator('#classifyForm').waitFor({state:'visible'});
  await page.evaluate(()=>{window.scrollTo(0,0);document.activeElement?.blur();});
  await page.screenshot({path:path.join(directory,'classification-review.png'),fullPage:true});
});

test('verified legacy record with missing type is reviewed without offering forbidden reclassification',async()=>{
  await typedApi([{...EMPLOYEE,document_type:undefined,status:'VERIFIED'}]);
  await boot();await page.locator('.row-open').click();
  await page.waitForFunction(()=>document.getElementById('workspace').dataset.workflowState==='CLASSIFICATION_REVIEW');
  assert.equal(await page.locator('#classifyForm').isHidden(),true);
  assert.equal(await page.locator('#reviewForm').isHidden(),true);
  assert.match(await page.locator('#classificationInfo').textContent(),/đã xác minh nhưng thiếu loại hợp lệ/);
});

test('employee field review and information crop remain separate from classification and original',async()=>{
  const url=`/api/documents/${EMPLOYEE.id}/information-box`;
  await typedApi([{...EMPLOYEE,status:'REVIEW',information_box_url:url,employee_information:{field_review:{ho_ten:true,chuc_vu:false,ngay_gia_nhap:false}}}]);
  await page.route(`**${url}`,route=>route.fulfill({body:Buffer.from(PNG,'base64'),contentType:'image/png'}));
  await boot();await openResult();
  assert.match(await page.locator('#fieldReviewInfo').textContent(),/họ tên/i);
  assert.doesNotMatch(await page.locator('#fieldReviewInfo').textContent(),/chức vụ/);
  await page.locator('#infoBoxBtn').click();
  await page.waitForFunction(()=>document.getElementById('previewDialog').open);
  assert.match(await page.locator('#largePreview').getAttribute('src'),/^blob:/);
  await page.keyboard.press('Escape');
  assert.equal(await page.locator('#infoBoxBtn').evaluate(node=>node===document.activeElement),true);
  assert.match(await page.locator('#documentImageLink').getAttribute('href'),/\/image$/);
  await page.locator('#fileInput').setInputFiles(IMAGE);await selected();
  assert.equal(await page.locator('#infoBoxBtn').isHidden(),true);
  assert.equal(await page.locator('#fieldReviewInfo').isHidden(),true);
});

test('employee biography fields show stored values and flag uncertain ones for comparison',async()=>{
  const bio={ngay_sinh:'1987-02-20',chuyen_nganh:null,kinh_nghiem:null,cong_trinh_hien_tai:'Công trình giả lập - 2026',ngay_bat_dau_cong_tac:'2026-11-23',so_dien_thoai:'0900000000'};
  await typedApi([{...EMPLOYEE,ngay_gia_nhap:null,status:'REVIEW',...bio,employee_information:{field_review:{ho_ten:false,chuc_vu:false,ngay_gia_nhap:true,cong_trinh_hien_tai:true}}}]);
  await boot();await openResult();
  assert.equal(await page.locator('#ngaySinh').inputValue(),'20/02/1987');
  assert.equal(await page.locator('#ngayBatDau').inputValue(),'23/11/2026');
  // "từ ngày" is never shown as the joining date.
  assert.equal(await page.locator('#ngayDieuChuyen').inputValue(),'');
  assert.equal(await page.locator('#chuyenNganh').inputValue(),'');
  assert.equal(await page.locator('#dienThoai').inputValue(),'0900000000');
  assert.equal(await page.locator('#congTrinhCu').inputValue(),bio.cong_trinh_hien_tai);
  assert.match(await page.locator('#fieldReviewInfo').textContent(),/Công tác tại/);
  assert.equal(await page.locator('label[for="congTrinhCu"]').evaluate(n=>n.classList.contains('field-uncertain')),true);
  assert.equal(await page.locator('label[for="ngaySinh"]').evaluate(n=>n.classList.contains('field-uncertain')),false);
  await page.locator('#ngaySinh').fill('31/02/1987');
  await page.locator('#saveDraftBtn').click();
  assert.match(await page.locator('#dateError').textContent(),/Ngày sinh không hợp lệ/);
});

test('name mentions from the poster text are shown as a hint only, never filled in',async()=>{
  await typedApi([{...EMPLOYEE,ho_ten:null,status:'REVIEW',employee_information:{field_review:{ho_ten:true},name_mentions:['Giả Lập']}}]);
  await boot();
  await page.getByRole('button',{name:'Mở kết quả:'}).click();
  await page.waitForFunction(()=>document.getElementById('documentTypeLabel').textContent==='Nhân viên mới' && !document.getElementById('fieldReviewInfo').hidden);
  assert.equal(await page.locator('#hoTen').inputValue(),'');
  assert.match(await page.locator('#fieldReviewInfo').textContent(),/tên gọi: “Giả Lập” — chỉ là tên gọi/);
});
test('name mention hint stays hidden when the name needs no review',async()=>{
  await typedApi([{...EMPLOYEE,employee_information:{field_review:{ho_ten:false,chuc_vu:true},name_mentions:['Giả Lập']}}]);
  await boot();await openResult();
  assert.doesNotMatch(await page.locator('#fieldReviewInfo').textContent(),/tên gọi/);
});

test('reread preview: nothing preselected, only ticked fields are applied with the preview version',async()=>{
  const stamp='2026-12-12T05:00:00+00:00';
  const record={...EMPLOYEE,status:'REVIEW',updated_at:stamp,ngay_sinh:null,kinh_nghiem:null,supplements:{pending:{},applied:{}}};
  await typedApi([record]);
  const sent=[];
  await page.route('**/reread-preview',route=>{sent.push(['preview',route.request().headers()['x-ocr-action']]);return route.fulfill({json:{
    based_on_updated_at:stamp,mode:'direct',protected_fields:['ho_ten','chuc_vu','cap_bac'],no_evidence:[{field:'chuyen_nganh',label:'Chuyên ngành'}],
    proposals:[{field:'ngay_sinh',label:'Ngày sinh',proposed:'1990-01-02',confidence:'FORMAT'},{field:'kinh_nghiem',label:'Kinh nghiệm',proposed:'8 năm 6 tháng',confidence:'REVIEW'}]}});});
  await page.route('**/supplements',route=>{const body=route.request().postDataJSON();sent.push(['apply',body]);
    return route.fulfill({json:{mode:'direct',document:{...record,updated_at:'2026-12-12T05:01:00+00:00',ngay_sinh:'1990-01-02',
      supplements:{pending:{},applied:{ngay_sinh:{value:'1990-01-02',confidence:'FORMAT'}}}}}});});
  await boot();await openResult();
  await page.locator('#rereadBtn').click();
  await page.waitForFunction(()=>document.querySelectorAll('#rereadBody tr').length===2);
  assert.equal(await page.locator('#rereadBody input:checked').count(),0);
  assert.equal(await page.locator('#applyReread').isDisabled(),true);
  assert.match(await page.locator('#rereadAbsent').textContent(),/Chuyên ngành/);
  assert.match(await page.locator('#rereadBody').textContent(),/02\/01\/1990.*Theo nhãn, đúng định dạng/s);
  await page.locator('#rereadBody input[value="ngay_sinh"]').check();
  await page.locator('#applyReread').click();
  await page.waitForFunction(()=>!document.getElementById('rereadDialog').open);
  const apply=sent.find(s=>s[0]==='apply')[1];
  assert.deepEqual(apply,{expected_updated_at:stamp,apply:{ngay_sinh:'1990-01-02'},meta:{ngay_sinh:{confidence:'FORMAT'}}});
  assert.equal(sent[0][1],'confirm');
  assert.equal(await page.locator('#ngaySinh').inputValue(),'02/01/1990');
  assert.equal(await page.locator('label[for="ngaySinh"]').evaluate(n=>n.classList.contains('field-uncertain')),true);
});
test('reread apply conflict keeps the proposal table for comparison and asks for a new preview',async()=>{
  const record={...EMPLOYEE,status:'REVIEW',updated_at:'2026-12-12T05:00:00+00:00',kinh_nghiem:null,supplements:{pending:{},applied:{}}};
  await typedApi([record]);
  await page.route('**/reread-preview',route=>route.fulfill({json:{based_on_updated_at:record.updated_at,mode:'direct',no_evidence:[],
    proposals:[{field:'kinh_nghiem',label:'Kinh nghiệm',proposed:'3 năm',confidence:'HIGH'}]}}));
  await page.route('**/supplements',route=>route.fulfill({status:409,json:{detail:'Hồ sơ đã thay đổi sau khi đọc lại. Đề xuất không còn hợp lệ — hãy đọc lại.'}}));
  await boot();await openResult();
  await page.locator('#rereadBtn').click();
  await page.locator('#rereadBody input[value="kinh_nghiem"]').check();
  await page.locator('#applyReread').click();
  await page.locator('#rereadError').getByText('không còn hợp lệ',{exact:false}).waitFor();
  assert.equal(await page.locator('#rereadDialog').evaluate(n=>n.open),true);
  assert.equal(await page.locator('#rereadBody tr').count(),1);
  assert.equal(await page.locator('#applyReread').isDisabled(),true);
  assert.equal(await page.locator('#rereadAgain').isVisible(),true);
  await page.locator('#cancelReread').click();
  assert.equal(await page.locator('#kinhNghiem').inputValue(),'');
});
test('pending supplement of an approved record is shown apart, not in the field, until confirmed',async()=>{
  const record={...EMPLOYEE,status:'VERIFIED',updated_at:'2026-12-12T05:00:00+00:00',so_dien_thoai:null,
    supplements:{pending:{so_dien_thoai:{value:'0900000000',confidence:'FORMAT'}},applied:{}}};
  await typedApi([record]);
  const bodies=[];
  await page.route('**/supplements/review',route=>{bodies.push(route.request().postDataJSON());
    return route.fulfill({json:{document:{...record,updated_at:'2026-12-12T05:02:00+00:00',so_dien_thoai:'0900000000',supplements:{pending:{},applied:{}}}}});});
  await boot();
  await page.getByRole('button',{name:'Mở kết quả:'}).click();
  await page.waitForFunction(()=>!document.getElementById('supplementPanel').hidden);
  assert.equal(await page.locator('#supplementPanel').isVisible(),true);
  assert.match(await page.locator('#supplementPanel').textContent(),/Bổ sung sau duyệt — Chưa kiểm tra.*Số điện thoại:.*0900000000/s);
  assert.equal(await page.locator('#dienThoai').inputValue(),'');
  await page.locator('[data-supplement-confirm="so_dien_thoai"]').click();
  await page.waitForFunction(()=>document.getElementById('supplementPanel').hidden);
  assert.deepEqual(bodies[0],{expected_updated_at:record.updated_at,confirm:['so_dien_thoai'],discard:[]});
  assert.equal(await page.locator('#dienThoai').inputValue(),'0900000000');
});
test('reread is blocked while the form has unsaved edits',async()=>{
  await typedApi([{...EMPLOYEE,status:'REVIEW',updated_at:'2026-12-12T05:00:00+00:00',supplements:{pending:{},applied:{}}}]);
  let previews=0;
  await page.route('**/reread-preview',route=>{previews++;return route.fulfill({json:{based_on_updated_at:'x',mode:'direct',no_evidence:[],proposals:[]}});});
  await boot();await openResult();
  await page.locator('#hoTen').fill('Tên Đang Sửa');
  await page.locator('#rereadBtn').click();
  await page.locator('#notice').getByText('Có thay đổi chưa lưu',{exact:false}).waitFor();
  assert.equal(previews,0);
  assert.equal(await page.locator('#rereadDialog').evaluate(n=>n.open),false);
});

test('missing crop reports a recoverable error and keeps editable fields',async()=>{
  const url=`/api/documents/${EMPLOYEE.id}/information-box`;
  await typedApi([{...EMPLOYEE,information_box_url:url}]);
  await page.route(`**${url}`,route=>route.fulfill({status:404,json:{detail:'No region'}}));
  await boot();await openResult();await page.locator('#infoBoxBtn').click();
  await page.waitForFunction(()=>document.getElementById('notice').textContent.includes('Hãy xem ảnh gốc'));
  assert.equal(await page.locator('#previewDialog').evaluate(node=>node.open),false);
  assert.equal(await page.locator('#hoTen').isEnabled(),true);
});

test('export shows per-sheet summary, downloads via fetch and bulk-confirms suggested grades', async () => {
  const employee = { ...RECORD, id: '03b6fdae-2091-46c7-99af-000000000077', document_type: 'NEW_EMPLOYEE', status: 'REVIEW',
    ho_ten: 'Nhân Sự Giả Lập', chuc_vu: 'Chỉ huy trưởng', ngay_gia_nhap: '2026-11-27', grade_status: 'SUGGESTED', cap_bac: '2D',
    grade_suggestion: { cap_bac: '2D', grade_status: 'SUGGESTED' }, image_url: '/api/documents/x/image' };
  const incomplete = { ...employee, id: '03b6fdae-2091-46c7-99af-000000000078', ngay_gia_nhap: null };
  let grades = 1, batchBody = null, batchHeaders = null;
  const summary = () => ({ exported: 1, excluded: grades + 1, reasons: { GRADE_REVIEW: 'Chưa xác nhận cấp bậc', OCR_REVIEW: 'Chưa kiểm tra/lưu thông tin' },
    types: { TRANSFER_DECISION: { exported: 1, excluded: 0, reasons: {} }, NEW_EMPLOYEE: { exported: 0, excluded: grades + 1, reasons: { GRADE_REVIEW: grades + 1 } },
      APPOINTMENT_DECISION: { exported: 0, excluded: 0, reasons: {} }, UNKNOWN: { exported: 0, excluded: 0, reasons: {} } } });
  await page.route('**/api/export/summary**', (route) => route.fulfill({ json: summary() }));
  await page.route('**/api/export.xlsx**', (route) => route.fulfill({ body: Buffer.from('PK-test'), contentType: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet' }));
  await page.route('**/api/documents?*document_type=NEW_EMPLOYEE*', (route) => route.fulfill({ json: { documents: [employee, incomplete], total: 2 } }));
  await page.route('**/api/employee-grade/confirm-batch', (route) => {
    batchBody = route.request().postDataJSON(); batchHeaders = route.request().headers(); grades = 0;
    return route.fulfill({ json: { confirmed: 1, results: [{ id: employee.id, ok: true, document: { ...employee, grade_status: 'CONFIRMED', status: 'VERIFIED' } }] } });
  });
  await page.goto(base);
  await page.locator('#exportSummary').getByText('Excel sẽ xuất 1 dòng').waitFor();
  assert.match(await page.locator('#exportSummary').textContent(), /Nhân viên mới: 0 dòng \(chờ: 2 chưa xác nhận cấp bậc\)/);
  const download = page.waitForEvent('download');
  await page.locator('#exportBtn').click();
  assert.match((await download).suggestedFilename(), /^OCR_nhan_su_\d{4}-\d{2}-\d{2}\.xlsx$/);
  await page.locator('#notice').getByText('Đã tải Excel: 1 dòng.', { exact: false }).waitFor();
  await page.locator('#gradeBatchBtn').click();
  const dialog = page.locator('#gradeBatchDialog');
  await dialog.getByRole('cell', { name: 'Nhân Sự Giả Lập' }).first().waitFor();
  assert.equal(await dialog.locator('tbody tr').count(), 1);
  assert.match(await page.locator('#gradeBatchSkipped').textContent(), /1 hồ sơ khác còn thiếu/);
  assert.equal(await page.locator('#submitGradeBatch').isDisabled(), true);
  await page.locator('#gradeBatchAll').check();
  await page.locator('#submitGradeBatch').click();
  await dialog.waitFor({ state: 'hidden' });
  assert.deepEqual(batchBody, { items: [{ id: employee.id, cap_bac: '2D' }] });
  assert.equal(batchHeaders['x-ocr-action'], 'confirm');
  await page.locator('#gradeBatchBtn').getByText('(1)', { exact: false }).waitFor();
});

test('review queue: pending filter, badges, field markers, save-and-next and keyboard shortcuts', async () => {
  const transfer = { ...RECORD, id: '03b6fdae-2091-46c7-99af-0000000000a1', status: 'REVIEW', cong_trinh_dieu_chuyen: '' };
  const employee = { ...RECORD, id: '03b6fdae-2091-46c7-99af-0000000000a2', document_type: 'NEW_EMPLOYEE', status: 'REVIEW',
    ho_ten: 'Nhân Sự Giả Lập', chuc_vu: 'Chỉ huy trưởng', ngay_gia_nhap: '2026-11-27', grade_status: 'SUGGESTED', cap_bac: '2D',
    grade_suggestion: { cap_bac: '2D', grade_status: 'SUGGESTED' }, employee_information: { field_review: { ho_ten: true } } };
  const records = new Map([[transfer.id, transfer], [employee.id, employee]]);
  const pending = new Set(records.keys());
  const lists = [], patches = [];
  await page.route('**/api/documents?**', (route) => {
    const url = new URL(route.request().url());
    lists.push(Object.fromEntries(url.searchParams));
    const review = url.searchParams.get('review') === 'true';
    const rows = [...records.values()].filter((row) => !review || pending.has(row.id));
    const counts = {};
    for (const id of pending) counts[records.get(id).document_type] = (counts[records.get(id).document_type] || 0) + 1;
    return route.fulfill({ json: { documents: rows, total: rows.length, active_count: records.size, pending_counts: counts, pending_total: pending.size } });
  });
  await page.route(/\/api\/documents\/[^/?]+$/, (route) => {
    const id = new URL(route.request().url()).pathname.split('/').pop();
    if (route.request().method() === 'PATCH') {
      patches.push({ id, body: route.request().postDataJSON() });
      pending.delete(id);
      records.set(id, { ...records.get(id), ...route.request().postDataJSON(), status: 'VERIFIED' });
    }
    return route.fulfill({ json: { document: records.get(id) } });
  });
  await page.goto(base);
  await page.locator('#reviewOnlyCount').getByText('2').waitFor();
  assert.equal(await page.locator('[name="documentType"][value="NEW_EMPLOYEE"] + span .count-badge').textContent(), '1');

  await page.locator('#reviewOnly').check();
  await page.waitForTimeout(200);
  assert.ok(lists.some((query) => query.review === 'true' && query.offset === '0'), 'history requests pending rows');

  await page.locator('#historyBody tr[data-index="0"] td').nth(1).click();
  await page.locator('#reviewPosition').getByText('Cần duyệt 1/2').waitFor();
  const missing = page.locator('#congTrinhMoi').locator('xpath=ancestor::label');
  assert.match(await missing.getAttribute('class'), /field-missing/);
  await page.locator('#congTrinhMoi').fill('Công trình C');
  assert.doesNotMatch(await missing.getAttribute('class') || '', /field-missing/);

  // Alt+Arrow moves through the queue (discarding the edit after confirm).
  page.once('dialog', (dialog) => dialog.accept());
  await page.locator('#reviewNext').focus();
  await page.keyboard.press('Alt+ArrowRight');
  await page.locator('#reviewPosition').getByText('Cần duyệt 2/2').waitFor();
  assert.match(await page.locator('#hoTen').locator('xpath=ancestor::label').getAttribute('class'), /field-uncertain/);
  await page.keyboard.press('Alt+ArrowLeft');
  await page.locator('#reviewPosition').getByText('Cần duyệt 1/2').waitFor();

  // Save & next: saves this record, then opens the next pending one.
  await page.locator('#congTrinhMoi').fill('Công trình C');
  await page.locator('#saveNextBtn').click();
  await page.locator('#reviewPosition').getByText('Cần duyệt 1/1').waitFor();
  assert.equal(patches[0].id, transfer.id);
  assert.equal(patches[0].body.cong_trinh_dieu_chuyen, 'Công trình C');
  assert.equal(await page.locator('#hoTen').inputValue(), 'Nhân Sự Giả Lập');

  // Ctrl+Enter saves from inside the form; the queue then empties.
  await page.locator('#hoTen').focus();
  await page.keyboard.press('Control+Enter');
  await page.waitForFunction(() => document.getElementById('reviewNav').hidden);
  assert.equal(patches.length, 2);
  assert.equal(patches[1].id, employee.id);
  assert.equal(await page.locator('#reviewOnlyCount').isHidden(), true);
});


// Minimal grayscale PNG of a known size, generated without image libraries.
function blankPng(width, height) {
  const zlib = require('node:zlib');
  const crc = (buffer) => { let c = ~0; for (const byte of buffer) { c ^= byte; for (let k = 0; k < 8; k++) c = (c >>> 1) ^ (0xEDB88320 & -(c & 1)); } return ~c >>> 0; };
  const chunk = (type, data) => { const head = Buffer.alloc(8); head.writeUInt32BE(data.length); head.write(type, 4, 'ascii');
    const tail = Buffer.alloc(4); tail.writeUInt32BE(crc(Buffer.concat([Buffer.from(type, 'ascii'), data]))); return Buffer.concat([head, data, tail]); };
  const header = Buffer.alloc(13); header.writeUInt32BE(width); header.writeUInt32BE(height, 4); header[8] = 8; header[9] = 0;
  const rows = Buffer.alloc((width + 1) * height, 255); for (let y = 0; y < height; y++) rows[y * (width + 1)] = 0;
  return Buffer.concat([Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]), chunk('IHDR', header), chunk('IDAT', zlib.deflateSync(rows)), chunk('IEND', Buffer.alloc(0))]);
}
const SIGNING_RECORD = {...APPOINTMENT_RECORD, id:'03b6fdae-2091-46c7-99af-000000000009', status:'REVIEW',
  ngay_ky:null, warnings:['Chưa đọc chắc ngày ký ở đầu trang; cần đối chiếu ảnh gốc.']};
async function signingApi(region, records = [RECORD, SIGNING_RECORD]) {
  const calls = await typedApi(records), requests = [];
  await page.route('**/api/documents/*/image', route => { requests.push('image'); return route.fulfill({body:blankPng(400, 300), contentType:'image/png'}); });
  await page.route('**/api/documents/*/signing-region', route => { requests.push('region'); return route.fulfill({json:{region, source:'stored'}}); });
  await boot();
  await page.locator('[name="documentType"][value="APPOINTMENT_DECISION"]').check();
  await page.getByRole('columnheader',{name:'CHỨC VỤ MỚI'}).waitFor();
  await page.getByRole('button', { name: 'Mở kết quả:' }).click();
  await page.waitForFunction(() => document.getElementById('hoTen').value !== '' && document.getElementById('signingStatus').textContent && !document.getElementById('signingStatus').textContent.startsWith('Đang'));
  return {calls, requests};
}
const transform = () => page.locator('#signingImage').evaluate(node => new DOMMatrix(getComputedStyle(node).transform));

test('appointment shows the located signing line from the stored original for reference only', async () => {
  const {calls, requests} = await signingApi({bbox:[100, 40, 300, 80], method:'header_date_line', image_size:[400, 300]});
  assert.equal(await page.locator('#signingPanel').isVisible(), true);
  assert.equal(await page.locator('#signingViewport').getAttribute('data-located'), 'true');
  assert.match(await page.locator('#signingStatus').textContent(), /không đọc chữ số viết tay/);
  assert.equal(await page.locator('#signingPanel').evaluate(node => node.classList.contains('unlocated')), false);
  assert.deepEqual(requests.sort(), ['image', 'region']);
  // The located 200x40 box fills the viewport width-or-height exactly.
  const viewport = await page.locator('#signingViewport').evaluate(node => [node.clientWidth, node.clientHeight]);
  const framed = await transform();
  assert(Math.abs(framed.a - Math.min(viewport[0] / 200, viewport[1] / 40)) < 1e-6);
  assert(Math.abs(framed.e + 100 * framed.a - (viewport[0] - 200 * framed.a) / 2) < 1e-3);
  await page.locator('#signingZoomIn').click();
  assert((await transform()).a > framed.a * 1.2);
  await page.locator('#signingViewport').focus();
  await page.keyboard.press('ArrowLeft');
  await page.keyboard.press('-');
  await page.locator('#signingWhole').click();
  assert(Math.abs((await transform()).a - Math.min(viewport[0] / 400, viewport[1] / 300)) < 1e-6);
  await page.locator('#signingViewport').focus();
  await page.keyboard.press('0');
  assert(Math.abs((await transform()).a - framed.a) < 1e-6);
  const box = await page.locator('#signingViewport').boundingBox();
  await page.mouse.move(box.x + 50, box.y + 50); await page.mouse.down(); await page.mouse.move(box.x + 90, box.y + 60); await page.mouse.up();
  assert(Math.abs((await transform()).e - framed.e - 40) < 1);
  // Reference only: nothing is filled from OCR and there is no signing input.
  assert.equal(await page.locator('#ngayKy').isVisible(), false);
  assert.match(await page.locator('#signingValue').textContent(), /Chưa đọc được ngày ký — cột NGÀY KÝ trong Excel dùng Ngày hiệu lực/);
  await page.locator('#saveBtn').click();
  await page.waitForFunction(() => document.getElementById('resultStatus').textContent === 'Đã xác nhận');
  assert.equal('ngay_ky' in calls[0], false);
  assert.equal(calls[0].ngay_hieu_luc, '2026-11-24');
  await page.locator('#signingOriginal').click();
  assert.equal(await page.locator('#previewDialog').evaluate(node => node.open), true);
});

for (const [label, region] of [['no located line', null],
  ['a box measured on a different image size', {bbox:[100, 40, 300, 80], method:'header_date_line', image_size:[800, 600]}]]) {
  test(`appointment falls back to the whole zoomable original with ${label}`, async () => {
    await signingApi(region);
    assert.equal(await page.locator('#signingViewport').getAttribute('data-located'), 'false');
    assert.equal(await page.locator('#signingPanel').evaluate(node => node.classList.contains('unlocated')), true);
    assert.match(await page.locator('#signingStatus').textContent(), /toàn bộ ảnh gốc/);
    assert.equal(await page.locator('#signingFit').isDisabled(), true);
    const viewport = await page.locator('#signingViewport').evaluate(node => [node.clientWidth, node.clientHeight]);
    assert(Math.abs((await transform()).a - Math.min(viewport[0] / 400, viewport[1] / 300)) < 1e-6);
    await page.locator('#signingZoomIn').click();
    assert.equal(await page.locator('#ngayKy').inputValue(), '');
  });
}

test('signing panel stays hidden for transfer records', async () => {
  await typedApi([RECORD, SIGNING_RECORD]);
  let regionRequests = 0;
  await page.route('**/api/documents/*/signing-region', route => { regionRequests++; return route.fulfill({json:{region:null}}); });
  await boot();
  await transferTab();
  await openResult();
  assert.equal(await page.locator('#signingPanel').isVisible(), false);
  assert.equal(regionRequests, 0);
});

// Reproduces the private-stack acceptance race deterministically: the grade
// select already shows the OCR suggestion while a re-typed title's suggestion
// is still pending. Confirmation must be refused until that request resolves.
test('confirming while a re-suggestion for the same title is pending is refused, then succeeds', async () => {
  await typedApi([{...EMPLOYEE,chuc_vu:'Chỉ huy trưởng',cap_bac:'2D',grade_status:'SUGGESTED',grade_source:'TITLE_MAPPING',status:'REVIEW',grade_suggestion:{cap_bac:'2D'}}]);
  let release;
  const gate = new Promise(resolve => { release = resolve; });
  await page.route('**/api/employee-grade/suggest', async route => { await gate; return route.fulfill({json:{cap_bac:'2D',grade_status:'SUGGESTED',grade_source:'TITLE_MAPPING'}}); });
  await boot(); await openResult();
  await page.locator('#chucVu').fill('Chỉ huy trưởng');
  assert.equal(await page.locator('#capBac').inputValue(), '2D');   // the old acceptance wait is already true
  await page.locator('#confirmGradeBtn').click();
  assert.match(await page.locator('#gradeState').textContent(), /^Hãy dùng đề xuất hiện tại/);
  release();
  await page.waitForFunction(() => document.getElementById('gradeState').textContent === 'Đề xuất tự động theo chức vụ — cần xác nhận');
  await page.locator('#confirmGradeBtn').click();
  assert.match(await page.locator('#gradeState').textContent(), /^Đã xác nhận lựa chọn — CHƯA LƯU/);
});

const CONCURRENT_RECORD = {id:'03b6fdae-2091-46c7-99af-000000000011', document_type:'CONCURRENT_APPOINTMENT_DECISION',
  classification_status:'CONFIRMED', status:'REVIEW', ho_ten:'Nhân Sự Kiêm Nhiệm', chuc_vu:'Chỉ huy trưởng',
  cong_trinh_hien_tai:'Dự Án Hiện Tại – 2025', chuc_vu_kiem_nhiem:'Chỉ huy phó', cong_trinh_kiem_nhiem:'Dự Án Kiêm – Đà Nẵng',
  ngay_hieu_luc:'2026-11-30', so_dien_thoai:'0905123456', email:'kiem.thu@congty-thu.com.vn', article1_text:'Điều 1. Ông Nhân Sự Kiêm Nhiệm, là …, nay kiêm …',
  classification:{document_type:'CONCURRENT_APPOINTMENT_DECISION', evidence:['concurrent_title', 'article_1_nay_kiem']},
  field_review:{cong_trinh_hien_tai:true, cong_trinh_kiem_nhiem:true, email:false, so_dien_thoai:false},
  warnings:['Quyết định Kiêm nhiệm cần người duyệt đối chiếu ảnh gốc rồi Lưu trước khi xuất Excel.']};

test('Kiêm nhiệm tab follows Bổ nhiệm, keeps current and concurrent roles apart and saves all eight fields', async () => {
  const calls = await typedApi([RECORD, APPOINTMENT_RECORD, CONCURRENT_RECORD]);
  await boot();
  const tabs = await page.locator('.type-tabs input[name="documentType"]').evaluateAll(nodes => nodes.map(node => node.value));
  assert.deepEqual(tabs, ['', 'TRANSFER_DECISION', 'NEW_EMPLOYEE', 'APPOINTMENT_DECISION', 'CONCURRENT_APPOINTMENT_DECISION']);
  assert.match(await page.locator('.upload-guide').textContent(), /Kiêm nhiệm/);
  assert.equal(await page.locator('#manualType option[value="CONCURRENT_APPOINTMENT_DECISION"]').textContent(), 'Quyết định kiêm nhiệm');
  await page.locator('[name="documentType"][value="CONCURRENT_APPOINTMENT_DECISION"]').check();
  await page.getByRole('columnheader', {name:'CHỨC VỤ KIÊM NHIỆM'}).waitFor();
  const head = await page.locator('#historyHead th').allTextContents();
  assert.deepEqual(head, ['STT', 'HỌ TÊN', 'CHỨC VỤ HIỆN TẠI', 'CÔNG TRÌNH HIỆN TẠI', 'CHỨC VỤ KIÊM NHIỆM', 'CÔNG TRÌNH KIÊM NHIỆM', 'NGÀY HIỆU LỰC', 'SỐ ĐIỆN THOẠI', 'EMAIL', 'TRẠNG THÁI', 'ẢNH GỐC', 'THAO TÁC']);
  await openResult();
  assert.equal(await page.locator('#fieldsTitle').textContent(), 'Thông tin kiêm nhiệm');
  assert.equal(await page.locator('#chucVuLabel').textContent(), 'CHỨC VỤ HIỆN TẠI');
  assert.equal(await page.locator('#chucVuMoi').isVisible(), false);
  assert.equal(await page.locator('#chucVuCu').isVisible(), false);
  assert.equal(await page.locator('#congTrinhMoi').isVisible(), false);
  assert.equal(await page.locator('#gradePanel').isVisible(), false);
  assert.equal(await page.locator('#signingPanel').isVisible(), false);
  assert.equal(await page.locator('#dateLabel').textContent(), 'NGÀY HIỆU LỰC');
  assert.deepEqual([await page.locator('#chucVu').inputValue(), await page.locator('#chucVuKiemNhiem').inputValue(),
    await page.locator('#congTrinhCu').inputValue(), await page.locator('#congTrinhKiemNhiem').inputValue(),
    await page.locator('#ngayDieuChuyen').inputValue()],
    ['Chỉ huy trưởng', 'Chỉ huy phó', 'Dự Án Hiện Tại – 2025', 'Dự Án Kiêm – Đà Nẵng', '30/11/2026']);
  assert.match(await page.locator('#warnings').textContent(), /Kiêm nhiệm cần người duyệt/);
  assert.equal(await page.locator('#emailKiemNhiem').inputValue(), 'kiem.thu@congty-thu.com.vn');
  assert.match(await page.locator('#classificationInfo').textContent(), /Bằng chứng: tiêu đề "Về việc kiêm nhiệm"; Điều 1 có "nay kiêm"/);
  // Project names are flagged for comparison while the record is under review.
  assert.deepEqual(await page.locator('#reviewForm label.field-uncertain').evaluateAll(n => n.map(x => x.htmlFor).sort()), ['congTrinhCu', 'congTrinhKiemNhiem']);
  // Correct a lost diacritic and save: all eight fields go to the existing PATCH API.
  await page.locator('#congTrinhKiemNhiem').fill('Dự Án Kiêm Sửa – Đà Nẵng');
  await page.locator('#saveBtn').click();
  await page.waitForFunction(() => document.getElementById('resultStatus').textContent === 'Đã xác nhận');
  assert.deepEqual(Object.keys(calls[0]).sort(), ['chuc_vu', 'chuc_vu_kiem_nhiem', 'cong_trinh_hien_tai', 'cong_trinh_kiem_nhiem', 'email', 'ho_ten', 'ngay_hieu_luc', 'so_dien_thoai', 'verify']);
  assert.equal(calls[0].email, 'kiem.thu@congty-thu.com.vn');
  assert.deepEqual([calls[0].chuc_vu, calls[0].chuc_vu_kiem_nhiem, calls[0].cong_trinh_kiem_nhiem, calls[0].ngay_hieu_luc],
    ['Chỉ huy trưởng', 'Chỉ huy phó', 'Dự Án Kiêm Sửa – Đà Nẵng', '2026-11-30']);
  // Saved (VERIFIED) by the reviewer: the row becomes copyable once the view settles.
  await page.waitForFunction(() => !document.getElementById('copyOneBtn').disabled);
});

test('verified Kiêm nhiệm rows copy as nine TSV columns; unverified rows are held back', async () => {
  const VERIFIED = {...CONCURRENT_RECORD, status:'VERIFIED', warnings:[]};
  const DRAFT = {...CONCURRENT_RECORD, id:'03b6fdae-2091-46c7-99af-000000000012', ho_ten:'Hồ Sơ Nháp'};
  await typedApi([RECORD, VERIFIED, DRAFT]);
  await boot();
  await page.locator('[name="documentType"][value="CONCURRENT_APPOINTMENT_DECISION"]').check();
  await page.getByRole('columnheader', {name:'CHỨC VỤ KIÊM NHIỆM'}).waitFor();
  await page.evaluate(() => { window.copies=[];Object.defineProperty(navigator,'clipboard',{configurable:true,value:{writeText:async text=>window.copies.push(text)}}); });
  await page.locator('#copyAllBtn').click();
  await page.waitForFunction(() => window.copies.length === 1);
  const rows = (await page.evaluate(() => window.copies[0])).split('\r\n').map(row => row.split('\t'));
  assert(rows.every(row => row.length === 9));
  assert.deepEqual(rows[0], ['STT', 'HỌ TÊN', 'CHỨC VỤ HIỆN TẠI', 'CÔNG TRÌNH HIỆN TẠI', 'CHỨC VỤ KIÊM NHIỆM', 'CÔNG TRÌNH KIÊM NHIỆM', 'NGÀY HIỆU LỰC', 'SỐ ĐIỆN THOẠI', 'EMAIL']);
  assert.deepEqual(rows.slice(1).map(row => row.slice(1)), [['Nhân Sự Kiêm Nhiệm', 'Chỉ huy trưởng', 'Dự Án Hiện Tại – 2025', 'Chỉ huy phó', 'Dự Án Kiêm – Đà Nẵng', '30/11/2026', '0905123456', 'kiem.thu@congty-thu.com.vn']]);
});

test('switching from Kiêm nhiệm to another type hides the concurrent fields again', async () => {
  await typedApi([RECORD, CONCURRENT_RECORD]);
  await boot();
  await page.locator('[name="documentType"][value="CONCURRENT_APPOINTMENT_DECISION"]').check();
  await page.getByRole('columnheader', {name:'CHỨC VỤ KIÊM NHIỆM'}).waitFor();
  await openResult();
  assert.equal(await page.locator('#chucVuKiemNhiem').isVisible(), true);
  await transferTab();
  await openResult();
  assert.equal(await page.locator('#chucVuKiemNhiem').isVisible(), false);
  assert.equal(await page.locator('#congTrinhKiemNhiem').isVisible(), false);
  // Transfer shows its own optional email and current role, with transfer labels.
  assert.equal(await page.locator('#emailKiemNhiem').isVisible(), true);
  assert.equal(await page.locator('#chucVuLabel').textContent(), 'CHỨC VỤ SAU ĐIỀU CHUYỂN');
  assert.equal(await page.locator('#chucVuCuLabel').textContent(), 'CHỨC VỤ HIỆN TẠI');
  assert.equal(await page.locator('#congTrinhMoi').isVisible(), true);
});

test('re-uploading the original of an unclassified record reports the re-read on the same record', async () => {
  const RECLASSIFIED = {...CONCURRENT_RECORD, id:'03b6fdae-2091-46c7-99af-000000000013'};
  await typedApi([RECORD, RECLASSIFIED]);
  await page.route('**/api/documents', route => route.request().method() === 'POST'
    ? route.fulfill({status:201, json:{duplicate:true, reclassified:true, document:RECLASSIFIED}}) : route.fallback());
  await boot();
  await page.locator('#fileInput').setInputFiles({name:'kiem-nhiem.png', mimeType:'image/png', buffer:Buffer.from(PNG, 'base64')});
  await selected();
  await page.locator('#submitBtn').click();
  await page.waitForFunction(() => document.getElementById('fieldsTitle').textContent === 'Thông tin kiêm nhiệm');
  assert.match(await page.locator('#notice').textContent(), /Ảnh đã có trong hệ thống: đã đọc lại cùng hồ sơ và phân loại Kiêm nhiệm/);
  assert.equal(await page.locator('#hoTen').inputValue(), 'Nhân Sự Kiêm Nhiệm');
});

test('export new records: confirm, download, mark, history re-download and nothing-new message', async () => {
  let fresh = 3, posts = [], batches = [];
  const summary = () => ({ exported: 5, excluded: 0, new: fresh, new_types: { TRANSFER_DECISION: fresh }, reasons: {},
    types: { TRANSFER_DECISION: { exported: 5, excluded: 0, reasons: {} }, NEW_EMPLOYEE: { exported: 0, excluded: 0, reasons: {} },
      APPOINTMENT_DECISION: { exported: 0, excluded: 0, reasons: {} }, UNKNOWN: { exported: 0, excluded: 0, reasons: {} } } });
  await page.route('**/api/export/summary**', (route) => route.fulfill({ json: summary() }));
  await page.route('**/api/exports?**', (route) => route.fulfill({ json: { new: fresh, batches } }));
  await page.route('**/api/exports', (route) => {
    posts.push(route.request().headers());
    if (!fresh) return route.fulfill({ status: 409, json: { detail: 'Không có hồ sơ mới đủ điều kiện xuất.' } });
    batches = [{ id: 'batch-1', created_at: '2026-12-11T03:30:00Z', document_count: fresh, counts: { TRANSFER_DECISION: fresh }, snapshot: 'ORIGINAL' },
      { id: 'legacy-0', created_at: '2026-12-10T03:30:00Z', document_count: 2, counts: { TRANSFER_DECISION: 2 }, snapshot: 'NOT_STORED', records_edited_since: 1, records_missing: 0 }];
    const count = fresh; fresh = 0;
    return route.fulfill({ body: Buffer.from('PK-new'), contentType: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
      headers: { 'Content-Disposition': 'attachment; filename="OCR_nhan_su_moi_20261211_1030.xlsx"', 'X-OCR-Export-Count': String(count), 'X-OCR-Export-Batch': 'batch-1' } });
  });
  let reloaded = 0;
  await page.route('**/api/exports/batch-1.xlsx', (route) => { reloaded++; return route.fulfill({ body: Buffer.from('PK-again'),
    contentType: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet', headers: { 'Content-Disposition': 'attachment; filename="OCR_nhan_su_moi_20261211_1030.xlsx"', 'X-OCR-Export-Snapshot': 'ORIGINAL' } }); });
  await page.route('**/api/exports/legacy-0.xlsx', (route) => route.fulfill({ body: Buffer.from('PK-rebuilt'),
    contentType: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet', headers: { 'Content-Disposition': 'attachment; filename="OCR_nhan_su_moi_20261210_1030_TAI_TAO_du_lieu_hien_tai.xlsx"', 'X-OCR-Export-Snapshot': 'RECONSTRUCTED_NOT_STORED' } }));
  const dialogs = [];
  page.on('dialog', (dialog) => { dialogs.push(dialog.message()); return dialog.accept(); });
  await page.goto(base);
  await page.locator('#exportNewBtn').getByText('(3)', { exact: false }).waitFor();
  assert.match(await page.locator('#exportSummary').textContent(), /Hồ sơ mới chưa xuất: 3\./);
  assert.equal(await page.locator('#exportBtn').textContent(), '↓ Xuất toàn bộ');
  const download = page.waitForEvent('download');
  await page.locator('#exportNewBtn').click();
  assert.equal((await download).suggestedFilename(), 'OCR_nhan_su_moi_20261211_1030.xlsx');
  await page.locator('#notice').getByText('Đã xuất 3 hồ sơ mới và đánh dấu đã xuất', { exact: false }).waitFor();
  assert.match(dialogs[0], /Xuất 3 hồ sơ mới và đánh dấu đã xuất\?/);
  assert.equal(posts.length, 1);
  assert.equal(posts[0]['x-ocr-action'], 'confirm');
  await page.locator('#exportHistory').waitFor();
  assert.match(await page.locator('#exportHistoryList').textContent(), /3 hồ sơ \(Điều chuyển 3\)/);
  await page.locator('#exportNewBtn').getByText('(0)', { exact: false }).waitFor();
  // Nothing new: no request, a clear message, no confirmation.
  await page.locator('#exportNewBtn').click();
  await page.locator('#notice').getByText('Không có hồ sơ mới đủ điều kiện xuất', { exact: false }).waitFor();
  assert.equal(posts.length, 1);
  assert.equal(dialogs.length, 1);
  // Any past batch can be downloaded again.
  await page.locator('#exportHistory summary').click();
  const again = page.waitForEvent('download');
  await page.locator('[data-export-batch="batch-1"]').click();
  assert.equal((await again).suggestedFilename(), 'OCR_nhan_su_moi_20261211_1030.xlsx');
  assert.equal(reloaded, 1);
  assert.equal(await page.locator('[data-export-batch="batch-1"]').textContent(), 'Tải lại bản gốc');
  await page.locator('#notice').getByText('Đã tải lại đúng tệp của lần xuất (bản gốc đã lưu).').waitFor();
  // A batch exported before v0.6.7 has no original: it is never presented as one.
  const legacy = page.locator('[data-export-batch="legacy-0"]');
  assert.equal(await legacy.textContent(), 'Tải bản tái tạo');
  assert.match(await page.locator('#exportHistoryList').textContent(), /Không lưu bản gốc \(xuất trước v0\.6\.7\).*bản tái tạo.*1 hồ sơ đã sửa sau lần xuất/);
  const rebuilt = page.waitForEvent('download');
  await legacy.click();
  assert.match((await rebuilt).suggestedFilename(), /_TAI_TAO_du_lieu_hien_tai\.xlsx$/);
  await page.locator('#notice').getByText('Đây là bản TÁI TẠO theo dữ liệu và định dạng hiện tại', { exact: false }).waitFor();
});

test('exported rows show the export date in the history table', async () => {
  await page.route('**/api/documents?**', (route) => route.fulfill({ json: { documents: [{ ...RECORD, exported_at: '2026-12-11T03:30:00Z', export_batch_id: 'b' }], total: 1 } }));
  await boot();
  assert.match(await page.locator('#historyBody .exported-mark').first().textContent(), /^Đã xuất \d{1,2}\/\d{1,2}\/2026$/);
});

test('OCR results are already saved: Save is only for edits, approving is separate, conflicts are not overwritten', async () => {
  const SAVED = {...RECORD, status:'REVIEW', updated_at:'2026-12-11T05:00:00.000000+00:00', warnings:['Thiếu thông tin cần kiểm tra']};
  const patches = [];
  let conflict = false;
  await page.route('**/api/**', (route) => {
    const req = route.request(), url = new URL(req.url());
    if (req.method() === 'PATCH') {
      const body = req.postDataJSON(); patches.push(body);
      if (conflict) return route.fulfill({status:409, json:{detail:'Hồ sơ vừa được thay đổi ở nơi khác. Đã tải bản mới nhất; thay đổi của bạn chưa được lưu.'}});
      return route.fulfill({json:{document:{...SAVED, ...body, status: body.verify ? 'VERIFIED' : 'REVIEW', updated_at:'2026-12-11T05:01:00.000000+00:00'}}});
    }
    if (/^\/api\/documents\/[^/]+$/.test(url.pathname)) return route.fulfill({json:{document: conflict ? {...SAVED, ho_ten:'Người Khác Đã Sửa'} : SAVED}});
    if (url.pathname === '/api/documents') return route.fulfill({json:{documents:[SAVED], total:1}});
    return route.fallback();
  });
  await boot();
  await page.getByRole('button', { name: 'Mở kết quả:' }).click();
  await page.waitForFunction(() => document.getElementById('hoTen').value !== '');
  assert.equal(await page.locator('#persistenceStatus').textContent(), 'Đã lưu tự động');
  assert.equal(await page.locator('#resultStatus').textContent(), 'Cần duyệt');
  assert.equal(await page.locator('#saveDraftBtn').isDisabled(), true);   // nothing to save
  assert.equal(await page.locator('#saveBtn').textContent(), 'Xác nhận đã duyệt');
  // Typing then undoing leaves nothing to save.
  await page.locator('#chucVu').fill('Kỹ sư tạm');
  assert.equal(await page.locator('#saveDraftBtn').isEnabled(), true);
  assert.equal(await page.locator('#saveBtn').textContent(), 'Lưu & xác nhận');
  await page.locator('#chucVu').fill(SAVED.chuc_vu);
  assert.equal(await page.locator('#saveDraftBtn').isDisabled(), true);
  assert.equal(await page.locator('#persistenceStatus').textContent(), 'Đã lưu tự động');
  // Save an edit without approving: the loaded version travels with it.
  await page.locator('#chucVu').fill('Kỹ sư chính');
  await page.locator('#saveDraftBtn').click();
  await page.waitForFunction(() => document.getElementById('notice').textContent.includes('vẫn cần duyệt'));
  assert.deepEqual([patches[0].verify, patches[0].chuc_vu, patches[0].expected_updated_at], [false, 'Kỹ sư chính', SAVED.updated_at]);
  assert.equal(await page.locator('#resultStatus').textContent(), 'Cần duyệt');
  // Approving without edits is its own action.
  await page.locator('#saveBtn').click();
  await page.waitForFunction(() => document.getElementById('resultStatus').textContent === 'Đã xác nhận');
  assert.equal(patches[1].verify, true);
  assert.equal(patches[1].expected_updated_at, '2026-12-11T05:01:00.000000+00:00');
  // Someone else changed the record meanwhile: nothing is overwritten, the latest version is shown.
  conflict = true;
  await page.locator('#hoTen').fill('Tên Của Tôi');
  await page.locator('#saveDraftBtn').click();
  // The latest version is loaded underneath, but the typed draft is kept as unsaved.
  await page.waitForFunction(() => document.getElementById('notice').textContent.includes('Bản nháp của bạn vẫn còn'));
  assert.equal(await page.locator('#hoTen').inputValue(), 'Tên Của Tôi');
  assert.equal(await page.locator('#persistenceStatus').textContent(), 'Có thay đổi chưa lưu');
  assert.equal(await page.locator('#saveDraftBtn').isEnabled(), true);
});
