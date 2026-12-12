'use strict';
// Real LAN UI acceptance, scoped to the UUID created by API acceptance only.
const { chromium } = require('playwright');
const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
(async()=>{
  const base=process.env.OCR_LAN_URL||'http://192.168.2.188:8001';
  if (!['192.168.2.188','127.0.0.1','localhost'].includes(new URL(base).hostname)) throw new Error('Unapproved target');
  const synthetic=JSON.parse(await fs.readFile(process.env.OCR_SYNTHETIC_REPORT,'utf8'));
  if (!synthetic.passed||!synthetic.synthetic_record_created) throw new Error('Synthetic API acceptance required');
  const browser=await chromium.launch({headless:true,channel:process.env.BROWSER_CHANNEL||'msedge'});
  const report={passed:false,test_location:'server browser via LAN URL; no remote/VLAN claim',personnel_mutations:0};
  const endpoint='/api/documents/'+synthetic.synthetic_document_id;
  let context, writes=0;
  try {
    context=await browser.newContext({viewport:{width:1366,height:768}});
    await context.route('**/*',route=>{
      const r=route.request(),u=new URL(r.url());
      if (u.origin!==new URL(base).origin) return route.abort();
      if (!['GET','HEAD'].includes(r.method())) {
        if (r.method()==='POST'&&[endpoint+'/restore',endpoint+'/revoke'].includes(u.pathname)) { writes++; return route.continue(); }
        return route.abort();
      }
      return route.continue();
    });
    const page=await context.newPage(), errors=[];
    page.on('pageerror',e=>errors.push(e.name));
    await page.goto(base);
    await page.waitForFunction(()=>document.getElementById('historyState').textContent.startsWith('Đã tải'));
    assert.equal(await page.title(),'OCR Workspace | Quản lý hồ sơ nhân sự');
    await page.locator('#search').fill(synthetic.synthetic_token);
    await page.locator('[name="documentType"][value="TRANSFER_DECISION"]').check();
    await page.locator('[name="validity"][value="revoked"]').check();
    await page.waitForFunction(()=>document.querySelectorAll('#historyBody tr[data-index]').length===1);
    await page.locator('.row-open').click();
    await page.locator('#restoreBtn').waitFor({state:'visible'});
    assert.equal(await page.locator('#hoTen').isDisabled(),true);
    assert.equal(await page.locator('#hoTen').inputValue(),synthetic.synthetic_token);
    await page.locator('#restoreBtn').click();await page.locator('#confirmLifecycleBtn').click();
    await page.waitForFunction(()=>!document.getElementById('saveBtn').disabled);
    await page.locator('#revokeBtn').click();await page.locator('#confirmLifecycleBtn').click();
    assert.equal(writes,1,'Missing reason cannot send revoke');
    await page.locator('#revokeReason').fill('Kết thúc kiểm thử giao diện bằng dữ liệu giả lập');
    await page.locator('#confirmLifecycleBtn').click();
    await page.waitForFunction(()=>document.getElementById('resultStatus').textContent==='Đã thu hồi'&&document.getElementById('lifecycleForm').getAttribute('aria-busy')==='false');
    assert.equal(writes,2);assert.deepEqual(errors,[]);
    for (const [width,height] of [[1920,1080],[1366,768],[768,1024],[390,844]]) {
      await page.setViewportSize({width,height});
      assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true);
    }
    report.passed=true;report.real_ui_synthetic_restore_revoke=true;report.synthetic_final_state='revoked';report.runtime_errors=0;
  } catch(error) {report.error_type=error.name;}
  finally {
    if (context&&!report.passed) {
      try {
        const response=await context.request.get(base+endpoint), data=await response.json();
        if (data.document.ho_ten!==synthetic.synthetic_token) throw new Error('Synthetic mismatch');
        if (!data.document.revoked_at) await context.request.post(base+endpoint+'/revoke',{headers:{'X-OCR-Action':'confirm'},data:{reason:'Giữ bản ghi giả lập thu hồi sau nghiệm thu chưa đạt'}});
      } catch {report.synthetic_cleanup_needs_review=true;}
    }
    await browser.close();
    await fs.writeFile(process.env.OCR_LAN_REPORT,JSON.stringify(report,null,2));
  }
  console.log(JSON.stringify(report,null,2));process.exitCode=report.passed?0:2;
})().catch(error=>{console.error(error.name);process.exitCode=2;});
