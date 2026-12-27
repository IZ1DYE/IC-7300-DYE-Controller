// Offline browser regression. Run with Node, Playwright and Chromium.
// An optional first argument selects a local copy of the served HTML.
const {chromium} = require('playwright');
const assert = require('node:assert/strict');
const {execFileSync} = require('node:child_process');
const fs = require('node:fs');
const path = require('node:path');
const html = process.argv[2] ? fs.readFileSync(process.argv[2]) :
  execFileSync(process.env.PYTHON || 'python3', ['-B', '-c',
    "import runpy,sys;sys.stdout.buffer.write(runpy.run_path('ic7300-web.py')['PAGE'].encode())"
  ], {cwd: path.resolve(__dirname, '../app')});
const origin = 'http://controller.test';

(async()=>{
  const browser = await chromium.launch({executablePath:process.env.CHROME_PATH, headless:true});
  try {
    const page = await browser.newPage({viewport:{width:1280,height:920},serviceWorkers:'block'});
    const s = {mode:'CW', hz:3555000, transmitting:false, cwAfc:true, cwPitchHz:600,
      cwAi:true, cwAiActive:true, cwAiStatus:'running', cwSkimmer:false, cwWpm:24,
      messages:[], cwText:'CQ DE DEMO1A', strength:-42, filter:1, filterHz:1200};
    const steps=[], errors=[], otherPosts=[];
    let gate, release, fail=false;
    page.setDefaultTimeout(4500);
    page.on('pageerror', e=>errors.push(e.message));
    await page.route('**/*',async r=>{
      const request=r.request(), url=new URL(request.url());
      if(url.origin!==origin)return r.abort();
      if(request.method()==='POST'){
        if(url.pathname!=='/step'){otherPosts.push(url.pathname);return r.abort();}
        const {size,count}=request.postDataJSON();
        steps.push([size,count]);
        if(gate)await gate;
        if(fail)return r.fulfill({status:400,json:{message:'Offline test'}});
        s.hz+=size*count;
        if(s.rfHz!=null)s.rfHz+=size*count;
        return r.fulfill({json:{hz:s.hz,rfHz:s.rfHz??null,message:'OK'}});
      }
      if(url.pathname==='/')return r.fulfill({body:html,contentType:'text/html; charset=utf-8'});
      if(url.pathname==='/state')return r.fulfill({json:s});
      return r.fulfill({status:404,json:{}});
    });
    await page.goto(origin);
    const vfo=page.locator('#vfo'), selector=page.locator('#vfo-step');
    const digit=size=>vfo.locator('[data-vfo-step="'+size+'"]');
    const displayed=async text=>page.waitForFunction(t=>document.getElementById('vfo').textContent===t,text);
    const fresh=async()=>page.evaluate(()=>refresh());
    const idle=async()=>page.waitForFunction(()=>!radioBusy&&!pendingSteps.length);
    const notch=async (size,direction,expected)=>{
      const n=steps.length;
      await digit(size).hover();
      await page.mouse.wheel(0,-120*direction);
      await displayed(expected);
      await idle();
      assert.deepEqual(steps.slice(n),[[size,direction]]);
    };
    const shot=async label=>{
      if(process.env.VFO_SHOTS)await page.locator('.vfo-readout').screenshot({
        path:path.join(process.env.VFO_SHOTS,label+'.png')});
    };
    await displayed('3.555.00');
    assert.equal(await selector.inputValue(),'1000');
    if(process.argv.includes('--baseline')){
      const b=await vfo.boundingBox();
      await page.mouse.move(b.x+b.width*6.5/8,b.y+b.height/2);
      await page.mouse.wheel(0,-120);
      await displayed('3.556.00');
      assert.deepEqual(steps,[[1000,1]]);
      console.log('Baseline confirmed: 3.555.00 -> 3.556.00 (+1000 Hz)');
      await selector.selectOption('100');
      await page.mouse.wheel(0,-120);
      await displayed('3.556.10');
      await page.mouse.wheel(0,120);
      await displayed('3.556.00');
      assert.deepEqual(steps.slice(1),[[100,1],[100,-1]]);
      console.log('Original page with Step = 100 Hz: +100 Hz and -100 Hz OK');
      return;
    }
    await digit(100).hover();
    assert.equal(await page.locator('#vfo-wheel').innerText(),'±100 Hz');
    await shot('vfo-100hz');
    await notch(100,1,'3.555.10');
    await shot('vfo-100hz-up');
    await notch(100,-1,'3.555.00');
    await notch(100,-1,'3.554.90');
    await notch(100,1,'3.555.00');
    await notch(1000,1,'3.556.00');
    await notch(10,-1,'3.555.99');
    await notch(10000,1,'3.565.99');
    await notch(100000,1,'3.665.99');
    assert.equal(await selector.inputValue(),'1000');
    await page.locator('#vfo-up').click();
    await displayed('3.666.99');
    await selector.selectOption('100');
    await page.locator('#vfo-down').click();
    await displayed('3.666.89');
    await selector.selectOption('1');
    await displayed('3.666.890');
    await notch(1,-1,'3.666.889');
    await notch(1,1,'3.666.890');
    await selector.selectOption('100');
    await vfo.hover({position:{x:12,y:15}});
    await page.mouse.wheel(0,120);
    await displayed('3.666.79');
    await idle();
    assert.deepEqual(steps.at(-1),[100,-1]);
    await selector.selectOption('1000');
    await digit(100).click();
    await page.locator('#bands[open]').waitFor();
    await page.locator('#band-back').click();
    assert.equal(await page.locator('#cw-transcript').innerText(),s.cwText);
    console.log('OK: 100 Hz up/down and carry, 1 Hz to 100 kHz, selector, +/-, bands and CW');
    Object.assign(s,{hz:14060000,cwSkimmer:true,cwSkimmerRows:[]});
    await fresh();
    await notch(100,1,'14.060.10');
    Object.assign(s,{hz:28000000,rfHz:144075000});
    await fresh();
    await notch(100,-1,'144.074.90');
    for(const width of [1440,1024,901,768,480,390,320]){
      await page.setViewportSize({width,height:900});
      await digit(100).hover();
      const box=await vfo.boundingBox(), card=await page.locator('.vfo-readout').boundingBox();
      assert(box.x+box.width<=card.x+card.width,'VFO exceeds card at '+width);
      assert((await digit(100).boundingBox()).height>box.height/2,'Wrapped digits at '+width);
    }
    await page.setViewportSize({width:720,height:900});
    Object.assign(s,{hz:3555000,rfHz:null,cwSkimmer:false});
    await fresh();
    await notch(100,1,'3.555.10');
    await shot('vfo-compact');
    console.log('OK: two-digit MHz, Skimmer, transverter RF, narrow layout');
    const wheel=(size,deltaY,ctrlKey=false)=>digit(size).dispatchEvent('wheel',{deltaY,ctrlKey,cancelable:true});
    let start=steps.length;
    await wheel(100,0);
    await wheel(100,120,true);
    s.transmitting=true;
    await fresh();
    await wheel(100,120);
    assert.equal(await page.locator('#vfo-wheel').innerText(),'');
    s.transmitting=false;
    await fresh();
    assert.equal(await page.locator('#vfo-wheel').innerText(),'±100 Hz');
    for (const key of ['ft8TxBusy','mskTxBusy','js8TxBusy','antennaMeasuring','antennaComparing','swrScan']){
      s[key]=key==='swrScan'?{running:true,band:'40m',points:[]}:true;
      await fresh();
      assert.equal(await page.locator('#vfo-wheel').innerText(),'',key);
      await wheel(100,-120);
      delete s[key];
    }
    await fresh();
    assert.equal(steps.length,start);
    gate=new Promise(resolve=>{release=resolve;});
    try {
      for(const size of [100,100,100,1000,10])await wheel(size,-120);
    } finally {release();gate=null;}
    await displayed('3.556.41');
    await idle();
    assert.deepEqual(steps.slice(start),[[100,1],[100,2],[1000,1],[10,1]]);
    start=steps.length;
    fail=true;
    gate=new Promise(resolve=>{release=resolve;});
    try {
      await wheel(100,-120);
      await wheel(1000,120);
    } finally {release();gate=null;}
    await idle();
    assert.deepEqual(steps.slice(start),[[100,1]]);
    assert.deepEqual(otherPosts,[]);
    assert.deepEqual(errors,[]);
    console.log('OK: TX and antenna locks, Ctrl+wheel, queued mixed steps, command failure, no other POST');
  } finally {await browser.close();}
})().catch(err=>{console.error(err);process.exitCode=1;});
