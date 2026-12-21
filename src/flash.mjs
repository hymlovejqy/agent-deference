// A driver overlay for DSH's standard headless profile. One user turn per process.
import { randomUUID } from "node:crypto";
import { createRequire } from "node:module";
const require = createRequire(import.meta.url);
const { installModelSelection } = await import(
  require.resolve("@deepseek-ai/dsh-agent")
);
const { createUserMessage } = await import(
  require.resolve("@deepseek-ai/dsh-llm")
);
const { SessionId } = await import(require.resolve("@deepseek-ai/dsh-session"));

import { realpathSync, existsSync } from "node:fs";
import { resolve, sep, dirname } from "node:path";
const fileTools = ["read", "write", "edit", "glob", "grep"];
function restrictFiles(exec) {
  const root = realpathSync(process.cwd());
  const a = exec.arguments;
  const refuse = "仅允许读取当前项目，写入交付文件。";
  if (!fileTools.includes(exec.name) || !a || typeof a !== "object")
    return refuse;
  const search = exec.name === "glob" || exec.name === "grep";
  const part = search ? (a.path ?? ".") : a.file_path;
  if (typeof part !== "string" || part.startsWith("~") || part.includes("\0"))
    return refuse;
  const target = resolve(root, part);
  if (target !== root && !target.startsWith(root + sep)) return refuse;
  try {
    const canon = realpathSync(existsSync(target) ? target : dirname(target));
    if (canon !== root && !canon.startsWith(root + sep)) return refuse;
  } catch {
    return refuse;
  }
  if (
    ["edit", "write"].includes(exec.name) &&
    target !== resolve(root, "交付/方案.md")
  )
    return refuse;
  if (
    target === resolve(root, ".git") ||
    target.startsWith(resolve(root, ".git") + sep)
  )
    return refuse;
  if (a.sandbox_permissions === "danger-full-access") return refuse;
}

export const name = "pilot-followup";
export const inject = [
  "agents",
  "sessions",
  "agentDefaultModel",
  "headlessStartup",
  "tools",
];
function text(content) {
  return Array.isArray(content)
    ? content
        .filter((b) => b.type === "text")
        .map((b) => b.text)
        .join("")
    : "";
}
async function follow(ctx) {
  await ctx.get("loader")?.await();
  const agents = ctx.get("agents");
  const sessions = ctx.get("sessions");
  const current = {
    provider: "deepseek-official",
    model: "deepseek-v4-flash",
    reasoningEffort: "off",
  };
  const prev = process.env.PILOT_SESSION;
  const options = {
    agentOptions: { provider: current.provider, model: current.model },
    setup: (scope) => {
      scope.get("tools").restrict({ allow: fileTools });
      scope.get("tools").guard(restrictFiles);
      installModelSelection(scope, { current, assembled: undefined });
    },
  };
  const id = SessionId(prev || "session-" + randomUUID());
  const { agent } = prev
    ? await agents.resume({ ...options, resumeSessionId: id })
    : await agents.create({
        ...options,
        sessionId: id,
        meta: { cwd: process.cwd() },
      });
  await agent.whenIdle();
  const history = agent.session.events.filter(
    (e) => e.type === "user/message" && e.data.source?.kind === "user",
  );
  if (history.length !== Number(process.env.PILOT_BEFORE))
    throw Error("history length mismatch");
  const offset = agent.session.events.length;
  agent.followup(
    createUserMessage({
      content: [{ type: "text", text: ctx.get("headlessStartup").task }],
      source: { kind: "user" },
    }),
  );
  await agent.whenIdle();
  await sessions.flush(agent.session);
  const events = agent.session.events.slice(offset);
  let reason,
    reply = "";
  const tools = [],
    usage = [],
    messages = [],
    requests = [];
  const all = agent.session.events;
  const headers = all
    .filter((e) => e.type === "request/header")
    .map((e) => e.data.header.config);
  for (const c of headers)
    requests.push({
      model: c.model,
      provider: c.provider,
      effort: c.reasoningEffort,
    });
  for (const { type, data } of events) {
    if (type === "turn/end") reason = data.reason;
    if (type === "assistant/message") {
      const t = text(data.message.content);
      if (t) {
        reply = t;
        messages.push(t);
      }
      if (data.usage) usage.push(data.usage);
    }
    if (type === "tool/call")
      tools.push({ id: data.callId, name: data.name, args: data.arguments });
    if (type === "tool/result") {
      for (const block of data.message.content) {
        if (block.type !== "tool-result") continue;
        const t = tools.find((x) => x.id === block.toolCallId);
        if (t) {
          t.error = data.error?.code || (block.isError ? "error" : null);
          t.result = text(block.content);
        }
      }
    }
  }
  const prompts = all
    .filter((e) => e.type === "user/message" && e.data.source?.kind === "user")
    .map((e) => text(e.data.content));
  const result = {
    session_id: agent.session.id,
    before: history.length,
    prompts,
    reason: reason?.kind,
    error: reason?.error?.code,
    reply,
    messages,
    tools,
    requests,
    usage,
  };
  process.stdout.write("PILOT_JSON " + JSON.stringify(result) + "\n");
  return reason?.kind === "completed" ? 0 : 1;
}
export function apply(ctx) {
  const exit = ctx.get("appExit");
  follow(ctx)
    .then((code) => exit(code))
    .catch((e) => {
      console.error("DSH bridge:", e.message);
      exit(1);
    });
}
