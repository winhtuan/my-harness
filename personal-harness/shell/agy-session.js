#!/usr/bin/env node
// SessionStart của Antigravity. Chỉ đọc markdown đã sinh, không gọi model.

const fs = require("fs");
const path = require("path");

const HARNESS = path.resolve(__dirname, "..");

function emit(obj) {
  process.stdout.write(JSON.stringify(obj));
  process.exit(0);
}

function inject(text) {
  emit({
    injectSteps: [
      {
        systemMessage: {
          systemMessage: text,
        },
      },
    ],
  });
}

function readJson(file) {
  const raw = fs.readFileSync(file, "utf8").replace(/^\uFEFF/, "");
  return JSON.parse(raw);
}

function projectFor(cwd) {
  let config;
  try {
    config = readJson(path.join(HARNESS, "config.json"));
  } catch (e) {
    return null;
  }
  const current = path.resolve(cwd || "").toLowerCase();
  let best = null;
  let bestLen = -1;
  for (const [name, spec] of Object.entries(config.projects || {})) {
    for (const root of spec.roots || []) {
      const resolved = path.resolve(root).toLowerCase();
      const nested = current === resolved || current.startsWith(resolved + path.sep);
      if (nested && resolved.length > bestLen) {
        best = name;
        bestLen = resolved.length;
      }
    }
  }
  return best;
}

function readContext(project) {
  const generated = path.join(HARNESS, "data", "generated");
  const projectFile = project ? path.join(generated, project, "context.md") : "";
  const globalFile = path.join(generated, "global.md");
  if (projectFile && fs.existsSync(projectFile)) {
    return fs.readFileSync(projectFile, "utf8").replace(/^\uFEFF/, "").trim();
  }
  if (fs.existsSync(globalFile)) {
    return fs.readFileSync(globalFile, "utf8").replace(/^\uFEFF/, "").trim();
  }
  return "";
}

function handle(data) {
  if (data.hookEventName && data.hookEventName !== "SessionStart") {
    emit({});
  }
  const cwd = data.cwd || (Array.isArray(data.workspacePaths) ? data.workspacePaths[0] : "") || "";
  const project = projectFor(cwd);
  const body = readContext(project);
  const head = project
    ? "PERSONAL HARNESS — repo: " + project
    : "PERSONAL HARNESS — repo: không thuộc dự án đã đăng ký";
  if (!body) {
    inject(head + "\nChưa có file context đã sinh.");
  }
  inject(head + "\n\n" + body);
}

let input = "";
process.stdin.setEncoding("utf8");
process.stdin.on("data", (chunk) => {
  input += chunk;
});
process.stdin.on("end", () => {
  try {
    handle(JSON.parse(input.replace(/^\uFEFF/, "") || "{}"));
  } catch (e) {
    emit({});
  }
});
process.stdin.on("error", () => {
  emit({});
});
