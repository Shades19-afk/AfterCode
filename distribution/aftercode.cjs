#!/usr/bin/env node
// Use an isolated interpreter so an inspected project's Python modules cannot shadow the CLI.
const { spawn } = require("node:child_process");
const { resolve } = require("node:path");
const root = resolve(__dirname, "..");
const args = process.argv.slice(2);
const python =
  process.env.AFTERCODE_PYTHON ||
  (process.platform === "win32" ? "python" : "python3");
const boot =
  "import runpy,sys; sys.path.insert(0,sys.argv.pop(1)); runpy.run_module('aftercode.product',run_name='__main__')";
const child = spawn(python, ["-I", "-c", boot, root, ...args], {
  stdio: "inherit",
  cwd: args[0] === "serve" ? root : process.cwd(),
});
child.on("error", () => {
  console.error(
    "Python 3.12 unavailable. Set AFTERCODE_PYTHON to the absolute interpreter path.",
  );
  process.exitCode = 1;
});
child.on("exit", (code) => {
  process.exitCode = code ?? 1;
});
for (const signal of ["SIGINT", "SIGTERM"])
  process.on(signal, () => {
    if (!child.killed) child.kill(signal);
  });
