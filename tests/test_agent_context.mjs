import assert from "node:assert/strict";
import { stat } from "node:fs/promises";
import { fileURLToPath } from "node:url";
import { dirname, resolve } from "node:path";

const root = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const bytes = (await stat(resolve(root, "AGENTS.md"))).size;
const limit = 8 * 1024;
assert.ok(bytes <= limit, `AGENTS.md is ${bytes} bytes; limit is ${limit}`);
console.log(`PASS: AGENTS.md ${bytes}/${limit} bytes`);
