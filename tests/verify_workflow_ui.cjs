// Headless visual editor smoke test: mock only API responses, serve actual CRM assets.
const assert = require('node:assert/strict');
const { chromium } = require('playwright');
const workspace = '00000000-0000-0000-0000-000000000001';
const brand = '00000000-0000-0000-0000-000000000002';
const source = '00000000-0000-0000-0000-000000000003';
const event = '00000000-0000-0000-0000-000000000004';
const versions = [], runs = [];
async function main() {
  const browser = await chromium.launch({channel:'chrome',headless:true});
  try {
    const page = await browser.newPage({viewport:{width:1440,height:1000}});
    const errors = [];
    page.on('pageerror', e => errors.push(e.message));
    await page.route('**/api/v2/**', async route => {
      const req=route.request(), url=new URL(req.url()), path=url.pathname, method=req.method();
      let body=[];
      if(path.endsWith('/auth/login')) body={access_token:'structural-test-token'};
      else if(path.endsWith('/auth/me')) body={email:'structural@example.test'};
      else if(path.endsWith('/workspaces')) body=[{id:workspace,name:'Structure',organization_name:'Test',role:'owner'}];
      else if(path.endsWith('/brands')) body=[{id:brand,name:'Test brand',default_currency:'EUR'}];
      else if(path.endsWith('/crm/sources')) body=[{id:source,source_id:'structural-source'}];
      else if(path.endsWith('/workflows/configuration')) body={provider:'groq',model:'openai/gpt-oss-20b',triggers:['meeting_held','support_request'],channels:['email'],tasks:['review_data','review_retention','review_customer_needs'],condition_fields:{'permission.email':'boolean',retention_priority:'string'},operators:['eq','exists'],stages:[]};
      else if(path.endsWith('/workflows/triggers')) body=[{id:event,event_type:'meeting_held',account_name:'Structural account',occurred_at:'2026-01-01T10:00:00Z'}];
      else if(path.endsWith('/workflows/versions')&&method==='POST') {const data=req.postDataJSON();assert.equal(data.graph.nodes.length,6);body={id:data.request_id,name:data.name,version:1,graph:data.graph,decision:null};versions.unshift(body);}
      else if(path.endsWith('/workflows/versions')) body=versions;
      else if(path.endsWith('/dry-run')) {const data=req.postDataJSON();assert.equal(data.trigger_event_id,event);body={id:data.request_id,state:'completed',steps:[{node_key:'start',operation:'trigger',outcome:{status:'preview'}}]};runs.unshift(body);}
      else if(path.endsWith('/runs')) body=runs;
      else if(path.endsWith('/review')) {versions[0].decision=req.postDataJSON().decision;body={decision:versions[0].decision};}
      await route.fulfill({status:200,contentType:'application/json',body:JSON.stringify(body)});
    });
    await page.goto(process.env.STP_UI_URL||'http://127.0.0.1:8000/crm/');
    await page.locator('#login-form input[name=email]').fill('structural@example.test');
    await page.locator('#login-form input[name=password]').fill('structural-test');
    await page.locator('#login-form button').click();
    await page.locator('nav [data-tab=workflows]').click();
    await page.locator('#wf-canvas [data-wf-node=start]').waitFor();
    assert.equal(await page.locator('.wf-node').count(),6);
    const card=page.locator('#wf-canvas [data-wf-node=start]');
    const before=await card.boundingBox();
    await page.mouse.move(before.x+30,before.y+20);await page.mouse.down();await page.mouse.move(before.x+70,before.y+50,{steps:5});await page.mouse.up();
    const after=await card.boundingBox();assert(after.x>before.x+20,'node did not drag');
    await page.locator('[data-wf-add=delay]').click();assert.equal(await page.locator('.wf-node').count(),7);
    await page.locator('form[data-workflow-form=remove-node] button').click();assert.equal(await page.locator('.wf-node').count(),6);
    await page.locator('form[data-workflow-form=save] button').click();
    await page.locator('form[data-workflow-form=dry] button').waitFor();
    await page.locator('form[data-workflow-form=dry] button').click();
    await page.getByText('Dry run',{exact:false}).last().waitFor();
    await page.locator('form[data-workflow-form=review] button').click();
    await page.locator('article').filter({hasText:'Release review'}).getByText('approved',{exact:true}).waitFor();
    assert.deepEqual(errors,[]);
    console.log('Workflow UI passed: template canvas, drag, add/remove, save, dry-run, review; no browser errors.');
  } finally {await browser.close()}
}
main().catch(e=>{console.error(e.message);process.exitCode=1});
