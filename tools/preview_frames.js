// Print layouts for capture_docs.py. All form controls come from the running editor.
function frame(number) {
  const stories = [
    ["分工预览", "一次任务，<br>两位搭档", "Codex 主导并执行，ZCode 独立复核。发送前可以核对每一步。", "#forecast", "#summary"],
    ["卡片选项", "为常用分工<br>留一张卡", "把改文档、写代码、审方案分开保存。新任务开始时再选用哪一张。", "#app section:first-child .bar", "#list"],
    ["角色设置", "谁来写，<br>谁来复核", "每个角色可以单独选服务和模型策略。复核方可选多个。", "#fields > .policyPair", "#fields > fieldset"],
    ["服务接入", "一个服务，<br>只选一个渠道", "ZCode 可选订阅或 API Key。在目标页启用服务并保存，原有分工保持不变。", "#channels", "#guide > .bar", "#local", "#zbox"],
    ["模型策略", "为不同额度组<br>选择主备模型", "为 Antigravity 的两个模型分别选择思考强度。共享额度的 ZCode 订阅只设主模型。", "#guide > .bar", "#zbox"],
    ["调用预演", "额度用完，<br>接下来呢？", "勾选模拟选项，查看智能切换会用哪个备选模型。预演不会发送请求。", "#forecast", "#summary"],
    ["弹卡时机", "什么时候<br>询问分工", "默认在新会话首条消息和空闲后的新请求时询问。排队与插话可以单独开启。", "#triggerSet", "#triggerHint"],
    ["工作区规则", "哪些项目弹卡，<br>由我自己决定", "单独指定的会话规则优先。选「继承」就跟随上一级设置。", "#scopePanel > .row:first-of-type", "#scopeList"],
  ]
  const one = selector => document.querySelector(selector)
  const node = (tag, cls, content = "") => {
    const n = document.createElement(tag)
    n.className = cls
    n.innerHTML = content
    return n
  }
  const mark = '<svg width="34" height="34" viewBox="0 0 34 34" fill="none" stroke="currentColor" stroke-width="3.6" stroke-linecap="round"><path d="M3 19v-4m7 12V7m7 24V3m7 22V9m7 10v-4"/></svg>'
  const css = document.createElement("style")
  css.textContent = 'body{max-width:none;padding:0;background:#101b32}#sheet{font-family:"Segoe UI","Microsoft YaHei",sans-serif;position:relative;overflow:hidden;isolation:isolate}'+
    '.hero{background:radial-gradient(ellipse at 84% 58%,#203d77 0%,transparent 48%),linear-gradient(120deg,#101929,#101933 70%,#112043);height:312px;color:white}'+
    '.brand{display:flex;align-items:center;gap:14px;font:700 16px "Segoe UI";letter-spacing:2px;color:#80e6d8}.brand svg{flex-shrink:0}'+
    '.hero .brand{margin:52px 0 22px 54px}.hero .name{font:bold 61px/1.12 "Segoe UI";letter-spacing:-3px;margin-left:50px}'+
    '.hero .sub{font-size:24px;letter-spacing:1px;margin:24px 0 0 55px;color:#e2eafa}.flow{position:absolute;inset:0;z-index:-1}'+
    '.leaf{display:grid;grid-template-columns:372px 1fr;align-items:center;min-height:600px;padding:36px 40px 36px 0;background:linear-gradient(115deg,#e9f0ff,#d9e7ff 58%,#d4f2ee);color:#102040}'+
    '.copy{padding:0 32px 0 40px}.leaf .brand{position:absolute;top:34px;left:40px;color:#184493;font-size:15px;gap:10px;letter-spacing:1px}'+
    '.leaf .brand svg{width:27px}.folio{font-size:17px;font-weight:700;color:#184eb2}.head{font:bold 37px/1.24 "Microsoft YaHei";letter-spacing:-1.1px;margin:14px 0 24px}'+
    '.subtitle{font-size:19px;line-height:1.7;color:#33476b}.sample{font-size:15px;color:#385678;position:absolute;bottom:32px;left:40px}'+
    '.fragment{font:1rem/1.55 system-ui,"Microsoft YaHei";color:var(--ink);box-shadow:0 18px 36px #193f741c;padding:24px;border:1px solid #ffffff52}'+
    '.fragment #forecast,.fragment #triggerSet{margin-top:0}.fragment #summary,.fragment .policyPair:last-child{margin-bottom:0}'+
    '.fragment #triggerHint{margin:20px 0 0}.fragment #channels{margin:0 0 12px}.fragment #routeWarning{margin-top:12px}.fragment #local{margin:4px 0 12px}'+
    '.fragment #scopeList{margin-top:16px}.fragment #scopeList small{display:block}.fragment .row select{width:auto}.fragment #scopeList label:last-child{padding-bottom:0}.fragment #scopeList select{width:auto}'+
    '.board{padding:28px 36px 36px;background:linear-gradient(120deg,#101b32,#193460);color:var(--ink)}.board .brand{justify-content:space-between;color:#c7e1ff;letter-spacing:0;font-size:17px;margin-bottom:24px}'+
    '.board .brand span{display:flex;align-items:center;gap:12px;color:white;font-size:23px}.board .brand svg{color:#80e6d8}'+
    '.board #usagePage,.board #scopeBox,.board #connections{margin:0}.board .paper{background:var(--bg);padding:24px;border-radius:18px}'+
    '.paper>*+*{margin-top:18px!important}.board .paper #app{margin-bottom:0}.board #app section:first-child{align-self:start}'+
    '.board #usagePage h2{font-size:21px}.board #usagePage{padding:24px}.board #uLegend{font-size:14px}'
  document.head.append(...document.body.querySelectorAll("style"), css)
  const sheet = node("div", "")
  sheet.id = "sheet"
  const storyCopy = (folio, tag, title, copy) => node("div", "copy",
    '<div class="brand">'+mark+' AGENT ORCHESTRA</div>'+
    '<div class="folio">'+folio+' &nbsp; / &nbsp; '+tag+'</div>'+
    '<div class="head">'+title+'</div><div class="subtitle">'+copy+'</div>'+
    '<div class="sample">V0.4 &nbsp; · &nbsp; 示例配置</div>')
  if (number === 0) {
    sheet.className = "hero"
    const points = [[685,148,"#acb3ff","项目主导"],[836,105,"#85e3ff","实际执行"],[969,190,"#77f1cc","独立复核"]]
    let lines = ""
    for(let i=-15; i<=15; i++){
      lines += '<path d="M 516 '+(188+2*i)+' C 589 '+(200+7*i)+' 628 '+(147+4*i)+' 685 148 S 782 '+(105-5*i)+' 836 105 S 914 '+(190+5*i)+' 969 190 S 1050 '+(154-8*i)+' 1110 '+(114-7*i)+'" fill="none" stroke="url(#stroke)" stroke-width="1.5"/>'
    }
    const labels = points.map(([x,y,color,label]) => {
      const dy = x === 836 ? -48 : 60
      return '<g transform="translate('+x+' '+y+')"><circle r="26" fill="'+color+'" opacity=".14"/><circle r="16" fill="#12233f" stroke="'+color+'" stroke-width="2.4"/><circle r="7" fill="'+color+'"/><text y="'+dy+'" text-anchor="middle" font-size="19" font-weight="600" fill="#f3f8ff">'+label+'</text></g>'
    }).join("")
    sheet.innerHTML = '<div class="brand">'+mark+' V0.4 &nbsp; / &nbsp; 跨平台试用版</div><div class="name">Agent Orchestra</div><div class="sub">用一张卡片，安排多个 AI 的分工</div>'+
      '<svg class="flow" viewBox="0 0 1080 312" width="1080" height="312"><defs><linearGradient id="stroke"><stop stop-color="#969cff" stop-opacity="0"/><stop offset=".28" stop-color="#989cff" stop-opacity=".68"/><stop offset=".6" stop-color="#70d6ff" stop-opacity=".75"/><stop offset="1" stop-color="#64f4c4" stop-opacity=".32"/></linearGradient></defs>'+lines+labels+'</svg>'
  } else if(number <= 8) {
    sheet.className = "leaf"
    const [tag,title,copy,...selectors] = stories[number-1]
    const panel = node("section","fragment")
    const elements = selectors.flatMap(s=>[...document.querySelectorAll(s)])
    if(elements.length < selectors.length) throw Error("missing editor fields")
    panel.append(...elements)
    sheet.append(storyCopy("0"+number, tag, title, copy), panel)
  } else if (number === 13) {
    // Read both outcomes from the editor for the same selected reviewer.
    const review = () => one("#forecastRows > div:last-of-type")
    const preview = () => {
      const view = node("div", "reviewPreview")
      const toggle = one("#simulateRow").cloneNode(true)
      toggle.removeAttribute("id")
      toggle.querySelectorAll("[id]").forEach(el => el.removeAttribute("id"))
      const detail = review().querySelector("small").textContent
      const [, model, effort] = detail.split(" · ")
      const output = node("strong", "outcome")
      output.textContent = model
      const note = node("small", "detail")
      note.textContent = (toggle.querySelector("input").checked ? "备选模型" : "默认模型") + " · " + effort
      view.append(toggle, output, note)
      return view
    }
    const before = preview()
    one("#simulate").click()
    const after = preview()

    sheet.className = "leaf models"
    const panel = node("section", "fragment")
    const heading = node("div", "bar")
    const policy = node("div", "row")
    policy.append(one("#reviewPolicies label"), one("#reviewPolicies select"))
    heading.append(one("#picks button[aria-pressed=true]"), policy)
    const caption = node("div", "bar comparison")
    const role = node("small", "")
    role.textContent = review().firstChild.textContent
    caption.append(one("#forecastTitle"), role)
    const compare = node("div", "compare")
    const arrow = node("span", "direction",
      '<svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 12h16m-7-7 7 7-7 7"/></svg>')
    compare.append(before, arrow, after)
    panel.append(heading, one("#zbox > .cols"), one("#backupRow"), one("#zbox > .actions"), caption, compare)
    sheet.append(storyCopy("05–06", "智能切换", "额度用尽，<br>换哪个模型？",
      "只有明确提示额度不足时，才会用另一额度组的备选模型重试一次。下次任务仍先用默认模型。"), panel)
    css.textContent += `
      .models .subtitle{text-wrap:pretty}
      .models .bar>button,.models .row label{white-space:nowrap}
      .models .bar>button{color:var(--accent);background:var(--tint);border-color:var(--accent);font-weight:600}
      .models .row select{min-width:146px}
      .models .cols{grid-template-columns:1.22fr 1fr;gap:16px;margin:4px 0 0}
      .models .actions{display:flex;gap:12px;margin:16px 0}
      .models .actions .apply{color:var(--bg);background:var(--accent);border-color:var(--accent);font-weight:600}
      .models .comparison{border-top:1px solid var(--line);padding:14px 0 12px}
      .models .comparison strong{font-size:18px}
      .models .compare{display:grid;grid-template-columns:1fr 36px 1fr;align-items:stretch}
      .models .direction{display:grid;place-items:center;color:var(--note)}
      .models .reviewPreview{padding:14px 16px;border-radius:12px;background:var(--bg)}
      .models .reviewPreview label{min-height:0;font-size:15px;color:var(--note)}
      .models .outcome{display:block;margin:10px 0 4px;font-size:22px;line-height:1.25;color:var(--accent)}
      .models .reviewPreview:last-child{background:#102e2d;color:#96f0db}
      .models .reviewPreview:last-child .outcome{color:inherit}
      .models .reviewPreview:last-child input{accent-color:#96f0db}
      .models .reviewPreview:last-child label,.models .reviewPreview:last-child .detail{color:#c5e7e1}
      @media(max-width:700px){
        .models{display:block;padding:28px}
        .models .copy{padding:0}
        .models .brand{position:static}
        .models .sample{top:34px;right:28px;bottom:auto;left:auto}
        .models .folio{margin:28px 0 8px}
        .models .head{margin:0 0 12px;font-size:34px}
        .models .head br{display:none}
        .models .subtitle{font-size:19px;line-height:1.55;margin-bottom:24px}
        .models .fragment{padding:20px}
        .models .fragment>.bar:first-child,.models .row{display:grid;grid-template-columns:auto auto;gap:8px}
        .models .row select{min-width:114px}
        .models .bar>button{padding-inline:10px}
        .models .cols{grid-template-columns:1.25fr 1fr}
        .models .compare{grid-template-columns:1fr;grid-template-rows:1fr 32px 1fr}
        .models .direction svg{transform:rotate(90deg)}
        .models .reviewPreview{padding:16px 18px}
        .models .reviewPreview label,.models .detail{font-size:17px}
      }`
  } else {
    sheet.className = "board"
    const title = {9:"协作设置 · 分栏示意",10:"全部服务用量",11:"年度热力图与近 30 天用量",12:"添加外部服务"}[number]
    sheet.append(node("div","brand",'<span>'+mark+' '+title+'</span>Agent Orchestra &nbsp; / &nbsp; V0.4 &nbsp; · &nbsp; 示例数据'))
    if(number === 9) {
      const paper = node("div","paper")
      // Align the preview with the card list for this documentation layout.
      const list = one("#app > section")
      list.append(one("#forecast"), one("#summary"), one("#cardRoute"))
      paper.append(one("header"),one("#scopeBox"),one("#connections"),one("#app"))
      sheet.append(paper)
    } else if (number === 12) {
      const dialog = one("#serviceModal")
      dialog.close()
      dialog.open = true
      dialog.style.cssText = "position:relative;inset:auto;max-height:none;width:740px;margin:0 auto"
      sheet.append(dialog)
    } else {
      const usage = one("#usagePage")
      if(number === 11) {
        usage.querySelector("details").remove()
        one("#uNote").remove()
        one("#uMessage").remove()
      }
      sheet.append(usage)
    }
  }
  const rest = node("div", "hidden")
  rest.hidden = true
  rest.append(...document.body.childNodes)
  document.body.append(rest, sheet)
  return sheet.querySelectorAll("*").length
}
