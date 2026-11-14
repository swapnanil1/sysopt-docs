export const FINAL_STEP_MARKER = "CRITICAL - MAXIMUM STEPS REACHED\n";

// OpenCode 2.2.6 appends this control instruction as an assistant message.
// Swift can end the turn immediately instead of generating a final report.
// Preserve the tools-disabled state and change only that synthetic instruction.
export function repairFinalReport(body) {
  const last = body?.messages?.at(-1);
  if (body?.tool_choice !== "none" || last?.role !== "assistant" ||
      typeof last.content !== "string" || !last.content.startsWith(FINAL_STEP_MARKER)) {
    return false;
  }
  body.messages[body.messages.length - 1] = { role: "user", content: last.content };
  return true;
}

export function parseTask(prompt, maxCharacters = 4000) {
  if (typeof prompt !== "string" || prompt.length > maxCharacters) {
    throw new Error(`Swift task must be at most ${maxCharacters} characters. Implement complex work with the main model; do not paste a complete implementation to the worker.`);
  }
  const id = /^Task-ID: ([a-z0-9][a-z0-9-]{0,63})\s*$/m.exec(prompt)?.[1];
  const files = /^Files: (.+)$/m.exec(prompt)?.[1].split(",").map((s) => s.trim());
  if (!id || !files || files.length < 1 || files.length > 2 ||
      files.some((p) => !p || p.startsWith("/") || p.includes("\\") ||
        p.split("/").some((part) => ["", ".", ".."].includes(part)) || /[*?\[\]]/.test(p))) {
    throw new Error("Swift tasks need Task-ID: stable-lowercase-slug and Files: one or two explicit relative paths, separated by a comma. Keep the same Task-ID for corrections; use the main model for broader work.");
  }
  return { id, files };
}

export function nextAttempt(record, maxAttempts = 2) {
  const attempts = record?.attempts ?? 0;
  if (attempts >= maxAttempts) {
    throw new Error(`Swift task has reached its ${maxAttempts}-attempt limit. Stop retrying or renaming the task. Inspect the actual diff and errors, then use the main model or report the blocker.`);
  }
  return { attempts: attempts + 1 };
}

// Serialize admissions so parallel calls cannot race past the attempt limit.
export function admissionGuard(storage) {
  let tail = Promise.resolve();
  return (sessionID, taskID) => {
    const operation = tail.then(async () => {
      const key = `attempts/${sessionID}/${taskID}`;
      await storage.set(key, nextAttempt(await storage.get(key)));
    });
    tail = operation.catch(() => {});
    return operation;
  };
}

// Plain V2 plugin object; Plugin.define() is an identity helper, so no SDK
// dependency or package installation is required for these supported hooks.
export default {
  id: "local.swift-guard",
  async setup(ctx) {
    const admit = admissionGuard(ctx.storage);
    await ctx.session.hook("http.request", async (event) => {
      if (event.kind !== "primary" || event.model.providerID !== "swift-local") return;
      const body = await event.request.clone().json();
      if (!repairFinalReport(body)) return;
      const headers = new Headers(event.request.headers);
      headers.delete("content-length");
      event.request = new Request(event.request, { headers, body: JSON.stringify(body) });
    }, { providerID: "swift-local" });

    await ctx.tool.hook("execute.before", async (event) => {
      if (event.tool !== "subagent" || event.input?.agent !== "swift-worker") return;
      const task = parseTask(event.input.prompt);
      await admit(event.sessionID, task.id);
    });
  },
};
