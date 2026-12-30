const {chromium}=require('playwright-core'),path=require('path'),url=require('url')
;(async()=>{
 const browser=await chromium.launch({executablePath:require('os').homedir()+'/Library/Caches/ms-playwright/chromium_headless_shell-1259/chrome-headless-shell-mac-arm64/chrome-headless-shell',headless:true,args:['--enable-unsafe-swiftshader']})
 try{
 const page=await browser.newPage({viewport:{width:1280,height:860},reducedMotion:'reduce'})
 page.setDefaultTimeout(30000)
 page.on('console',m=>console.log('console',m.type(),m.text().slice(0,200)))
 page.on('pageerror',m=>console.log('ERROR',m.message))
 await page.goto(url.pathToFileURL(path.resolve('../../index.html')).href,{timeout:60000})
 const snap=async(name,delay=600)=>{await page.waitForTimeout(delay);await page.screenshot({path:name+'.jpg',quality:93});console.log(name,await page.locator('#yaw').innerText())}
 await page.locator('#status').waitFor({state:'hidden'})
 await snap('first2')
 await page.locator('[data-view=face]').click()
 await page.locator('#compare').click()
 await snap('face2')
 await page.locator('#compare').click()
 await page.locator('[data-angle="40"]').click()
 await snap('angle2')
 await page.locator('[data-view=full]').click()
 await page.locator('[data-angle="180"]').click()
 await snap('back2')
 }finally{await browser.close()}
})().catch(e=>{console.log(e);process.exitCode=1})
