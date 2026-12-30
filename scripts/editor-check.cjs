// Verify activation and loopback-only URIs without assuming a native VS Code host.
const fs = require("node:fs"),
  vm = require("node:vm"),
  assert = require("node:assert/strict"),
  path = require("node:path");
const dir = path.resolve(process.argv[2]);
const manifest = JSON.parse(fs.readFileSync(path.join(dir, "package.json")));
const commands = new Map(),
  out = [];
const vscode = {
  commands: { registerCommand: (k, f) => commands.set(k, f) },
  Uri: { parse: (s) => new URL(s) },
  env: { openExternal: (uri) => out.push(uri.href) },
  workspace: { getConfiguration: () => ({ get: () => 8877 }) },
};
const moduleExports = {};
vm.runInNewContext(fs.readFileSync(path.join(dir, manifest.main), "utf8"), {
  exports: moduleExports,
  require: (name) => {
    assert.equal(name, "vscode");
    return vscode;
  },
});
moduleExports.activate({ subscriptions: [] });
for (const { command } of manifest.contributes.commands)
  commands.get(command)();
assert.deepEqual(
  out,
  ["overview", "audit", "environment"].map(
    (key) => "http://127.0.0.1:8877/#/" + key,
  ),
);
console.log("3 VSIX command links verified with host double");
