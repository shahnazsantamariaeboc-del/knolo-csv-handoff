import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { spawn, spawnSync } from "node:child_process";
import { readFileSync, writeFileSync, mkdirSync, mkdtempSync, rmSync, copyFileSync, readdirSync } from "node:fs";
import { createInterface } from "node:readline";
import { fileURLToPath } from "node:url";
import { join } from "node:path";

const base = fileURLToPath(new URL(".", import.meta.url));
const root = mkdtempSync(join(base, ".run-"));
const output = join(root, "box");
const image = join(output, "files.v5");
const saved = join(base, "pack");
const fixtures = [
  ["01-column-contract.md", "Twin note columns"],
  ["02-record-evidence.md", "Missing cell versus empty cell"],
  ["03-release-check.md", "Balanced totals can hide a changed record"],
];
const json = path => JSON.parse(readFileSync(path, "utf8"));
const write = (path, value) => writeFileSync(path, JSON.stringify(value, null, 2) + "\n");
const env = {
  HOME: root, USERPROFILE: root, TEMP: root, TMP: root,
  APPDATA: root, LOCALAPPDATA: root, GROK_HOME: root,
  DO_NOT_TRACK: "1", OTEL_SDK_DISABLED: "true", KNOLO_TELEMETRY: "0", NO_COLOR: "1",
  ...(process.env.SystemRoot && { SystemRoot: process.env.SystemRoot }),
};
function binary(packageName, file) {
  return join(base, "node_modules", "@knolo", packageName, "bin", file + ".mjs");
}
const cli = binary("cli", "knolo");
const box = binary("box", "knolo-box");

function run(bin, ...args) {
  const p = spawnSync(process.execPath, [bin, ...args], {
    cwd: root, env, encoding: "utf8", timeout: 30000,
  });
  if (p.error) throw p.error;
  assert.equal(p.status, 0, p.stderr + p.stdout);
  return p.stdout;
}

function build() {
  // Copy only the three public documents into a fresh, fixed-name source root.
  const src = join(root, "csv-guides");
  mkdirSync(src);
  for (const [name] of fixtures) {
    const data = readFileSync(join(base, "src", name), "utf8").replaceAll("\r\n", "\n");
    writeFileSync(join(src, name), data);
  }
  write(join(root, "box.json"), {
    output, grokHome: root,
    scopes: {
      files: { roots: [src] }, skills: { roots: [] },
      memory: { roots: [] }, transcripts: { roots: [] },
    },
  });
  run(box, "build", "--config", "box.json");
  const pins = json(join(output, "pins.json"));
  assert.deepEqual(Object.keys(pins.scopes), ["files"]);
  const { sha256, stateRoot } = pins.scopes.files;
  assert.equal(createHash("sha256").update(readFileSync(image)).digest("hex"), sha256);
  run(box, "export", "--config", "box.json", "--out", "checked", "--license", "Apache-2.0");
  return { sha256, stateRoot };
}

async function withMcp(pin, work) {
  const config = join(root, "mcp.json");
  write(config, {
    agentId: "box", auditDir: join(root, "audit"),
    mounts: [{ id: "files", path: image, ...pin, policyPath: join(output, "policy.json"),
               agents: ["box"], principal: "box:reader" }],
  });
  const child = spawn(process.execPath, [binary("mcp", "knolo-mcp"), "--config", config],
                      { cwd: root, env, stdio: ["pipe", "pipe", "inherit"] });
  const closed = new Promise(resolve => child.once("close", resolve));
  const deadline = setTimeout(() => child.kill(), 30000);
  const lines = createInterface({ input: child.stdout })[Symbol.asyncIterator]();
  let id = 0;
  const send = message => child.stdin.write(JSON.stringify({ jsonrpc: "2.0", ...message }) + "\n");
  async function rpc(method, params) {
    send({ method, params, id: ++id });
    for (;;) {
      const line = await lines.next();
      assert(!line.done, "MCP closed before responding");
      const answer = JSON.parse(line.value);
      if (answer.id !== id) continue;
      assert(!answer.error, JSON.stringify(answer.error));
      assert(!answer.result.isError, JSON.stringify(answer.result.content));
      return answer.result;
    }
  }
  try {
    await rpc("initialize", { protocolVersion: "2025-06-18", capabilities: {},
                              clientInfo: { name: "csv-demo", version: "1.0.0" } });
    send({ method: "notifications/initialized" });
    await work(async query => {
      const result = await rpc("tools/call", {
        name: "knolo_search", arguments: { query, imageIds: ["files"], limit: 3 },
      });
      return result.structuredContent;
    });
  } finally {
    child.stdin.end();
    await closed;
    clearTimeout(deadline);
  }
}
function verify(path, pack) {
  const verify = JSON.parse(run(cli, "receipt", "verify", path, "--pack", pack));
  const cite = JSON.parse(run(cli, "receipt", "cite", path, "--pack", pack));
  return { verify, cite };
}

async function smoke() {
  const pin = build();
  const bundle = join(root, "receipt.json");
  await withMcp(pin, async search => {
    for (const [filename, title] of fixtures) {
      const answer = await search('"' + title + '"');
      const first = answer.hits[0];
      assert(first?.excerpt.includes("csv-guides/" + filename), "Wrong source: " + title);
      assert.equal(first.stateRoot, pin.stateRoot);
      console.log("Found", filename);
      if (filename === "03-release-check.md") {
        run(cli, "receipt", "export", first.receiptId, "--config", "mcp.json",
            "--out", bundle, "--redact");
      }
    }
    assert.equal((await search('"fictional quartz harbor"')).hits.length, 0);
  });
  const { verify: checked, cite } = verify(bundle, image);
  console.log("Verified a fresh receipt", pin);
  if (process.argv.includes("--build")) {
    mkdirSync(saved, { recursive: true });
    copyFileSync(image, join(saved, "files.v5"));
    copyFileSync(bundle, join(saved, "receipt.json"));
    write(join(saved, "pin.json"), pin);
    write(join(saved, "verify.json"), checked);
    write(join(saved, "cite.json"), cite);
  }
  const storedImage = join(saved, "files.v5");
  assert.deepEqual(pin, json(join(saved, "pin.json")));
  assert(readFileSync(storedImage).equals(readFileSync(image)), "Stale image");
  const replay = verify(join(saved, "receipt.json"), storedImage);
  assert.deepEqual(replay.verify, json(join(saved, "verify.json")));
  assert.deepEqual(replay.cite, json(join(saved, "cite.json")));
  // A changed hit count must not survive a replay of the original result.
  const altered = json(join(saved, "receipt.json"));
  assert.equal(altered.receipt.query, '"' + fixtures[2][1] + '"');
  assert.equal(altered.receipt.hitCount, 1);
  altered.receipt.hitCount++;
  write(join(root, "altered.json"), altered);
  const rejection = spawnSync(process.execPath,
    [cli, "receipt", "verify", "altered.json", "--pack", storedImage],
    { cwd: root, env, timeout: 30000 });
  if (rejection.error) throw rejection.error;
  assert(rejection.status > 0, "Modified receipt unexpectedly passed verification");
  console.log("Modified hit count correctly rejected.");
  for (const name of readdirSync(saved)) {
    const value = readFileSync(join(saved, name), "utf8");
    assert(!value.includes(base) && !value.includes(root) &&
      !/[A-Za-z]:[\\/]|\/Users\/|\/home\/|\/tmp\//.test(value), "Local path in " + name);
  }
  console.log("Saved image, verify and cite outputs match.");
}

try {
  await smoke();
} finally {
  rmSync(root, { recursive: true, force: true });
}
