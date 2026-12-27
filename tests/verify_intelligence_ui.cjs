// Actual CRM browser assets and isolated structural forecast/alert responses. Produces a labelled visualization.
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const {chromium}=require('playwright');
const reference=JSON.parse(fs.readFileSync(path.join(__dirname,'../analysis/results/v2/churn-forecast-intelligence/structural_reference.json'),'utf8'));
const workspace='00000000-0000-0000-0000-000000000001',brand='00000000-0000-0000-0000-000000000002',source='00000000-0000-0000-0000-000000000003';
async function main(){
 const browser=await chromium.launch({channel:'chrome',headless:true});
 try{
  const page=await browser.newPage({viewport:{width:1440,height:1000}}),errors=[];
  page.on('pageerror',e=>errors.push(e.message));
  const alerts=structuredClone(reference.alerts);
  await page.route('**/api/v2/**',async route=>{
   const url=new URL(route.request().url()),p=url.pathname;
   let body=[];
   if(p.endsWith('/auth/login'))body={access_token:'structural-test-token'};
   else if(p.endsWith('/auth/me'))body={email:'structural@example.test'};
   else if(p.endsWith('/workspaces'))body=[{id:workspace,name:'Intelligence reference',organization_name:'Structural QA',role:'owner'}];
   else if(p.endsWith('/brands')&&!p.endsWith('/dashboard/brands'))body=[{id:brand,name:'Structural brand',default_currency:'EUR'}];
   else if(p.endsWith('/crm/sources'))body=[{id:source,source_id:'structural-source'}];
   else if(p.endsWith('/dashboard'))body={state:'awaiting_source',currency:'EUR',metrics:{},coverage:{},available_markets:[],monthly:[],pipeline:[],acquisition_sources:[],campaigns:[],partners:[],subscription_states:{},retention_priorities:{},abm_targets:{},icp_fit:{},source_count:0};
   else if(p.endsWith('/intelligence/alerts/refresh'))body={created:0};
   else if(p.endsWith('/intelligence/alerts'))body=alerts;
   else if(p.endsWith('/review')){const data=route.request().postDataJSON();alerts[0].state=data.state;alerts[0].reason=data.reason;body=alerts[0]}
   else if(p.endsWith('/forecasts'))body=url.searchParams.get('market')==='DE'?reference.market_de:reference.forecasts;
   await route.fulfill({status:200,contentType:'application/json',body:JSON.stringify(body)});
  });
  await page.goto(process.env.STP_UI_URL||'http://127.0.0.1:8000/crm/');
  await page.locator('#login-form input[name=email]').fill('structural@example.test');
  await page.locator('#login-form input[name=password]').fill('structural-test');
  await page.locator('#login-form button').click();
  await page.locator('nav [data-tab=intelligence]').click();
  await page.locator('.forecast-chart').first().waitFor();
  assert.equal(await page.locator('.forecast-chart svg').count(),2);
  assert.equal(await page.locator('.forecast-chart polygon').count(),2);
  await page.getByRole('button',{name:'Refresh observed alerts'}).click();await page.getByText('0 new observed alerts recorded.').waitFor();
  const row=page.locator('tr').filter({hasText:'Structural paused account'});
  await row.locator('select[name=state]').selectOption('reviewed');await row.locator('input[name=reason]').fill('Structural reviewer checked observation');await row.getByRole('button',{name:'Record review'}).click();
  await page.getByText('Structural reviewer checked observation',{exact:true}).waitFor();
  await page.locator('select[name=market]').selectOption('DE');await page.getByRole('button',{name:'Apply',exact:true}).click();
  await page.getByText('No authorized closed-month financial observations.',{exact:true}).first().waitFor();
  assert.equal(await page.locator('.forecast-chart').count(),0);
  await page.locator('select[name=market]').selectOption('');await page.getByRole('button',{name:'Apply',exact:true}).click();await page.locator('.forecast-chart').first().waitFor();
  await page.evaluate(()=>{const label=document.createElement('div');label.className='notice';label.style.fontWeight='700';label.textContent='STRUCTURAL CALCULATION REFERENCE — isolated observations, not actual customer results';document.querySelector('#body').prepend(label)});
  await page.screenshot({path:path.join(__dirname,'../analysis/results/v2/churn-forecast-intelligence/structural-intelligence.png'),fullPage:true});
  assert.deepEqual(errors,[]);console.log('Intelligence UI passed: alert refresh/review, forecast lines and bands, market filter, no browser errors; labelled visualization saved.');
 }finally{await browser.close()}
}
main().catch(e=>{console.error(e.message);process.exitCode=1});
