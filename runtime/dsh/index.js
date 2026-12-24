// Host-side plugin. No renderer injection, transcript scanning, or user prompt logging.
import { execFile } from "node:child_process"
import { randomUUID } from "node:crypto"
import { readFile } from "node:fs/promises"
import { homedir } from "node:os"
import { isAbsolute, join } from "node:path"

export const name = "agent-orchestra-dsh"
export const inject = ["userQuestions"]

async function call(args, event, signal) {
  const root = join(homedir(), ".codex", "agent-orchestra")
  const python = (await readFile(join(root, "python.txt"), "utf8")).trim()
  if (!isAbsolute(python)) throw Error("No local interpreter")
  return new Promise((resolve, reject) => {
    const child = execFile(python, ["-I", "-X", "utf8", join(root, "launch.py"), "client", "dsh", ...args],
      { windowsHide: true, timeout: 25000, signal, cwd: root, maxBuffer: 512 * 1024 },
      (err, stdout) => {
        if (err) return reject(Error("Local helper stopped"))
        try { resolve(JSON.parse(stdout)) } catch { reject(Error("Invalid local result")) }
      })
    child.stdin.on("error", () => {})
    child.stdin.end(JSON.stringify(event || {}))
  })
}

function submission(payload) {
  const { agent, messages, step, turn } = payload
  const session = agent?.session
  const header = session?.header || {}
  if (step !== 1 || !Number.isInteger(turn) || turn < 1 || !session?.id || header.origin === "subagent") return
  const incoming = messages.filter(m => m.role === "user" && m.source?.kind === "user")
  if (incoming.length !== 1) return
  const { id, source, content } = incoming[0]
  if (!id || source.principal?.kind === "share-viewer" || source.automation || source.isAutomation ||
      source.background || source.isBackground || source.isSubagent || source.scheduled ||
      /^(?:mobile:auto-continue-|auto-continue-|automation:|background:|schedule:|cron:|subagent:)/i.test(source.rpcId || "")) return
  const text = content?.length === 1 && content[0].type === "text" ? content[0].text.trim() : ""
  if (!content?.length || text.startsWith("<send_user_message_question_reply>")) return
  // Send only the command discriminator or a constant to the local helper.
  return { hook_event_name: "UserPromptSubmit", session_id: session.id, message_id: id,
    is_first_turn: turn === 1, cwd: header.cwd || "", source: source.rpcId?.startsWith("mobile:") ? "mobile" : "desktop",
    prompt: /^(?:#{1,6}[ \t]+)?(?:打开(?:协作(?:卡片)?|写作)设置|Open[ \t]+collaboration[ \t]+card[ \t]+settings)[。.!！]?$/i.test(text) ? "打开协作卡片设置" : "user" }
}

function append(decision, text) {
  const block = Object.freeze({ type: "text", text })
  const message = Object.freeze({ id: randomUUID(), role: "user", source: Object.freeze({ kind: "agent-orchestra" }),
    content: Object.freeze([block]) })
  return { ...decision, messages: [...decision.messages, message] }
}

export function apply(ctx) {
  ctx.on("agent/pre-step", async (payload, next) => {
    const decision = await next()
    if (decision.kind !== "enter" || payload.signal?.aborted) return decision
    const event = submission(payload)
    if (!event || !decision.messages.some(m => m.id === event.message_id && m.source.kind === "user")) return decision
    try {
      const form = await call(["hook", "prepare"], event, payload.signal)
      if (form.settings) return form.opened ? { kind: "reject" } : append(decision, form.notice)
      if (!form.turn || !form.options?.length) return decision
      const question = { id: "orchestra", question: form.title, multiSelect: false,
        options: form.options.map(label => ({ label })) }
      let index = 1
      try {
        const answer = await ctx.userQuestions.ask({ questions: [question], agent: payload.agent,
          signal: payload.signal, timeoutMs: 60000 })
        const item = answer?.answers?.find(a => a.id === question.id)
        if (item?.selected?.length === 1 && !item.custom)
          index = Math.max(1, form.options.indexOf(item.selected[0]) + 1)
      } catch {
        if (payload.signal?.aborted) return decision
      }
      const selected = await call(["select", form.turn, String(index)], null, payload.signal)
      return append(decision, selected.instruction)
    } catch {
      if (payload.signal?.aborted) return decision
      return append(decision, "本轮仅由 DSH 当前会话独立完成。协作菜单不可用，请勿外发。")
    }
  })
}
