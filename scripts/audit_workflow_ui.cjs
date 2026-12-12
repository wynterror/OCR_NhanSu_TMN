'use strict';
// Inspect actual LAN assets and an existing sample using GET only. Never saves
// a personnel screenshot; summaries contain types/field names, not their values.
const {chromium}=require('playwright');
const fs=require('node:fs/promises');
const path=require('node:path');
(async()=>{
  const base=process.env.OCR_LAN_URL||'http://192.168.2.188:8001';
  if(!['127.0.0.1','localhost','192.168.2.188'].includes(new URL(base).hostname))throw new Error('Unapproved target');
  const docId=process.env.OCR_UI_AUDIT_DOC_ID;
  if(!/^[a-f0-9-]{36}$/.test(docId||''))throw new Error('Explicit sample UUID required');
  const browser=await chromium.launch({headless:true,channel:process.env.BROWSER_CHANNEL||'msedge'});
  const report={production_writes:0,test_location:'server browser via LAN URL; not remote/VLAN'};
  try{
    const context=await browser.newContext({viewport:{width:1366,height:768}});
    const response=await context.request.get(base+'/api/documents/'+docId);
    if(!response.ok())throw new Error('Sample GET failed');
    const sample=(await response.json()).document;
    report.persisted_type=sample.document_type;report.persisted_classification=sample.classification_status;
    let blockedRequests=0;
    await context.route('**/*',route=>{
      const req=route.request(),url=new URL(req.url());
      if(url.origin!==new URL(base).origin||!['GET','HEAD'].includes(req.method())){blockedRequests++;return route.abort();}
      // Avoid loading unrelated personnel into the browser. The detail GET
      // above and detail button request remain real; only history is scoped.
      if(url.pathname==='/api/documents')return route.fulfill({json:{documents:[sample],total:1,active_count:sample.revoked_at?0:1}});
      return route.continue();
    });
    const page=await context.newPage(),errors=[],assets=[];
    page.on('pageerror',e=>errors.push(e.name));
    page.on('response',r=>{if(/\/static\/(app\.js|style\.css)/.test(r.url()))assets.push({path:new URL(r.url()).pathname,status:r.status(),versioned:new URL(r.url()).searchParams.has('v')});});
    const shell=await page.goto(base);report.html_cache_control=shell.headers()['cache-control']||null;
    await page.waitForFunction(()=>document.getElementById('historyState').textContent.startsWith('Đã tải'));
    report.initial=await page.evaluate(()=>({
      order:[...document.querySelectorAll('#uploadCard,#classificationCard,#resultCard,#historyCard,.history-card')].map(n=>n.id||'history-card'),
      upload_top:document.getElementById('uploadCard').getBoundingClientRect().top,
      upload_background:getComputedStyle(document.getElementById('submitBtn')).backgroundColor,
      classification_placeholder:document.getElementById('documentTypeLabel').textContent,
    }));
    await page.locator('.row-open').click();
    await page.waitForFunction(()=>document.getElementById('hoTen').value!=='');
    report.sample_render=await page.evaluate(()=>({type_label:document.getElementById('documentTypeLabel').textContent,
      visible_fields:[...document.querySelectorAll('#reviewForm input,#reviewForm textarea,#reviewForm select')].filter(n=>n.getBoundingClientRect().width&&n.getBoundingClientRect().height).map(n=>n.name),
      workflow_phase:document.getElementById('workspace')?.dataset.workflowState||null,
      article_title:document.getElementById('articleTitle').textContent,
      revoke_visible:!document.getElementById('revokeBtn').hidden,
      restore_visible:!document.getElementById('restoreBtn').hidden,
    }));
    if(process.env.OCR_EXPECT_EMPLOYEE_ROI==='1'){
      const crop=page.locator('#infoBoxBtn');
      if(!await crop.isVisible())throw new Error('Information box button missing');
      await crop.click();
      await page.waitForFunction(()=>document.getElementById('previewDialog').open&&document.getElementById('largePreview').naturalWidth>0);
      report.information_box_viewer_passed=true;
      report.information_box_size=await page.locator('#largePreview').evaluate(n=>[n.naturalWidth,n.naturalHeight]);
      if(String(sample.ho_ten||'').startsWith('__WORKSPACE_TEST__')){
        const screenshot=path.join(__dirname,'..','.cache','employee-crop-synthetic-'+Date.now()+'.png');
        await page.screenshot({path:screenshot});report.synthetic_crop_screenshot=path.relative(path.join(__dirname,'..'),screenshot);
      }
      await page.keyboard.press('Escape');
      report.information_box_focus_restored=await crop.evaluate(n=>n===document.activeElement);
      if(!report.information_box_focus_restored)throw new Error('Crop dialog focus was not restored');
    }
    report.assets=assets;report.console_errors=errors;report.blocked_requests=blockedRequests;
    report.passed=blockedRequests===0&&assets.length===2&&assets.every(a=>a.status===200)&&errors.length===0&&report.sample_render.type_label==='Nhân viên mới'&&report.sample_render.visible_fields.join(',')==='ho_ten,chuc_vu,cap_bac,ngay_gia_nhap';
    if(process.env.OCR_EXPECT_WORKFLOW==='1'){
      report.passed=report.passed&&report.initial.order.join(',')==='uploadCard,classificationCard,resultCard,historyCard'&&report.initial.upload_top<300&&assets.every(a=>a.versioned)&&report.html_cache_control==='no-store';
    }
  }catch(error){report.passed=false;report.error_type=error.name;}
  finally{await browser.close();}
  const dest=process.env.OCR_UI_AUDIT_REPORT||path.join(__dirname,'..','.cache','workflow-ui-audit-'+Date.now()+'.json');
  await fs.writeFile(dest,JSON.stringify(report,null,2));console.log(JSON.stringify(report,null,2));process.exitCode=report.passed?0:2;
})().catch(error=>{console.error(error.name);process.exitCode=2;});
