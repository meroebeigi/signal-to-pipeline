// Actual CRM browser assets, isolated structural reporting responses, and a labelled visualization.
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const {chromium}=require('playwright');
const reference=JSON.parse(fs.readFileSync(path.join(__dirname,'../analysis/results/v2/dashboards/structural_reference.json'),'utf8'));
const workspace='00000000-0000-0000-0000-000000000001',brand='00000000-0000-0000-0000-000000000002',source='00000000-0000-0000-0000-000000000003';
async function main(){
 const browser=await chromium.launch({channel:'chrome',headless:true});
 try{
  const page=await browser.newPage({viewport:{width:1440,height:1000}}),errors=[];
  page.on('pageerror',e=>errors.push(e.message));
  await page.route('**/api/v2/**',async route=>{
   const url=new URL(route.request().url()),p=url.pathname;
   const d=url.searchParams.get('market')==='DK'?reference.market_dk:reference.dashboard;
   let body=[];
   if(p.endsWith('/auth/login'))body={access_token:'structural-test-token'};
   else if(p.endsWith('/auth/me'))body={email:'structural@example.test'};
   else if(p.endsWith('/workspaces'))body=[{id:workspace,name:'Reporting reference',organization_name:'Structural QA',role:'owner'}];
   else if(p.endsWith('/brands')&&!p.endsWith('/dashboard/brands'))body=[{id:brand,name:'Structural brand',default_currency:'EUR'}];
   else if(p.endsWith('/crm/sources'))body=[{id:source,source_id:'structural-source'}];
   else if(p.endsWith('/dashboard/brands'))body=[{id:brand,name:'Structural brand',state:d.state,currency:d.currency,metrics:d.metrics}];
   else if(p.endsWith('/dashboard'))body=d;
   await route.fulfill({status:200,contentType:'application/json',body:JSON.stringify(body)});
  });
  await page.goto(process.env.STP_UI_URL||'http://127.0.0.1:8000/crm/');
  await page.locator('#login-form input[name=email]').fill('structural@example.test');
  await page.locator('#login-form input[name=password]').fill('structural-test');
  await page.locator('#login-form button').click();
  await page.locator('.dash-metric').first().waitFor();
  const kpi=label=>page.locator('.dash-metric').filter({has:page.getByText(label,{exact:true})}).locator('strong');
  assert.equal(await kpi('Booked won value').textContent(),'€1,500.00');
  assert.equal(await kpi('Net recorded cash').textContent(),'€900.00');
  assert.equal(await kpi('Win rate').textContent(),'50%');
  await page.locator('input[name=start]').fill('2026-01-01');await page.locator('input[name=end]').fill('2026-01-31');
  await page.locator('select[name=market]').selectOption('DK');await page.getByRole('button',{name:'Apply filters'}).click();
  await page.waitForFunction(()=>[...document.querySelectorAll('.dash-metric')].some(x=>x.querySelector('span')?.textContent==='Observed spend'&&x.querySelector('strong')?.textContent==='—'));
  assert.equal(await kpi('New CRM accounts').textContent(),'2');
  await page.locator('select[name=market]').selectOption('');await page.getByRole('button',{name:'Apply filters'}).click();
  await page.waitForFunction(()=>[...document.querySelectorAll('.dash-metric')].some(x=>x.querySelector('span')?.textContent==='Observed spend'&&x.querySelector('strong')?.textContent==='€300.00'));
  assert.equal(await kpi('New CRM accounts').textContent(),'3');
  assert(await page.locator('.dash-bar').count()>0);assert(await page.locator('.dash-month').count()>0);
  await page.evaluate(()=>{const label=document.createElement('div');label.className='notice';label.style.fontWeight='700';label.textContent='STRUCTURAL CALCULATION REFERENCE — isolated test data, not actual customer results';document.querySelector('#body').prepend(label)});
  await page.screenshot({path:path.join(__dirname,'../analysis/results/v2/dashboards/structural-dashboard.png'),fullPage:true});
  assert.deepEqual(errors,[]);
  console.log('Dashboard UI passed: KPI currency formatting, period/market filters, charts, no browser errors; labelled visualization saved.');
 }finally{await browser.close()}
}
main().catch(e=>{console.error(e.message);process.exitCode=1});
