// Optional browser check. Only --live permits real public-page requests.
const {chromium} = require('playwright')
const assert = require('node:assert/strict')
const {spawn} = require('node:child_process')
const {once} = require('node:events')

async function test(){
  if (!process.argv.includes('--live')) throw Error('Review README before opting in with --live')
  const browser = await chromium.launch({channel:'chrome', headless:true})
  const server = spawn('python',['-B','-X','utf8','-u','library_web.py','--no-open'],{windowsHide:true})
  try {
    await Promise.race([once(server.stdout,'data'),once(server,'exit').then(()=>{throw Error('Server failed to start')})])
    const p = await browser.newPage({viewport:{width:1440,height:950}})
    p.setDefaultTimeout(40000)
    const errors = [], external = []
    let posts = 0
    p.on('pageerror',e=>errors.push(e.message))
    p.on('request',r=>{
      if (!r.url().startsWith('http://127.0.0.1:8764/')) external.push(r.url())
      if (r.method()==='POST') posts++
    })
    await p.goto('http://127.0.0.1:8764/')
    const go = async stats=>{
      await p.check(stats?'#permission':'#consent')
      await p.click(stats?'#refresh':'#ask')
      await p.waitForFunction(()=>!document.querySelector('#ask').disabled,null,{timeout:40000})
      assert.equal(await p.isChecked(stats?'#permission':'#consent'),false)
    }
    await p.click('#refresh')
    await p.fill('#search input','图书续借')
    await p.click('#search button')
    assert.equal(await p.inputValue('#q'),'图书续借')
    await p.click('#ask')
    assert.equal(posts,0)
    await go(false)
    assert.match(await p.innerText('#answer'),/30 天/,await p.innerText('article'))
    assert.match(await p.getAttribute('#source','href'),/^https:\/\/lib\.bjtu\.edu\.cn\//)
    assert.match(await p.innerText('#meta'),/抓取/)
    await p.keyboard.press('Escape')
    assert.equal(await p.isVisible('dialog'),false)
    await p.click('#launch')
    await p.click('[data-id=weihai]')
    await p.fill('#q','还有空座吗')
    await go(false)
    assert.equal(await p.innerText('#answer'),'未能查询到相关信息')
    await p.click('#close')
    await go(true)
    const [used,total]=(await p.innerText('#seats')).split(' / ').map(Number)
    assert.ok(total>0 && used>=0 && used<=total)
    assert.equal(await p.innerText('#diff'),String(total-used))
    console.log('Homepage',total,used,total-used,await p.innerText('#stamp'))
    await p.route('**/api/metrics',r=>r.abort())
    await go(true)
    assert.equal(await p.innerText('#diff'),'—')
    assert.equal(await p.innerText('#headSeats'),'— / —')
    await p.setViewportSize({width:375,height:812})
    await p.click('.quick button:first-child')
    assert.equal(await p.inputValue('#q'),'自习室开放时间')
    assert.equal(await p.evaluate(()=>document.documentElement.scrollWidth>innerWidth||document.querySelector('dialog').scrollWidth>document.querySelector('dialog').clientWidth),false)
    await p.route('**/ask',r=>r.abort())
    await go(false)
    assert.equal(await p.innerText('#answer'),'未能查询到相关信息')
    assert.equal(await p.isVisible('#source'),false)
    assert.deepEqual(errors,[])
    assert.deepEqual(external,[])
    console.log('PASS desktop, mobile, consent, floating panel, sources, failure handling, no browser requests to external origins')
  } finally {
    server.kill()
    await browser.close()
  }
}
test().catch(e=>{console.error(e);process.exitCode=1})

