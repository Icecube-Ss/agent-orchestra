import assert from "node:assert/strict"
import { createRequire } from "node:module"
import { homedir } from "node:os"
import { join } from "node:path"
import { pathToFileURL } from "node:url"
import { randomUUID } from "node:crypto"

const resolve = createRequire(join(process.env.AO_DSH_SDK, "package.json")).resolve
const sdk = name => import(pathToFileURL(resolve("@deepseek-ai/" + name)).href)
const { Context } = await sdk("cordis")
const { default: AgentRegistry, agentEvents } = await sdk("dsh-agent")
const { createUserMessage } = await sdk("dsh-llm")
const { default: Questions } = await sdk("dsh-user-questions")
const root = join(homedir(), ".codex", "agent-orchestra", "hosts", "dsh")
const plugin = await import(pathToFileURL(join(root, "agent-orchestra-dsh", "index.js")).href)

const ctx = new Context()
const id = randomUUID()
const agent = { id, session: { id, header: { id, cwd: process.cwd(), delegationDepth: 0 } } }
const dispatch = agentEvents(ctx, agent)
const user = (text, extra = {}) => createUserMessage({
  content: [{ type: "text", text }], source: { kind: "user", ...extra },
})
const submit = (message, options = {}, outcome = "enter") => {
  const messages = [message]
  return dispatch.waterfall("agent/pre-step", {
    messages, step: 1, turn: 1, signal: new AbortController().signal, ...options,
  }, () => Promise.resolve({ kind: outcome, messages }))
}
const textOf = decision => decision.messages.at(-1).content[0].text
try {
  await ctx.plugin((await sdk("dsh-session-data-persisted")).default)
  await ctx.plugin((await sdk("dsh-session-projection")).default)
  await ctx.plugin(AgentRegistry)
  ctx.agents.enter(agent)
  await ctx.plugin(Questions)
  await ctx.plugin(plugin)
  const requests = []
  let answer = 1
  const detach = ctx.on("user-questions/request", async req => {
    requests.push(req)
    if (answer === "cancel") throw Error("cancelled in test")
    const [q] = req.questions
    return { answers: [{ id: q.id, selected: [q.options[answer].label] }] }
  })
  const first = user("example")
  const selected = await submit(first)
  assert.equal(requests.length, 1, textOf(selected))
  const { questions, timeout } = requests[0]
  assert.ok(timeout && questions.length === 1)
  const [q] = questions
  assert.equal(q.multiSelect, false)
  assert.equal(q.question, process.env.EXPECTED_TITLE)
  assert.deepEqual(q.options.map(o => o.label), ["DSH", "DSH主导并执行，Sample 独立复核"])
  assert.match(textOf(selected), /用户已选择第 2 项/)
  assert.match(textOf(selected), /client dsh menu [a-f0-9]{32}/)
  assert.equal(selected.messages[0], first)
  assert.equal((await submit(first)).messages.length, 1)
  assert.equal((await submit(user("next step"), { step: 2 })).messages.length, 1)
  assert.equal((await submit(user("blocked"), {}, "reject")).kind, "reject")
  for (const extra of [{ automation: true }, { rpcId: "mobile:auto-continue-42" },
                       { principal: { kind: "share-viewer" } }, { kind: "agent-orchestra" }])
    assert.equal((await submit(user("skip", extra))).messages.length, 1)
  agent.session.header.origin = "subagent"
  assert.equal((await submit(user("subagent"))).messages.length, 1)
  delete agent.session.header.origin
  assert.equal(requests.length, 1)
  answer = 0
  assert.match(textOf(await submit(user("next", { rpcId: "mobile:1234" }), { turn: 2 })), /DSH 会话独立完成/)
  answer = "cancel"
  assert.match(textOf(await submit(user("cancel"), { turn: 3 })), /不外发/)
  assert.equal(requests.length, 3)
  assert.equal((await submit(user("## 打开协作设置"), { turn: 4 })).kind, "reject")
  assert.equal((await submit(user("打开写作设置"), { turn: 5 })).kind, "reject")
  assert.equal((await submit(user("打开协作卡片设置"), { turn: 6 })).kind, "reject")
  assert.equal((await submit(user("OPEN collaboration card settings."), { turn: 7 })).kind, "reject")
  assert.equal(requests.length, 3)
  assert.match(textOf(await submit(user("请解释打开写作设置"), { turn: 8 })), /不外发/)
  assert.equal(requests.length, 4)
  detach()
  assert.match(textOf(await submit(user("no provider"), { turn: 9 })), /不外发/)
  console.log("DSH SDK OK: root, follow-up, native question, cancel, dedup, skips, settings, no provider")
} finally {
  await ctx.fiber.dispose()
}
