// Shared by the settings page and the one-card loopback page.
// The deadline comes from the issuing process. Rendering never starts a new minute.
const timedCards = (() => {
  function node(tag, cls, text) {
    const el = document.createElement(tag)
    if (cls) el.className = cls
    if (text) el.textContent = text
    return el
  }

  function styles() {
    if (document.getElementById('ao-card-style')) return
    const style = node('style')
    style.id = 'ao-card-style'
    style.textContent = `
.ao-picker {
  color-scheme:light; --bg:#f4f7fa; --panel:#fff; --ink:#182747; --note:#53627b; --line:#adbbcf;
  --accent:#354ac0; --tint:#edf0ff; --edge:#dae2ee; --brand:#22469a;
  margin:0 auto; max-width:680px; color:var(--ink); background:var(--bg);
  padding:32px 16px; font:1rem/1.5 system-ui,"Microsoft YaHei",sans-serif;
}
@media(prefers-color-scheme:dark) {
  .ao-picker {color-scheme:dark; --bg:#1d1d25; --panel:#272832; --ink:#f4f4fb; --note:#bec1d2;
    --line:#656678; --accent:#b8bcff; --tint:#373752; --edge:#40414e; --brand:#86eddb}
}
.ao-picker #note {overflow-wrap:anywhere; text-align:center}
.ao-card-stack {position:fixed; inset:auto max(16px,env(safe-area-inset-right)) max(16px,env(safe-area-inset-bottom)) auto;
  z-index:100; width:min(30rem,calc(100vw - 32px)); max-height:calc(100dvh - 32px);
  overflow:auto; overscroll-behavior:contain; border-radius:18px; box-shadow:0 12px 44px #06143530}
.ao-card-stack:empty {display:none}
.ao-card-stack > * + * {margin-top:8px}
.ao-prompt,.ao-result {color:var(--ink); background:var(--panel); border:1px solid var(--edge);
  border-radius:18px; padding:16px; overflow-wrap:anywhere; font:1rem/1.5 system-ui,"Microsoft YaHei",sans-serif}
.ao-prompt * {box-sizing:border-box}
.ao-prompt .ao-heading,.ao-prompt .ao-bar {display:flex; justify-content:space-between; align-items:center; gap:8px; flex-wrap:wrap}
.ao-prompt .ao-heading h1,.ao-prompt .ao-heading h2 {margin:0; color:inherit; font-size:1.125rem; font-weight:650}
.ao-prompt .ao-tag {color:var(--note); font:500 .875rem/1.5 "Cascadia Mono",monospace}
.ao-prompt .ao-timer {font-weight:600; font-size:.9375rem; color:var(--brand); font-variant-numeric:tabular-nums}
.ao-prompt .ao-help {margin:8px 0; font-size:.9375rem; line-height:1.5; color:var(--note); white-space:pre-wrap}
.ao-prompt .ao-help:empty {display:none}
.ao-prompt .ao-list {display:grid; gap:4px; margin:12px -4px; padding:4px; max-height:min(46dvh,26rem);
  overflow:auto; scrollbar-gutter:stable; overscroll-behavior:contain}
.ao-prompt .ao-list button,.ao-prompt .ao-list label,.ao-prompt .ao-bar button {
  font:inherit; color:inherit; text-align:start; background:transparent; margin:0; padding:8px 12px;
  min-height:44px; min-width:0; border:1px solid var(--line); border-radius:12px; cursor:pointer; overflow-wrap:anywhere}
.ao-prompt .ao-list button strong {display:block}
.ao-prompt .ao-list label {display:flex; align-items:center; gap:12px; border-color:transparent}
.ao-prompt input[type=radio] {margin:0; flex:0 0 18px; width:18px; height:18px; min-height:18px; accent-color:var(--accent)}
.ao-prompt .ao-list label:has(input:checked),.ao-prompt .ao-list label:hover,.ao-prompt button:hover:enabled {
  border-color:var(--accent); background:var(--tint)}
.ao-prompt button:focus-visible,.ao-prompt label:has(input:focus-visible) {outline:3px solid var(--accent); outline-offset:1px}
.ao-prompt .ao-bar .ao-confirm {margin-inline-start:auto; background:var(--accent); color:var(--panel); border-color:var(--accent); font-weight:600}
.ao-prompt .ao-bar .ao-confirm:hover:enabled {background:var(--accent); color:var(--panel); filter:brightness(1.07)}
.ao-prompt button:active:enabled {filter:brightness(.94)}
.ao-prompt :disabled {cursor:default; opacity:.55}
.ao-prompt .ao-body[hidden] {display:none}
@media(max-width:440px) {
  .ao-picker {padding:16px}
  .ao-prompt .ao-list {max-height:36dvh; scrollbar-gutter:auto}
  .ao-prompt .ao-list label {padding:8px; gap:8px}
}
@media(forced-colors:active) {.ao-prompt button:focus-visible {outline-color:Highlight}}
`
    document.head.append(style)
  }

  function display(parent, data, send, embedded=false) {
    const tr = (zh, en) => data.english ? en : zh
    const started = performance.now()
    const left = () => Math.min(data.expiresAt - Date.now(), data.remaining - (performance.now() - started))
    const card = node('article','ao-prompt')
    card.lang = tr('zh-CN','en')
    const head = node('div','ao-heading')
    const heading = data.approval ? '确认发送给外部服务' : tr('选择协作卡片','Choose a collaboration card')
    const title = node(embedded ? 'h2':'h1', '', heading)
    card.setAttribute('aria-label',heading + (data.id ? ' #' + data.id.slice(0,6).toUpperCase() : ''))
    const timer = node('span','ao-timer')
    timer.setAttribute('role','timer')
    head.append(title)
    if (data.id) head.append(node('span','ao-tag','#' + data.id.slice(0,6).toUpperCase()))
    head.append(timer)
    const body = node('div','ao-body')
    const question = node('p','ao-help',data.title)
    const list = node('div','ao-list')
    if (!embedded) {
      question.id = 'title'
      list.id = 'cards'
    }
    const actions = node('div','ao-bar')
    const note = data.id
      ? data.steer ? tr('未及时确认将沿用原分工。','If you don’t confirm in time, the current assignment stays in effect.')
        : tr('倒计时结束前未确认，本轮由 Codex 独立完成。','If you don’t confirm in time, Codex will work alone.')
      : data.approval ? '请核对服务和全部待发送内容。可能产生费用，超时自动取消。'
      : '超时后沿用当前会话。选择只确定分工，外发前仍需确认。'
    body.append(question, node('p','ao-help',note), list, actions)
    card.append(head, body)
    const closed = tr('选择已结束，请返回原会话。','Selection closed. Return to your conversation.')
    const expired = data.approval ? '已超时，发送已取消。' : tr('选择已超时，请返回原会话。','Time is up. Return to your conversation.')
    const abort = new AbortController()
    let finished = false, sending = false, tick, selected = 1
    const count = node('span','ao-tag')
    function select(index) {
      selected = index
      count.textContent = tr('已选第 ' + index + ' 项，共 ' + data.cards.length + ' 项',
                             'Option ' + index + ' of ' + data.cards.length)
    }

    function end(message) {
      if (finished) return
      finished = true
      clearTimeout(tick)
      abort.abort()
      card.remove()
      if (!embedded) {
        document.getElementById('note').textContent = message || closed
      } else if (message) {
        const receipt = node('div','ao-result',message)
        receipt.setAttribute('role','status')
        parent.append(receipt)
        setTimeout(() => receipt.remove(), 2400)
      }
    }

    function update() {
      if (finished) return
      clearTimeout(tick)
      const ms = left()
      if (!(ms > 0)) return end(embedded ? '' : expired)
      const seconds = Math.ceil(ms / 1000)
      timer.textContent = tr('剩余 ' + seconds + ' 秒', seconds + 's left')
      tick = setTimeout(update, Math.max(1, ms - (seconds - 1) * 1000))
    }

    async function choose(index) {
      if (finished || sending) return
      if (left() <= 0) return update()
      sending = true
      for (const el of card.querySelectorAll('button,input')) el.disabled = true
      try {
        const reply = await send(index)
        end(tr('已选择 ' + reply.label + '。','Selected ' + reply.label + '.'))
      } catch {
        end(closed)
      }
    }

    for (const [i,entry] of data.cards.entries()) {
      if (data.id) {
        const label = node('label')
        const radio = node('input')
        radio.type = 'radio'
        radio.name = 'ao-' + data.id
        radio.checked = i === 0
        radio.onchange = () => { if (radio.checked) select(i + 1) }
        label.append(radio, node('span','',entry.label))
        list.append(label)
      } else {
        const btn = node('button')
        btn.type = 'button'
        btn.append(node('strong','',entry.label), entry.description)
        btn.onclick = () => choose(i + 1)
        list.append(btn)
      }
    }
    if (data.id) {
      list.setAttribute('role','radiogroup')
      list.setAttribute('aria-label',heading)
      const confirm = node('button','ao-confirm',tr('确认选择','Confirm'))
      confirm.type = 'button'
      confirm.onclick = () => choose(selected)
      select(1)
      actions.append(count,confirm)
    }
    if (embedded) {
      const fold = node('button','',tr('收起','Collapse'))
      fold.type = 'button'
      fold.setAttribute('aria-expanded','true')
      fold.onclick = () => {
        body.hidden = !body.hidden
        fold.textContent = body.hidden ? tr('展开','Expand') : tr('收起','Collapse')
        fold.setAttribute('aria-expanded',String(!body.hidden))
      }
      head.append(fold)
    }
    window.addEventListener('pageshow',update,{signal:abort.signal})
    window.addEventListener('focus',update,{signal:abort.signal})
    document.addEventListener('visibilitychange',update,{signal:abort.signal})
    update()
    if (!finished) parent.append(card)
    return {close() { if (!sending) end(!embedded && left() <= 0 ? expired : '') }, signal:abort.signal}
  }

  async function request(path, options) {
    const response = await fetch(path, {cache:'no-store',redirect:'error',...options})
    if (!response.ok) throw Error('Inactive card')
    return response.json()
  }

  async function standalone(ticket) {
    styles()
    const key = ticket || location.hash.slice(1)
    if (!ticket) history.replaceState(null,'','/')
    const note = document.getElementById('note')
    const headers = {'X-Selection':key}
    const post = (path,value) => request(path,{method:'POST', headers, body:JSON.stringify(value)})
    try {
      if (!key) throw Error()
      const data = await post('/menu',0)
      if (data.english) {
        document.documentElement.lang = 'en'
        document.title = 'Choose a collaboration card'
      }
      note.textContent = ''
      const view = display(document.querySelector('main'), data, n => post('/select',n))
      if (data.id && !view.signal.aborted) {
        // Picking in the settings page closes this response automatically.
        try {
          const r = await fetch('/watch',{method:'POST',headers,body:'0',redirect:'error',signal:view.signal})
          await r.text()
        } catch {}
        view.close()
      }
    } catch {
      note.textContent = '卡片已失效，请返回原会话。 / This card has expired.'
    }
  }

  // A settings tab can receive several independent requests. Never change
  // the current editor selection, take keyboard focus or open another tab.
  async function listen(response, token, signal) {
    const views = new Map()
    const headers = {'X-Session':token}
    const reader = response.body.pipeThrough(new TextDecoderStream()).getReader()
    let stack, buffer = ''
    function clear() {
      for (const view of views.values()) view.close()
      views.clear()
      stack?.remove()
    }
    signal.addEventListener('abort',clear,{once:true})
    try {
      while (!signal.aborted) {
        const {value,done} = await reader.read()
        if (done) break
        const lines = (buffer + value).split('\n')
        buffer = lines.pop()
        if (!lines.includes('cards')) continue
        const rows = await request('/timed-cards',{headers,signal})
        if (signal.aborted) break
        if (!stack) {
          styles()
          stack = node('aside','ao-card-stack')
          stack.setAttribute('aria-label', document.documentElement.lang === 'en' ? 'Collaboration cards' : '限时协作卡片')
          stack.setAttribute('aria-live','polite')
          stack.setAttribute('aria-relevant','additions')
          document.body.append(stack)
        }
        for (const [id,view] of views) {
          if (!rows.some(row => row.id === id)) {
            view.close()
            views.delete(id)
          }
        }
        for (const data of rows) {
          if (views.has(data.id)) continue
          const send = choice => request('/timed-cards',{
            method:'POST', headers:{...headers,'Content-Type':'application/json'},
            body:JSON.stringify({id:data.id,choice}), signal
          })
          views.set(data.id,display(stack,data,send,true))
        }
      }
    } finally {
      signal.removeEventListener('abort',clear)
      clear()
      await reader.cancel().catch(()=>{})
    }
  }
  return {listen, standalone}
})()
