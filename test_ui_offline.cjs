// Optional Playwright smoke test: actual entry point, synthetic guide, isolated local memory.
const {chromium}=require('playwright')
const assert=require('node:assert/strict')
const {spawn}=require('node:child_process')
const {once}=require('node:events')
const py=`
import os, tempfile, sys
import library_web as w, library_bjtu as k, official
from test_release import page
from hashlib import sha256
with tempfile.TemporaryDirectory() as td:
    os.environ['LOCALAPPDATA']=td
    g=k.GUIDES['B13']
    g.update(length=len(g['summary']),sha256=sha256(g['summary'].encode()).hexdigest())
    def fixture(url):
        assert url==k.source('B13')['url']
        return page('B13')
    official.read=fixture
    sys.argv=['library_web.py','--no-open']
    w.main()
`
async function main(){
 const srv=spawn('python',['-B','-X','utf8','-u','-c',py],{windowsHide:true})
 const done=once(srv,'exit')
 let browser
 try {
  await Promise.race([once(srv.stdout,'data'),done.then(()=>{throw Error('test port unavailable')})])
  browser=await chromium.launch({channel:'chrome',headless:true})
  const p=await browser.newPage({viewport:{width:390,height:844}})
  const external=[],errors=[]
  p.on('request',r=>{if(!r.url().startsWith('http://127.0.0.1:8764/'))external.push(r.url())})
  p.on('pageerror',e=>errors.push(e.message))
  await p.goto('http://127.0.0.1:8764/')
  await p.click('#launch'); await p.click('#readerPanel summary')
  await p.check('#useMemory'); await p.fill('#q','图书如何续借？'); await p.check('#consent'); await p.click('#ask')
  await p.waitForFunction(()=>document.querySelector('#readerState').textContent.includes('最近：')&&!document.querySelector('#readerState').textContent.includes('最近：暂无'))
  assert.match(await p.innerText('#answer'),/30 天/)
  assert.match(await p.getAttribute('#source','href'),/^https:\/\/lib\.bjtu\.edu\.cn\//)
  await p.click('#saveGuide');await p.locator('#readerState button').first().waitFor()
  await p.reload();await p.click('#launch');await p.click('#readerPanel summary');await p.check('#useMemory')
  await p.locator('#readerState button').first().waitFor()
  await p.locator('#readerState button').first().click();await p.waitForFunction(()=>!document.querySelector('#readerState button'))
  assert.deepEqual(external,[]);assert.deepEqual(errors,[])
  console.log('PASS offline browser: local search, citation, opt-in history, bookmark, reload, delete')
 }finally{if(browser)await browser.close();srv.kill();await done}
}
main().catch(e=>{console.error(e);process.exitCode=1})
