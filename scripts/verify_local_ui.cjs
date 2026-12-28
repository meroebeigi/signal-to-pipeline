const fs=require("node:fs");
const path=require("node:path");
const assert=require("node:assert/strict");
const {chromium}=require("playwright");
const root=path.join(__dirname,"..");
const credentials=JSON.parse(fs.readFileSync(path.join(root,"data/processed/local-portfolio/credentials.json"),"utf8"));
const out=path.join(root,"analysis/results/v2/local-delivery");
const base="http://127.0.0.1:8000";
async function login(page,url){
    await page.goto(base+url);
    await page.locator("#login-form input[name=email]").fill(credentials.email);
    await page.locator("#login-form input[name=password]").fill(credentials.password);
    await page.locator("#login-form button").click();
    await page.locator("#workspace").waitFor({state:"visible"});
}
async function main(){
    fs.mkdirSync(out,{recursive:true});
    const browser=await chromium.launch({channel:"chrome",headless:true});
    try{
        const page=await browser.newPage({viewport:{width:1440,height:1000}}),errors=[];
        page.on("pageerror",error=>errors.push(error.message));
        await login(page,"/crm/");
        await page.getByText("Awaiting independently approved operational data source.",{exact:false}).waitFor();
        assert.equal(await page.locator("#work-select option").count(),1);
        assert.equal(await page.locator("#brand-select option").count(),1);
        await page.screenshot({path:path.join(out,"local-crm.png")});
        await page.locator("nav [data-tab=compatibility]").click();
        await page.getByRole("heading",{name:"Registry verification",exact:false}).waitFor();
        assert(await page.getByText("Verified model experiments",{exact:true}).isVisible());
        await page.screenshot({path:path.join(out,"local-compatibility.png")});
        await page.locator("#logout").click();
        await page.locator("#login").waitFor({state:"visible"});
        await login(page,"/model-lab/");
        assert.equal(await page.locator("#work-select option").count(),7);
        const value=await page.locator("#work-select option").filter({hasText:"Telecom churn research"}).getAttribute("value");
        await page.locator("#work-select").selectOption(value);
        await page.getByRole("heading",{name:"Iranian telecom churn",exact:true}).waitFor();
        await page.waitForFunction(()=>document.querySelector("#evaluation")?.naturalWidth>0);
        await page.screenshot({path:path.join(out,"local-model-lab.png")});
        await page.locator("#logout").click();
        await page.locator("#login").waitFor({state:"visible"});
        assert.deepEqual(errors,[]);
        fs.writeFileSync(path.join(out,"live-browser-verification.json"),JSON.stringify({
            scope:"Actual local browser with provisioned private research login",
            crm_workspace_selection:"passed",crm_empty_state:"passed",compatibility_monitor:"passed",
            model_lab_workspace_selection:"passed",model_lab_evaluation_chart:"passed",logout:"passed",
            browser_errors:errors.length,screenshots:3
        },null,2)+"\n");
        console.log("Actual local CRM, compatibility monitor, Model Lab, login and logout passed. Three screenshots saved.");
    }finally{await browser.close()}
}
main().catch(error=>{console.error(error.message);process.exitCode=1});
