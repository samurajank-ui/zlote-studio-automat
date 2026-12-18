const {chromium}=require('playwright');
(async()=>{const [src,out,foot]=process.argv.slice(2);const b=await chromium.launch();const p=await b.newPage();
await p.goto('file://'+src,{waitUntil:'load'});await p.evaluate(()=>document.fonts.ready);
const o={path:out,preferCSSPageSize:true,printBackground:true};
if(foot){o.displayHeaderFooter=true;o.headerTemplate='<span></span>';o.footerTemplate=foot}
await p.pdf(o);await b.close()})();
