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
    sheet.append(node("div","copy",'<div class="brand">'+mark+' AGENT ORCHESTRA</div><div class="folio">0'+number+' &nbsp; / &nbsp; '+tag+'</div><div class="head">'+title+'</div><div class="subtitle">'+copy+'</div><div class="sample">V0.4 &nbsp; · &nbsp; 示例配置</div>'),panel)
  } else if(number === 13) {
    // Capture the review row twice from the same card. The editor handles the simulation.
    const preview = () => {
      const view = node("div", "reviewPreview")
      view.append(one("#forecast > .bar").cloneNode(true),
                  one("#forecastRows > div:last-of-type").cloneNode(true))
      view.querySelectorAll("[id]").forEach(el => el.removeAttribute("id"))
      return view
    }
    const before = preview()
    one("#simulate").click()
    const after = preview()
    sheet.className = "models"
    const setup = node("section", "routes")
    setup.append(one("#picks button[aria-pressed=true]"), one("#setup"))
    const review = node("section", "compare")
    review.append(one("#fields > fieldset"), before, after)
    sheet.append(node("h2", "first", "<span>1</span>选择主备模型"), setup,
                 node("h2", "second", "<span>2</span>预览模型切换"), review)
    css.textContent += `
      .models{display:grid;grid-template-columns:1fr 1fr;gap:16px 26px;padding:30px 34px 34px;
        color:var(--ink);background:radial-gradient(ellipse at 95% 8%,#d4f4ee,transparent 55%),
        linear-gradient(120deg,#e9eeff,#dfe9ff 65%,#edf6ff);font:17px/26px system-ui,sans-serif}
      .models>h2{display:flex;align-items:center;gap:12px;font-size:25px;line-height:39px;letter-spacing:-.5px;color:#122443}
      .models>h2 span{display:grid;place-items:center;font-size:18px;width:32px;height:32px;
        border-radius:50%;color:white;background:#2756cd}
      .models .second{grid-column:2;grid-row:1}
      .models .second span{background:#08776f}
      .models>section{border:1px solid #fff9;box-shadow:0 8px 22px #243f7110;padding:22px 24px}
      .models .routes,.models .compare{display:flex;flex-direction:column;justify-content:space-between}
      .models .routes>button{border-color:var(--accent);background:var(--tint);color:var(--accent);
        text-align:left;font-weight:600;margin-bottom:6px}
      .models #setup,.models fieldset,.models .policyPair{margin:0}
      .models #setup .cols{grid-template-columns:1.3fr 1fr;gap:16px;margin-bottom:12px}
      .models #setup small,.models .reviewPreview small{font-size:15px;line-height:23px}
      .models .policyPair{display:block}
      .models .policyPair .who,.models .policyPair small{display:none}
      .models .policyPair>div:last-child{display:grid;grid-template-columns:auto 1fr;gap:16px}
      .models .compare{gap:16px}
      .models .reviewPreview{border-radius:12px;padding:4px 16px 14px;background:#f2f5fa}
      .models .reviewPreview label{font-size:15px}
      .models .reviewPreview>div+div{border-top:1px solid var(--line);padding-top:10px}
      .models .reviewPreview small{display:block;margin-top:4px;color:#274ea8;font-weight:600}
      .models .reviewPreview:last-child{background:#e7f8f4}
      .models .reviewPreview:last-child input{accent-color:#08776f;outline:4px solid #14947e23;outline-offset:2px}
      .models .reviewPreview:last-child small{color:#07695e}
      .models #zmodel{border-color:#7597e8;background:#f4f7ff}
      .models #backup{border-color:#51b5a6;background:#f0fbf8}
      @media(max-width:700px){
        .models{grid-template-columns:1fr;padding:22px;gap:14px}
        .models .second{grid-column:auto;grid-row:auto;margin-top:10px}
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
