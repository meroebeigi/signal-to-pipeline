const assert=require("node:assert/strict");
const fs=require("node:fs");
const path=require("node:path");
const {chromium}=require("playwright");
const root=path.join(__dirname,"../analysis/results/v2/compatibility");
const registry=JSON.parse(fs.readFileSync(path.join(root,"registry-verification.json"),"utf8"));
const workspace="00000000-0000-0000-0000-000000000001",brand="00000000-0000-0000-0000-000000000002";
async function main(){
 const browser=await chromium.launch({channel:"chrome",headless:true});
 try{
  const page=await browser.newPage({viewport:{width:1440,height:1000}}),errors=[];
  page.on("pageerror",e=>errors.push(e.message));
  const result={registry,authorizations:{total:0,active:0,withheld:0},domains:["accounts","contacts","opportunities","feature_snapshots","model_versions","predictions","ai_runs"].map(domain=>({domain,total:0,compatible:0,withheld:0})),state:"awaiting_source",operational_prediction_count:0};
  await page.route("**/api/v2/**",async route=>{
   const p=new URL(route.request().url()).pathname;
   let body=[];
   if(p.endsWith("/auth/login"))body={access_token:"structural-token"};
   else if(p.endsWith("/auth/me"))body={email:"structural@example.test"};
   else if(p.endsWith("/workspaces"))body=[{id:workspace,name:"Compatibility reference",organization_name:"Structural QA",role:"owner"}];
   else if(p.endsWith("/brands"))body=[{id:brand,name:"Empty structural brand",default_currency:"EUR"}];
   else if(p.endsWith("/compatibility"))body=result;
   else if(p.endsWith("/dashboard"))body={state:"awaiting_source",currency:"EUR",metrics:{},coverage:{},available_markets:[],monthly:[],pipeline:[],acquisition_sources:[],campaigns:[],partners:[],subscription_states:{},retention_priorities:{},abm_targets:{},icp_fit:{},source_count:0};
   await route.fulfill({status:200,contentType:"application/json",body:JSON.stringify(body)});
  });
  await page.goto(process.env.STP_UI_URL||"http://127.0.0.1:8000/crm/");
  await page.locator("#login-form input[name=email]").fill("structural@example.test");
  await page.locator("#login-form input[name=password]").fill("structural-test");
  await page.locator("#login-form button").click();
  await page.locator("nav [data-tab=compatibility]").click();
  await page.getByText("Audited research sources",{exact:true}).waitFor();
  assert.equal(await page.locator(".dash-metric").count(),4);
  assert(await page.locator(".dash-bar").count()>=8);
  assert(await page.getByText("awaiting source",{exact:true}).isVisible());
  await page.evaluate(()=>{const label=document.createElement("div");label.className="notice";label.textContent="LOCAL AUDIT RESULTS + EMPTY STRUCTURAL WORKSPACE — no operational client data";document.querySelector("#body").prepend(label)});
  await page.screenshot({path:path.join(root,"compatibility-monitor.png"),fullPage:true});
  result.registry={state:"verification_required",summary:{},sources:[],experiments:[]};
  result.state="review_required";result.domains[0]={domain:"accounts",total:3,compatible:1,withheld:2};
  await page.locator("nav [data-tab=compatibility]").click();
  await page.getByText("verification required",{exact:true}).waitFor();
  assert(await page.getByText("review required",{exact:true}).isVisible());
  assert.deepEqual(errors,[]);
  console.log("Compatibility UI passed: audit charts, withheld and unavailable states, empty operational brand, stale audit and screenshot.");
 }finally{await browser.close()}
}
main().catch(e=>{console.error(e);process.exitCode=1});
