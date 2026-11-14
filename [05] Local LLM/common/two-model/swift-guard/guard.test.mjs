import test from "node:test";
import assert from "node:assert/strict";
import plugin, { FINAL_STEP_MARKER, repairFinalReport, parseTask, nextAttempt, admissionGuard } from "./index.js";

const finalBody = () => ({
  tool_choice: "none",
  tools: [{ type: "function", function: { name: "read" } }],
  messages: [
    { role: "user", content: "Read the fixture." },
    { role: "tool", tool_call_id: "observed", content: "alpha" },
    { role: "assistant", content: FINAL_STEP_MARKER + "Summarize observed results.", reasoning_content: "" },
  ],
});

test("final-step repair keeps tools disabled and preserves observed history", () => {
  const body = finalBody();
  const earlier = structuredClone(body.messages.slice(0, -1));
  assert.equal(repairFinalReport(body), true);
  assert.deepEqual(body.messages.slice(0, -1), earlier);
  assert.deepEqual(body.messages.at(-1), { role: "user", content: FINAL_STEP_MARKER + "Summarize observed results." });
  assert.equal(body.tool_choice, "none");
  assert.equal(repairFinalReport(body), false);
});

test("ordinary assistant text and tool-enabled requests are untouched", () => {
  for (const mutate of [
    (b) => { b.tool_choice = "auto"; },
    (b) => { b.messages.at(-1).content = "My actual answer"; },
    (b) => { b.messages.at(-1).role = "user"; },
  ]) {
    const body = finalBody(); mutate(body);
    const original = structuredClone(body);
    assert.equal(repairFinalReport(body), false);
    assert.deepEqual(body, original);
  }
});

test("bounded task headers reject oversized, broad and escaping scopes", () => {
  assert.deepEqual(parseTask("Task-ID: fix-parser\nFiles: lib/parser.ts, lib/parser.test.ts\nFix the specified case."),
    { id: "fix-parser", files: ["lib/parser.ts", "lib/parser.test.ts"] });
  for (const files of ["../secret", "/etc/passwd", "src/*", "a,b,c", "", ".", "src/"]) {
    assert.throws(() => parseTask(`Task-ID: fix-parser\nFiles: ${files}\nTask`));
  }
  assert.throws(() => parseTask("Task-ID: fix-parser\nFiles: a\n" + "x".repeat(4000)));
  assert.throws(() => parseTask("No headers"));
});

test("attempt cap permits one correction, then blocks", () => {
  const first = nextAttempt(undefined);
  assert.equal(first.attempts, 1);
  const second = nextAttempt(first);
  assert.equal(second.attempts, 2);
  assert.throws(() => nextAttempt(second), /attempt limit/);
});

test("concurrent admissions cannot bypass the cap; tasks are isolated", async () => {
  const data = new Map();
  const storage = { get: async (k) => data.get(k), set: async (k, v) => { data.set(k, v); } };
  const admit = admissionGuard(storage);
  const results = await Promise.allSettled([admit("parent", "task"), admit("parent", "task"), admit("parent", "task")]);
  assert.equal(results.filter((r) => r.status === "fulfilled").length, 2);
  await admit("other-parent", "task");
  await admit("parent", "other-task");
});

test("plugin scopes the HTTP fix and preserves headers and cancellation", async () => {
  const hooks = {};
  const data = new Map();
  await plugin.setup({
    storage: { get: async (k) => data.get(k), set: async (k, v) => { data.set(k, v); } },
    session: { hook: async (name, fn) => { hooks[name] = fn; } },
    tool: { hook: async (name, fn) => { hooks[name] = fn; } },
  });
  const abort = new AbortController();
  const event = {
    kind: "primary", model: { providerID: "swift-local" },
    request: new Request("http://localhost/v1/chat/completions", {
      method: "POST", headers: { authorization: "Bearer test-only", "content-type": "application/json" },
      body: JSON.stringify(finalBody()), signal: abort.signal,
    }),
  };
  await hooks["http.request"](event);
  assert.equal((await event.request.clone().json()).messages.at(-1).role, "user");
  assert.equal(event.request.headers.get("authorization"), "Bearer test-only");
  abort.abort(); assert.equal(event.request.signal.aborted, true);
  const other = { ...event, model: { providerID: "cloud" } };
  const original = other.request;
  await hooks["http.request"](other); assert.equal(other.request, original);
  const call = { tool: "subagent", sessionID: "parent", input: { agent: "swift-worker", prompt: "Task-ID: test\nFiles: a.txt\nRead a.txt" } };
  await hooks["execute.before"](call); await hooks["execute.before"](call);
  await assert.rejects(hooks["execute.before"](call), /attempt limit/);
});
