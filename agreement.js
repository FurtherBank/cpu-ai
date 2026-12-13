#!/usr/bin/env node

import { access, mkdir, readdir, readFile, rename, unlink, writeFile } from "node:fs/promises";
import { constants } from "node:fs";
import { homedir } from "node:os";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const scriptDirectory = dirname(fileURLToPath(import.meta.url));

const agreements = {
  codex: {
    source: resolve(scriptDirectory, "../.codex/agreements/AGENTS.codex.md"),
    rulesDirectory: resolve(scriptDirectory, "rules"),
    target: resolve(homedir(), ".codex/AGENTS.md"),
  },
};

const usage = `Usage: node .codex/agreement.js [agent] [--check | --dry-run]

Synchronize the workspace agreement to the selected agent's default AGENTS.md. Rules are inlined unless they set
alwaysApply: false; those are listed in a compact on-demand index instead.

Agents:
  codex  Sync agreements/AGENTS.codex.md, inlined rules/* and the on-demand rule index to ~/.codex/AGENTS.md (default)

Options:
  --check    Exit non-zero if the target differs from the agreement.
  --dry-run  Report whether a write would occur without changing files.
  --help      Show this message.`;

function fail(message) {
  console.error(`agreement: ${message}`);
  process.exitCode = 1;
}

function parseArguments(args) {
  let agent = "codex";
  let mode = "sync";

  for (const argument of args) {
    if (argument === "--help" || argument === "-h") {
      console.log(usage);
      process.exit(0);
    }
    if (argument === "--check") {
      mode = "check";
      continue;
    }
    if (argument === "--dry-run") {
      mode = "dry-run";
      continue;
    }
    if (argument.startsWith("-")) {
      throw new Error(`unknown option: ${argument}`);
    }
    if (agent !== "codex") {
      throw new Error("only one agent may be specified");
    }
    agent = argument;
  }

  return { agent, mode };
}

async function readIfPresent(path) {
  try {
    return await readFile(path, "utf8");
  } catch (error) {
    if (error.code === "ENOENT") {
      return null;
    }
    throw error;
  }
}

async function listRuleFiles(directory, relativeDirectory = "") {
  const entries = await readdir(directory, { withFileTypes: true });
  const files = [];

  for (const entry of entries.sort((left, right) => left.name.localeCompare(right.name))) {
    const relativePath = relativeDirectory ? `${relativeDirectory}/${entry.name}` : entry.name;
    const absolutePath = resolve(directory, entry.name);

    if (entry.isDirectory()) {
      files.push(...await listRuleFiles(absolutePath, relativePath));
    } else if (entry.isFile()) {
      files.push({ absolutePath, relativePath });
    }
  }

  return files;
}

function parseFrontmatter(content) {
  const match = content.match(/^---\r?\n([\s\S]*?)\r?\n---\r?\n?/);
  const meta = {};

  if (match) {
    for (const line of match[1].split(/\r?\n/)) {
      const field = line.match(/^([A-Za-z][\w-]*):\s*(.*)$/);
      if (field) {
        meta[field[1]] = field[2].trim();
      }
    }
  }

  return meta;
}

// Only a rule that explicitly sets `alwaysApply: false` is kept out of the inlined
// content (listed in an on-demand index instead); every other rule is inlined as before.
function isOnDemand(meta) {
  return meta.alwaysApply === "false";
}

function buildOnDemandIndex(onDemandRules) {
  const lines = onDemandRules.map(({ relativePath, meta }) => {
    const description = meta.description || "（无描述）";
    const scope = meta.globs ? `；适用文件：\`${meta.globs}\`` : "";
    return `- \`.codex/rules/${relativePath}\`：${description}${scope}`;
  });

  return `<!-- Source: .codex/rules (on-demand index) -->\n\n## 按需规则索引\n\n以下规则未内联到本文件；任务命中其适用条件时，再读取对应规则文件：\n\n${lines.join("\n")}\n`;
}

async function buildDesiredContent({ source, rulesDirectory }) {
  await access(source, constants.R_OK);
  await access(rulesDirectory, constants.R_OK);

  const agreement = await readFile(source, "utf8");
  const ruleFiles = await listRuleFiles(rulesDirectory);
  const rules = await Promise.all(ruleFiles.map(async ({ absolutePath, relativePath }) => {
    const content = await readFile(absolutePath, "utf8");
    return { relativePath, content, meta: parseFrontmatter(content) };
  }));

  const inlined = rules.filter(({ meta }) => !isOnDemand(meta));
  const onDemand = rules.filter(({ meta }) => isOnDemand(meta));

  const withInlined = inlined.reduce(
    (content, { relativePath, content: rule }) => `${content.replace(/\n*$/, "")}\n\n<!-- Source: .codex/rules/${relativePath} -->\n\n${rule}`,
    agreement,
  );

  if (onDemand.length === 0) {
    return withInlined;
  }

  return `${withInlined.replace(/\n*$/, "")}\n\n${buildOnDemandIndex(onDemand)}`;
}

async function syncAgreement({ source, rulesDirectory, target }, mode) {
  const desired = await buildDesiredContent({ source, rulesDirectory });
  const current = await readIfPresent(target);

  if (current === desired) {
    console.log(`Up to date: ${target}`);
    return;
  }

  if (mode === "check") {
    fail(`out of sync: ${target}`);
    return;
  }

  if (mode === "dry-run") {
    console.log(`Would sync: ${source} -> ${target}`);
    return;
  }

  await mkdir(dirname(target), { recursive: true });
  const temporaryTarget = `${target}.tmp-${process.pid}`;

  try {
    await writeFile(temporaryTarget, desired, "utf8");
    await rename(temporaryTarget, target);
  } finally {
    await unlink(temporaryTarget).catch((error) => {
      if (error.code !== "ENOENT") {
        throw error;
      }
    });
  }

  console.log(`Synced: ${source} -> ${target}`);
}

try {
  const { agent, mode } = parseArguments(process.argv.slice(2));
  const agreement = agreements[agent];

  if (!agreement) {
    throw new Error(`unknown agent: ${agent}. Available agents: ${Object.keys(agreements).join(", ")}`);
  }

  await syncAgreement(agreement, mode);
} catch (error) {
  fail(error.message);
}
