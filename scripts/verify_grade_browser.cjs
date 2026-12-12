'use strict';
// Called only by run_grade_browser.py against its fresh localhost-only stack.
const {chromium}=require('playwright');
const assert=require('node:assert/strict');
const fs=require('node:fs/promises');
const path=require('node:path');
const {createHash}=require('node:crypto');

async function mixedAppointmentBatch(page, context, base, directory) {
 const started=performance.now();
 const fixtures=path.resolve(__dirname,'../Data');
 const labels=JSON.parse(await fs.readFile(process.env.OCR_APPOINTMENT_LABELS,'utf8'));
 assert.equal(labels.version,2);
 const concurrentLabels=JSON.parse(await fs.readFile(process.env.OCR_CONCURRENT_LABELS,'utf8')).samples;
 const files=await Promise.all(['bo_nhiem_1.jpg','anh.jpg','chao_mung_5.jpg','bo_nhiem_2.jpg','Kiem_nhiem_1.jpg'].map(async name=>({name,mimeType:'image/jpeg',buffer:await fs.readFile(path.join(fixtures,name))})));
 for(const file of files.filter(file=>file.name.startsWith('bo_nhiem_'))){
  assert.equal(createHash('sha256').update(file.buffer).digest('hex'),labels.samples[file.name].sha256);
 }
 assert.equal(createHash('sha256').update(files[4].buffer).digest('hex'),concurrentLabels['Kiem_nhiem_1.jpg'].sha256);
 files.splice(1,0,{name:'bad-image.png',mimeType:'image/png',buffer:Buffer.from('invalid image bytes')});
 await page.setViewportSize({width:1366,height:900});
 await page.locator('[name="documentType"][value="APPOINTMENT_DECISION"]').check();
 await page.locator('.segmented label:has(input[value="active"]) span').click();
 await page.locator('#fileInput').setInputFiles(files);
 await page.locator('#submitBtn').click();
 await page.getByText('Đã xử lý 6 tệp. Mở được 5 hồ sơ, 1 tệp lỗi.').waitFor();
 for (const [index,type] of [[0,'Bổ nhiệm'],[1,'Lỗi'],[2,'Điều chuyển'],[3,'Nhân viên mới'],[4,'Bổ nhiệm'],[5,'Kiêm nhiệm']]) {
  assert((await page.locator('#batchItems > li').nth(index).textContent()).includes(type));
 }
 await page.locator('#historyBody .row-open').nth(1).waitFor();
 assert.equal(await page.locator('#historyBody .row-open').count(),2);
 const localDate=value=>value.split('-').reverse().join('/');
 const signingEvidence={};
 for(const [filename, sample] of Object.entries(labels.samples)){
  const source=sample.SOURCE_TEXT;
  await page.getByRole('button',{name:`Mở hồ sơ ${filename}`}).click();
  await page.waitForFunction(grade=>document.getElementById('capBac').value===grade&&!document.getElementById('saveBtn').disabled,source.cap_bac);
  assert.equal(await page.locator('#hoTen').inputValue(),source.ho_ten);
  assert.equal(await page.locator('#chucVuCu').inputValue(),source.chuc_vu_cu);
  assert.equal(await page.locator('#chucVuMoi').inputValue(),source.chuc_vu_moi);
  assert.equal(await page.locator('#ngayDieuChuyen').inputValue(),localDate(source.ngay_hieu_luc));
  // Signing-date review: the stored original framed on the located header line.
  await page.waitForFunction(()=>{const s=document.getElementById('signingStatus').textContent;return s&&!s.startsWith('Đang');},null,{timeout:60000});
  assert.equal(await page.locator('#signingPanel').isVisible(),true);
  const signing=await page.evaluate(()=>{const image=document.getElementById('signingImage'),viewport=document.getElementById('signingViewport');
   return {located:viewport.dataset.located,src:image.getAttribute('src'),natural:[image.naturalWidth,image.naturalHeight],scale:new DOMMatrix(getComputedStyle(image).transform).a,
    viewport:[viewport.clientWidth,viewport.clientHeight]};});
  assert.equal(signing.located,'true');
  assert.match(signing.src,/^\/api\/documents\/[0-9a-f-]+\/image$/);
  assert(signing.natural[0]>0&&signing.scale>Math.min(signing.viewport[0]/signing.natural[0],signing.viewport[1]/signing.natural[1])*2);
  await page.locator('#signingViewport').screenshot({path:path.join(directory,'signing-'+filename+'.private.png')});
  await page.locator('#signingZoomIn').click();
  await page.locator('#signingWhole').click();
  await page.locator('#signingFit').click();
  // v0.5.8: no signing-date input. Handwritten digits are never filled; the
  // reviewer saves with the effective date and the workbook uses it for NGÀY KÝ.
  assert.equal(await page.locator('#ngayKy').isVisible(),false);
  assert.equal(await page.locator('#soQuyetDinh').count(),0);
  assert.match(await page.locator('#signingValue').textContent(),/^(Chưa đọc được ngày ký|Ngày ký OCR đã đọc)/);
  const saved=page.waitForResponse(response=>response.request().method()==='PATCH'&&/\/api\/documents\/[^/]+$/.test(new URL(response.url()).pathname));
  await page.locator('#saveBtn').click();
  const patch=await saved;
  assert.equal('ngay_ky' in patch.request().postDataJSON(),false);
  const document_=(await patch.json()).document;
  assert.equal(document_.status,'VERIFIED');
  assert(document_.ngay_ky===null||document_.ngay_ky===source.ngay_ky);
  assert.equal(document_.ngay_hieu_luc,source.ngay_hieu_luc);
  await page.waitForFunction(()=>document.getElementById('resultStatus').textContent==='Đã xác nhận');
  const stored=await (await context.request.get(base+'/api/documents/'+document_.id)).json();
  assert.equal(stored.document.ngay_ky,document_.ngay_ky);
  assert.equal(stored.document.ngay_hieu_luc,source.ngay_hieu_luc);
  signingEvidence[filename]={located:true,scale:Number(signing.scale.toFixed(3)),saved_matches_label:true,signing_read:document_.ngay_ky!==null};
 }
 // Kiêm nhiệm: OCR fields shown in their own form; the reviewer corrects and saves.
 const concurrent=concurrentLabels['Kiem_nhiem_1.jpg'];
 await page.getByRole('button',{name:'Mở hồ sơ Kiem_nhiem_1.jpg'}).click();
 await page.waitForFunction(()=>document.getElementById('fieldsTitle').textContent==='Thông tin kiêm nhiệm'&&!document.getElementById('saveBtn').disabled);
 assert.equal(await page.locator('#chucVuLabel').textContent(),'CHỨC VỤ HIỆN TẠI');
 assert.equal(await page.locator('#chucVuMoi').isVisible(),false);
 assert.equal(await page.locator('#gradePanel').isVisible(),false);
 assert.equal(await page.locator('#hoTen').inputValue(),concurrent.ho_ten);
 assert.equal(await page.locator('#chucVu').inputValue(),concurrent.chuc_vu_hien_tai);
 assert.equal(await page.locator('#chucVuKiemNhiem').inputValue(),concurrent.chuc_vu_kiem_nhiem);
 assert.equal(await page.locator('#ngayDieuChuyen').inputValue(),localDate(concurrent.ngay_hieu_luc));
 assert.equal(await page.locator('#emailKiemNhiem').inputValue(),concurrent.email);
 assert.match(await page.locator('#classificationInfo').textContent(),/Bằng chứng: tiêu đề/);
 assert.equal(await page.locator('#resultStatus').textContent()==='Đã xác nhận',false);
 await page.locator('#congTrinhCu').fill(concurrent.cong_trinh_hien_tai);
 await page.locator('#congTrinhKiemNhiem').fill(concurrent.cong_trinh_kiem_nhiem);
 const concurrentSave=page.waitForResponse(response=>response.request().method()==='PATCH'&&/\/api\/documents\/[^/]+$/.test(new URL(response.url()).pathname));
 await page.locator('#saveBtn').click();
 const concurrentDoc=(await (await concurrentSave).json()).document;
 assert.equal(concurrentDoc.status,'VERIFIED');
 for(const [key,label] of [['ho_ten','ho_ten'],['chuc_vu','chuc_vu_hien_tai'],['cong_trinh_hien_tai','cong_trinh_hien_tai'],['chuc_vu_kiem_nhiem','chuc_vu_kiem_nhiem'],['cong_trinh_kiem_nhiem','cong_trinh_kiem_nhiem'],['ngay_hieu_luc','ngay_hieu_luc'],['so_dien_thoai','so_dien_thoai'],['email','email']])
  assert.equal((await (await context.request.get(base+'/api/documents/'+concurrentDoc.id)).json()).document[key],concurrent[label],key);
 await page.waitForFunction(()=>document.getElementById('resultStatus').textContent==='Đã xác nhận');
 const exportResponse=await context.request.get(base+'/api/export.xlsx');
 assert.equal(exportResponse.status(),200);
 await fs.writeFile(path.join(directory,'appointment-batch.xlsx'),await exportResponse.body());
 await page.setViewportSize({width:390,height:844});
 assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
 page.signingEvidence=signingEvidence;
 return Math.round(performance.now()-started);
}

async function batchPickerEvidence(page, context, base, directory, marker) {
 const synthetic=await fs.readFile(path.join(directory,'synthetic.png'));
 const sample=i=>({name:'minh-hoa-'+i+'.png',mimeType:'image/png',buffer:Buffer.concat([synthetic,Buffer.from(marker+i)])});
 const browse=page.locator('#browseBtn'), rows=page.locator('#batchItems > li');
 const screenshot=name=>page.locator('#uploadCard').screenshot({path:path.join(directory,name+'.png')});
 const choose=async files=>{
  const [picker]=await Promise.all([page.waitForEvent('filechooser'),browse.click()]);
  assert(picker.isMultiple());
  await picker.setFiles(files);
 };
 const records=async()=> (await (await context.request.get(base+'/api/documents?state=all&limit=50')).json());
 const requests=[];
 const recordRequest=request=>{
  if(request.method()==='POST' && request.url()===base+'/api/documents') requests.push(request);
 };
 const clear=async()=>{
  await page.locator('#clearBatch').click();
  await page.locator('#batchPanel').waitFor({state:'hidden'});
 };
 const before=(await records()).total;
 await clear();
 await screenshot('A-empty');
 const five=Array.from({length:5},(_,i)=>sample(i+1));
 await choose(five);
 assert.equal(await browse.textContent(),'Thêm ảnh');
 assert.equal(await rows.count(),5);
 await page.locator('#batchItems img:not([hidden])').nth(4).waitFor();
 await screenshot('B-five');
 const fifteen=[...five,...Array.from({length:10},(_,i)=>sample(i+6))];
 await choose(fifteen.slice(5));
 const filenames=await rows.locator('strong').allTextContents();
 assert.deepEqual(filenames,fifteen.map(file=>file.name));
 assert.equal(await rows.locator('.batch-size').count(),15);
 await screenshot('C-fifteen');
 const submit=page.getByRole('button',{name:'Nhận diện tất cả 15 ảnh'});
 await submit.screenshot({path:path.join(directory,'D-recognize-fifteen.png')});
 const started=performance.now();
 page.on('request',recordRequest);
 await submit.click();
 await page.locator('#batchItems [data-batch-state="PROCESSING"]').first().waitFor();
 assert(await page.locator('#uploadProgress').isVisible());
 await screenshot('E-processing');
 await page.getByText('Đã xử lý 15 tệp. Mở được 15 hồ sơ, 0 tệp lỗi.').waitFor();
 const fifteenMs=Math.round(performance.now()-started);
 await screenshot('F-results');
 assert.equal(requests.length,15);
 assert.equal(await rows.locator('[data-batch-op="open"]').count(),15);
 let after=await records();
 assert.equal(after.total,before+15);
 const fileByName=new Map(fifteen.map(file=>[file.name,file.buffer]));
 const saved=after.documents.filter(record=>fileByName.has(record.filename));
 assert.equal(new Set(saved.map(record=>record.id)).size,15);
 assert(saved.every(record=>record.document_type==='NEW_EMPLOYEE'));
 for (const record of saved) {
  const original=await context.request.get(base+record.image_url);
  assert(original.ok());
  assert((await original.body()).equals(fileByName.get(record.filename)));
 }
 await clear();
 await context.grantPermissions(['clipboard-read','clipboard-write'],{origin:base});
 await page.locator('h1').click();
 await page.evaluate(()=>{
  window.trustedPasteCounts=[];
  document.addEventListener('paste',event=>{
   if(event.isTrusted) window.trustedPasteCounts.push(event.clipboardData.files.length);
  },true);
 });
 for(let n=1;n<=5;n++){
  const png=(await fs.readFile(path.join(directory,'clipboard-'+n+'.png'))).toString('base64');
  await page.evaluate(async base64=>{
   const image=new Blob([Uint8Array.from(atob(base64),c=>c.charCodeAt(0))],{type:'image/png'});
   await navigator.clipboard.write([new ClipboardItem({'image/png':image})]);
  },png);
  await page.keyboard.press('Control+V');
  await page.getByText('Đã thêm 1 ảnh. Tổng cộng '+n+' ảnh.',{exact:true}).waitFor();
  if([1,3,5].includes(n)){
   await page.locator('#batchItems img:not([hidden])').nth(n-1).waitFor();
   await screenshot('clipboard-'+n);
  }
 }
 assert.deepEqual(await page.evaluate(()=>window.trustedPasteCounts),[1,1,1,1,1]);
 assert.equal(await rows.count(),5);
 assert.equal(requests.length,15);
 const fiveStarted=performance.now();
 await page.getByRole('button',{name:'Nhận diện tất cả 5 ảnh'}).click();
 await page.getByText('Đã xử lý 5 tệp. Mở được 5 hồ sơ, 0 tệp lỗi.').waitFor();
 const fiveMs=Math.round(performance.now()-fiveStarted);
 page.off('request',recordRequest);
 assert.equal(requests.length,20);
 after=await records();
 assert.equal(after.total,before+20);
 await clear();
 await choose(Array.from({length:20},(_,i)=>sample(i+1)));
 assert.equal(await rows.count(),20);
 await screenshot('G-twenty');
 await choose([sample(21)]);
 await page.getByText('Mỗi lượt tối đa 20 ảnh. Hãy chia nhỏ danh sách.',{exact:true}).waitFor();
 assert.equal(await rows.count(),20);
 await clear();
 return {passed:true,fifteen_requests:15,fifteen_saved:15,five_requests:5,five_saved:5,
   milliseconds_fifteen:fifteenMs,milliseconds_five:fiveMs,native_multiple:true,
   trusted_ctrl_v_events:5};
}

async function batchRecoveryAndCapacity(page, context, base, directory, marker) {
 const fixtureRoot=path.resolve(__dirname,'../Data');
 const templates={};
 for(const [kind,name] of Object.entries({appointment:'bo_nhiem_1.jpg',transfer:'anh.jpg',employee:'chao_mung_5.jpg'})){
  templates[kind]=await fs.readFile(path.join(fixtureRoot,name));
 }
 const jpeg=(kind,name)=>({name,mimeType:'image/jpeg',buffer:Buffer.concat([templates[kind],Buffer.from(marker+name)])});
 const statuses=()=>page.locator('#batchItems > li [data-batch-state]').evaluateAll(nodes=>nodes.map(node=>node.dataset.batchState));
 const waitDone=rows=>page.waitForFunction(total=>document.querySelectorAll('#batchItems > li').length===total &&
   !document.querySelector('#batchItems [data-batch-state="PROCESSING"],#batchItems [data-batch-state="QUEUED"]'),rows);
 const count=async()=> (await (await context.request.get(base+'/api/documents?state=all')).json()).total;
 const startedCount=await count();
 assert.equal(startedCount,5);  // 4 document types from the mixed batch, incl. Kiêm nhiệm
 await page.setViewportSize({width:1366,height:900});
 await page.locator('#clearBatch').click();
 const input=page.locator('#fileInput');
 const first=jpeg('transfer','timeout.png'), second=jpeg('appointment','restart.jpg');
 first.name='timeout.jpg';
 await input.setInputFiles([first,second,jpeg('transfer','remove.jpg')]);
 await page.getByRole('button',{name:'Bỏ ảnh remove.jpg'}).click();
 assert.equal(await page.locator('#batchItems > li').count(),2);
 let timeoutInjected=false, restartInjected=false;
 let release;
 const held=new Promise(resolve=>{release=resolve;});
 await page.route('**/api/documents',async route=>{
  if(route.request().method()!=='POST') return route.continue();
  const name=/filename="([^"]+)"/.exec(route.request().postData())[1];
  if(name==='timeout.jpg'&&!timeoutInjected){timeoutInjected=true;return route.abort('timedout');}
  if(name==='restart.jpg'&&!restartInjected){
   restartInjected=true;
   const response=await route.fetch();
   assert.equal(response.status(),201);
   await fs.writeFile(path.join(directory,'restart.request'),marker,{flag:'wx'});
   await held;
   return route.abort().catch(()=>{});
  }
  return route.continue();
 });
 const elapsed=performance.now();
 await page.getByRole('button',{name:'Nhận diện tất cả 2 ảnh'}).click();
 const ready=path.join(directory,'restart.ready');
 const deadline=Date.now()+65000;
 while (true){
  try{assert.equal(await fs.readFile(ready,'utf8'),marker);break;}
  catch(error){if(error.code!=='ENOENT'||Date.now()>deadline) throw error;await new Promise(resolve=>setTimeout(resolve,150));}
 }
 const recoveryLookup=page.waitForResponse(response=>response.url().endsWith('/api/uploads/lookup')&&response.ok());
 try{await page.reload();}finally{release();}
 await recoveryLookup;
 await page.getByText('Đã khôi phục hồ sơ từ PostgreSQL.',{exact:true}).waitFor();
 assert.equal(await count(),startedCount+1);
 // v0.5.8: the appointment copy no longer needs review for an unread handwritten signing date.
 assert.deepEqual(await statuses(),['FAILED','SUCCESS']);
 await page.getByRole('button',{name:'Thử lại timeout.jpg'}).click();
 await waitDone(2);
 assert.equal(await count(),startedCount+2);
 assert.equal(await page.getByRole('button',{name:'Mở hồ sơ restart.jpg'}).count(),1);
 const twoMs=Math.round(performance.now()-elapsed);
 await page.reload();
 await page.getByText(/Đã khôi phục danh sách/).waitFor();
 assert.equal(await page.locator('#batchItems [data-batch-op="open"]').count(),2);
 assert.equal(await count(),startedCount+2);

 await page.locator('#clearBatch').click();
 const white=Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAIAAACQd1PeAAAADElEQVR4nGP4//8/AAX+Av4N70a4AAAAAElFTkSuQmCC','base64');
 const large=[jpeg('appointment','large-appointment.jpg'),jpeg('employee','large-employee.jpg'),
   {name:'large-unknown.png',mimeType:'image/png',buffer:Buffer.concat([white,Buffer.from(marker)])},
   ...Array.from({length:17},(_,i)=>jpeg('transfer','large-'+i+'.jpg'))];
 assert.equal(new Set(large.map(file=>createHash('sha256').update(file.buffer).digest('hex'))).size,20);
 await input.setInputFiles(large);
 assert.equal(await page.locator('#batchItems > li').count(),20);
 const twentyStarted=performance.now();
 await page.getByRole('button',{name:'Nhận diện tất cả 20 ảnh'}).click();
 await waitDone(20);
 const twentyMs=Math.round(performance.now()-twentyStarted);
 assert.equal(await count(),startedCount+22);
 assert(!(await statuses()).some(state=>state==='FAILED'));
 const rows=page.locator('#batchItems > li');
 assert.match(await rows.nth(0).textContent(),/Bổ nhiệm/);
 assert.match(await rows.nth(1).textContent(),/Nhân viên mới/);
 assert.match(await rows.nth(2).textContent(),/Chưa xác định/);
 assert.match(await rows.nth(3).textContent(),/Điều chuyển/);
 await page.getByRole('button',{name:'Xác nhận loại large-unknown.png'}).click();
 await page.locator('#manualType').waitFor();
 assert.equal(await page.locator('#classifyBtn').isEnabled(),true);

 await page.locator('#clearBatch').click();
 await input.setInputFiles([{...large[3],name:'duplicate-first.jpg'},{...large[3],name:'duplicate-second.jpg'}]);
 await page.getByRole('button',{name:'Nhận diện tất cả 2 ảnh'}).click();
 await waitDone(2);
 assert.deepEqual(await statuses(),['DUPLICATE','DUPLICATE']);
 assert.equal(await count(),startedCount+22);
 return {passed:true,requests_for_failed_item_only:true,server_restart_reconciled_by_sha:true,
   completed_refresh:true,twenty_unique_images:true,duplicate_without_new_rows:true,
   milliseconds_two_with_restart_and_retry:twoMs,milliseconds_twenty:twentyMs};
}

(async()=>{
 const base=process.env.OCR_GRADE_TEST_URL, marker=process.env.OCR_GRADE_TEST_RUN;
 const url=new URL(base);
 assert.equal(url.hostname,'127.0.0.1');assert(+url.port>20000 && ![8000,8001,5432,5433].includes(+url.port));
 assert(/^[a-f0-9]{32}$/.test(marker));
 const directory=path.resolve(__dirname,'../.cache/grade-browser-'+marker);
 const browser=await chromium.launch({channel:process.env.BROWSER_CHANNEL||'msedge',headless:true});
 const report={passed:false,production_writes:false,browser:browser.version(),run_id:marker};
 try{
  const context=await browser.newContext({viewport:{width:1440,height:1000}});
  const page=await context.newPage(),errors=[];page.setDefaultTimeout(95000);
  page.on('pageerror',e=>errors.push(e.name));
  // Test-only diagnostics, written to the private report: API method/path/status
  // (ids masked), console errors and UI state at failure. No field values.
  const diagnostics={api:[],console:[]};report.diagnostics=diagnostics;
  page.on('console',m=>{if(['error','warning'].includes(m.type()))diagnostics.console.push(m.type()+': '+m.text().slice(0,200));});
  page.on('response',r=>{const u=new URL(r.url());if(u.pathname.startsWith('/api/'))diagnostics.api.push(r.request().method()+' '+u.pathname.replace(/[0-9a-f-]{36}/g,':id')+' '+r.status());});
  page.on('requestfailed',r=>diagnostics.api.push('FAILED '+r.method()+' '+new URL(r.url()).pathname.replace(/[0-9a-f-]{36}/g,':id')+' '+(r.failure()||{}).errorText));
  report.capture=async()=>{try{diagnostics.ui=await page.evaluate(()=>{const t=id=>document.getElementById(id)?.textContent?.slice(0,160)??null;const w=document.getElementById('workspace').dataset;
   return {gradeState:t('gradeState'),gradeHint:t('gradeHint'),resultStatus:t('resultStatus'),notice:t('notice'),workflow:w.workflowState,persistence:w.persistenceStatus,documentType:w.documentType,
    capBac:document.getElementById('capBac').value,saveDisabled:document.getElementById('saveBtn').disabled,dateError:t('dateError'),invalid:[...document.querySelectorAll('[aria-invalid=true]')].map(n=>n.id)};});}catch(e){diagnostics.ui_error=e.message;}};
  const empty=await context.request.get(base+'/api/documents?state=all');
  assert.equal((await empty.json()).total,0,'Only a new empty test database is allowed');
  await page.goto(base);await page.locator('#fileInput').setInputFiles(path.join(directory,'synthetic.png'));
  await page.locator('#submitBtn').click();
  await page.waitForFunction(()=>document.getElementById('workspace').dataset.documentType==='NEW_EMPLOYEE'&&!document.getElementById('saveBtn').disabled);
  await page.locator('#hoTen').fill('__GRADE_UI_TEST__');await page.locator('#chucVu').fill('Chỉ huy trưởng');
  await page.locator('#ngayDieuChuyen').fill('27/11/2026');
  // Wait for the re-typed title's suggestion to resolve, not only for the select
  // value: OCR already proposed 2D, and confirming while pending is refused.
  await page.waitForFunction(()=>document.getElementById('capBac').value==='2D'&&document.getElementById('gradeState').textContent==='Đề xuất tự động theo chức vụ — cần xác nhận');
  await page.locator('#confirmGradeBtn').click();
  await page.waitForFunction(()=>document.getElementById('gradeState').textContent.startsWith('Đã xác nhận lựa chọn'));await page.locator('#saveBtn').click();
  await page.waitForFunction(()=>document.getElementById('gradeState').textContent.startsWith('Đã xác nhận ·'));
  let records=(await (await context.request.get(base+'/api/documents?state=all')).json()).documents;
  assert.equal(records.length,1);let row=records[0];assert.equal(row.grade_status,'CONFIRMED');assert.equal(row.grade_source,'TITLE_MAPPING');assert.equal(row.cap_bac,'2D');
  const endpoint=base+'/api/documents/'+row.id;
  await fs.writeFile(path.join(directory,'confirmed.xlsx'),await (await context.request.get(base+'/api/export.xlsx')).body());
  await page.locator('#capBac').selectOption('6');await page.locator('#chucVu').fill('Chuyên viên chính QS');
  await page.waitForFunction(()=>document.getElementById('gradeHint').textContent.includes('Cấp 3B'));
  assert.equal(await page.locator('#capBac').inputValue(),'6');
  await page.locator('#confirmGradeBtn').click();await page.locator('#saveBtn').click();
  await page.waitForFunction(()=>document.getElementById('gradeState').textContent==='Đã xác nhận · MANUAL');
  await page.locator('[name="documentType"][value="NEW_EMPLOYEE"]').check();
  await page.waitForFunction(()=>document.querySelectorAll('#historyHead th').length===14);
  for(const [label,width,height] of [['desktop',1440,1000],['tablet',768,1024],['mobile',390,844]]){
   await page.setViewportSize({width,height});assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
   await page.locator('#resultCard').screenshot({path:path.join(directory,label+'.png')});
  }
  await page.setViewportSize({width:1440,height:1000});
  await page.locator('#revokeBtn').click();await page.locator('#confirmLifecycleBtn').click();
  assert.equal(await page.locator('#revokeReason').evaluate(n=>n.validity.valueMissing),true);
  await page.locator('#revokeReason').fill('Private browser test');await page.locator('#confirmLifecycleBtn').click();
  await page.waitForFunction(()=>document.getElementById('resultStatus').textContent==='Đã thu hồi');
  assert(await page.locator('#capBac').isDisabled());assert(await page.locator('#copyOneBtn').isDisabled());
  await fs.writeFile(path.join(directory,'revoked.xlsx'),await (await context.request.get(base+'/api/export.xlsx')).body());
  await page.locator('#fileInput').setInputFiles(path.join(directory,'synthetic.png'));await page.locator('#submitBtn').click();
  await page.waitForFunction(()=>document.getElementById('notice').textContent.includes('OCR không chạy lại'));
  await page.locator('#restoreBtn').click();await page.locator('#confirmLifecycleBtn').click();
  await page.waitForFunction(()=>document.getElementById('notice').textContent.includes('Đã khôi phục'));
  row=(await (await context.request.get(endpoint)).json()).document;
  assert.equal(row.cap_bac,'6');assert.equal(row.grade_source,'MANUAL');assert.equal(row.grade_status,'CONFIRMED');assert(!row.revoked_at);
  assert(row.grade_history.length>=2);assert.equal(row.lifecycle_history.length,2);
  const original=await (await context.request.get(endpoint+'/image')).body();
  assert.equal(createHash('sha256').update(original).digest('hex'),createHash('sha256').update(await fs.readFile(path.join(directory,'synthetic.png'))).digest('hex'));
  await page.locator('#revokeBtn').click();
  await page.locator('#revokeReason').fill('Private browser permanent delete test');
  await page.locator('#confirmLifecycleBtn').click();
  await page.waitForFunction(()=>document.getElementById('resultStatus').textContent==='Đã thu hồi');
  const secondImage=Buffer.concat([await fs.readFile(path.join(directory,'synthetic.png')), Buffer.from('private-bulk-second')]);
  const uploaded=await context.request.post(base+'/api/documents',{multipart:{file:{name:'synthetic-second.png',mimeType:'image/png',buffer:secondImage}}});
  assert.equal(uploaded.status(),201);
  const second=(await uploaded.json()).document;
  assert.notEqual(second.id,row.id);
  const secondRevoke=await context.request.post(base+`/api/documents/${second.id}/revoke`,{
    headers:{'X-OCR-Action':'confirm'},data:{reason:'Private second fixture'}});
  assert.equal(secondRevoke.status(),200);
  await page.locator('.segmented label:has(input[value="revoked"]) span').click();
  await page.waitForFunction(()=>document.querySelectorAll('[data-select-revoked]').length===2);
  await page.getByRole('checkbox',{name:'Chọn tất cả trên trang'}).check();
  await page.getByRole('button',{name:'Xóa hẳn 2 hồ sơ đã chọn'}).click();
  await page.getByRole('dialog',{name:'Xóa vĩnh viễn 2 hồ sơ?'}).waitFor();
  await page.setViewportSize({width:390,height:844});
  assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
  await page.locator('#permanentDeletePhrase').fill('XÓA');
  assert(await page.locator('#confirmPermanentDelete').isDisabled());
  await page.locator('#permanentDeletePhrase').fill('XÓA VĨNH VIỄN');
  const deleting=page.waitForResponse(res=>res.url().startsWith(base+'/api/permanent-deletions/batches/')&&res.url().endsWith('/commit'));
  await page.locator('#confirmPermanentDelete').click();
  const removed=await deleting;
  assert.equal(removed.status(),200);
  const batch=await removed.json();
  assert.equal(batch.deleted,2);
  assert.equal(batch.pending,0);
  assert.deepEqual(new Set(batch.results.map(job=>job.document_id)),new Set([row.id,second.id]));
  await page.waitForFunction(()=>document.querySelectorAll('#historyBody tr[data-index]').length===0);
  assert.equal((await context.request.get(endpoint+'/image')).status(),404);
  assert.equal((await context.request.get(base+`/api/documents/${second.id}/image`)).status(),404);
  if(process.env.OCR_APPOINTMENT_BATCH_TEST==='1'){
   report.milliseconds_five=await mixedAppointmentBatch(page,context,base,directory);
   report.real_mixed_batch_passed=true;
   report.signing_review=page.signingEvidence;
   report.batch_resilience=await batchRecoveryAndCapacity(page,context,base,directory,marker);
   report.batch_picker=await batchPickerEvidence(page,context,base,directory,marker);
  }
  assert.deepEqual(errors,[]);
  Object.assign(report,{passed:true,real_browser_api_postgres:true,upload_classification_ocr:true,grade_mapping_confirmation:true,manual_override_preserved:true,history_eight_columns:true,revoke_restore_duplicate:true,original_preserved_before_delete:true,anonymous_bulk_delete:true,responsive:true,console_errors:0});
 }catch(error){if(report.capture)await report.capture();throw error;}finally{delete report.capture;await browser.close();await fs.writeFile(path.join(directory,'browser.json'),JSON.stringify(report,null,2));}
 console.log(JSON.stringify(report));
})().catch(e=>{console.error(e.name+': '+e.message+'\n'+String(e.stack||'').split('\n').filter(l=>l.includes('verify_grade_browser')).join('\n'));process.exitCode=2;});
