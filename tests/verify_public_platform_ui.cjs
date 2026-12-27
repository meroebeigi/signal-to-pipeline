const fs=require("node:fs");
const path=require("node:path");
const assert=require("node:assert/strict");
const {chromium}=require("playwright");
const root=path.join(__dirname,"../analysis/results/v2/public-platform-evaluation");
const report=JSON.parse(fs.readFileSync(path.join(root,"results.json"),"utf8"));
const cards=JSON.parse(fs.readFileSync(path.join(__dirname,"../models/v2/research-registry.json"),"utf8")).experiments;
async function main(){
 const browser=await chromium.launch({channel:"chrome",headless:true});
 try {
  const page=await browser.newPage({viewport:{width:1440,height:1000}});
  const errors=[];page.on("pageerror",error=>errors.push(error.message));
  const workspace="00000000-0000-0000-0000-000000000001";
  const experiment=cards.find(card=>card.id==="olist_observed_win");
  await page.route("**/api/v2/**",async route=>{
   const p=new URL(route.request().url()).pathname;
   if(p.endsWith("/chart"))return route.fulfill({status:200,contentType:"image/png",body:fs.readFileSync(path.join(__dirname,"..",experiment.chart.path))});
   let body=[];
   if(p.endsWith("/auth/login"))body={access_token:"test-only"};
   else if(p.endsWith("/auth/me"))body={email:"benchmark@example.test"};
   else if(p.endsWith("/workspaces"))body=[{id:workspace,name:"Historical Olist research",organization_name:"Benchmark QA",mode:"benchmark"}];
   else if(p.endsWith("/experiments"))body={role:"viewer",can_run:false,experiments:[{...experiment,explanations:[],authorization_ids:[],models:[],public_platform_evaluation:report.sources.olist_funnel}]};
   return route.fulfill({status:200,contentType:"application/json",body:JSON.stringify(body)});
  });
  await page.goto(process.env.STP_UI_URL||"http://127.0.0.1:8000/model-lab/");
  await page.locator("#login-form input[name=email]").fill("benchmark@example.test");
  await page.locator("#login-form input[name=password]").fill("test-only");
  await page.locator("#login-form button").click();
  const panel=page.locator("article").filter({has:page.getByRole("heading",{name:"Public business dataset evaluation"})});
  await panel.waitFor();
  assert(await panel.getByText("8,000",{exact:true}).isVisible());
  assert(await panel.getByText("690",{exact:true}).isVisible());
  assert(await panel.getByText("8.625%",{exact:true}).isVisible());
  assert(await panel.getByText("Unlinked lead dispositions are unknown",{exact:false}).isVisible());
  assert.deepEqual(errors,[]);
  await page.waitForFunction(()=>document.querySelector("#evaluation")?.naturalWidth>0);
  await page.screenshot({path:path.join(root,"model-lab-public-data.png"),fullPage:true});
  console.log("Public model lab UI passed: real aggregate counts, recorded link rate, source limitation and screenshot.");
 }finally{await browser.close()}
}
main().catch(e=>{console.error(e);process.exitCode=1});
