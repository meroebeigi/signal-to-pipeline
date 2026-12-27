// Actual CRM browser assets and isolated campaign aggregate responses. Produces a labelled visualization.
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const {chromium}=require('playwright');
const reference=JSON.parse(fs.readFileSync(path.join(__dirname,'../analysis/results/v2/campaign-optimization/structural_reference.json'),'utf8'));
const workspace='00000000-0000-0000-0000-000000000001',brand='00000000-0000-0000-0000-000000000002',source='00000000-0000-0000-0000-000000000003';
async function main(){
 const browser=await chromium.launch({channel:'chrome',headless:true});
 try{
  const page=await browser.newPage({viewport:{width:1440,height:1000}}),errors=[];
  page.on('pageerror',e=>errors.push(e.message));const recommendations=structuredClone(reference.recommendations);
  await page.route('**/api/v2/**',async route=>{
   const url=new URL(route.request().url()),p=url.pathname;
   let body=[];
   if(p.endsWith('/auth/login'))body={access_token:'structural-test-token'};
   else if(p.endsWith('/auth/me'))body={email:'structural@example.test'};
   else if(p.endsWith('/workspaces'))body=[{id:workspace,name:'Campaign reference',organization_name:'Structural QA',role:'owner'}];
   else if(p.endsWith('/brands')&&!p.endsWith('/dashboard/brands'))body=[{id:brand,name:'Structural brand',default_currency:'EUR'}];
   else if(p.endsWith('/crm/sources'))body=[{id:source,source_id:'structural-source'}];
   else if(p.endsWith('/dashboard'))body={state:'awaiting_source',currency:'EUR',metrics:{},coverage:{},available_markets:[],monthly:[],pipeline:[],acquisition_sources:[],campaigns:[],partners:[],subscription_states:{},retention_priorities:{},abm_targets:{},icp_fit:{},source_count:0};
   else if(p.endsWith('/campaign-optimization/configuration'))body={provider:'groq',model:'openai/gpt-oss-20b'};
   else if(p.endsWith('/campaign-optimization/overview'))body=url.searchParams.get('market')==='DK'?reference.market_dk:reference.overview;
   else if(p.endsWith('/campaign-optimization/recommendations'))body=recommendations;
   else if(p.endsWith('/review')){const data=route.request().postDataJSON();recommendations[0].review={decision:data.decision,reason:data.reason,task_state:'open',task_due_at:'2026-02-10T12:00:00Z'};body=recommendations[0].review}
   else if(p.endsWith('/finish')){recommendations[0].review.task_state=route.request().postDataJSON().state;body=recommendations[0].review}
   await route.fulfill({status:200,contentType:'application/json',body:JSON.stringify(body)});
  });
  await page.goto(process.env.STP_UI_URL||'http://127.0.0.1:8000/crm/');
  await page.locator('#login-form input[name=email]').fill('structural@example.test');
  await page.locator('#login-form input[name=password]').fill('structural-test');
  await page.locator('#login-form button').click();
  await page.locator('nav [data-tab=campaignOptimization]').click();
  await page.getByText('Campaign prioritization',{exact:true}).waitFor({timeout:8000}).catch(async e=>{console.error((await page.locator("body").innerText()).slice(0,2000),errors);throw e});
  await page.locator('input[name=start]').fill('2026-01-01');await page.locator('input[name=end]').fill('2026-01-31');await page.getByRole('button',{name:'Apply filters'}).click();
  await page.getByRole('button',{name:'Structural campaign · targeting review'}).click();
  await page.getByRole('heading',{name:'Structural campaign · targeting review · analysis'}).waitFor();
  const kpi=label=>page.locator('.dash-metric').filter({has:page.getByText(label,{exact:true})}).locator('strong');
  assert.equal(await kpi('Booked-return proxy').textContent(),'-10%');assert.equal(await kpi('High ICP fit').textContent(),'4');
  await page.locator('select[name=market]').selectOption('DK');await page.getByRole('button',{name:'Apply filters'}).click();
  await page.waitForFunction(()=>[...document.querySelectorAll('.dash-metric')].some(x=>x.querySelector('span')?.textContent==='Booked-return proxy'&&x.querySelector('strong')?.textContent==='—'));
  await page.locator('select[name=market]').selectOption('');await page.getByRole('button',{name:'Apply filters'}).click();
  await page.waitForFunction(()=>[...document.querySelectorAll('.dash-metric')].some(x=>x.querySelector('span')?.textContent==='Booked-return proxy'&&x.querySelector('strong')?.textContent==='-10%'));
  await page.locator('form[data-campaign-form=review] input[name=reason]').fill('Reviewed isolated evidence');await page.locator('form[data-campaign-form=review] button').click();
  await page.getByText('Internal campaign task · open',{exact:false}).waitFor();
  assert(await page.locator('.dash-bar').count()>0);
  await page.evaluate(()=>{const label=document.createElement('div');label.className='notice';label.style.fontWeight='700';label.textContent='STRUCTURAL CALCULATION REFERENCE — isolated observations, not actual campaign results';document.querySelector('#body').prepend(label)});
  await page.screenshot({path:path.join(__dirname,'../analysis/results/v2/campaign-optimization/structural-campaign.png'),fullPage:true});
  await page.locator('form[data-campaign-form=finish] button').click();await page.getByText('Internal campaign task · completed',{exact:false}).waitFor();
  assert.deepEqual(errors,[]);console.log('Campaign UI passed: prioritization, comparative charts, market-cost suppression, approval and task completion; labelled visualization saved.');
 }finally{await browser.close()}
}
main().catch(e=>{console.error(e.message);process.exitCode=1});
