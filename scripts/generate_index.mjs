import fs from "node:fs";
import path from "node:path";

const ROOT = process.cwd();
const IGNORE = new Set(["index.json", "package.json", "package-lock.json"]);

const files = fs
  .readdirSync(ROOT)
  .filter((f) => f.endsWith(".json") && !IGNORE.has(f))
  .sort((a, b) => a.localeCompare(b));

const index = [];
for (const file of files) {
  const fullPath = path.join(ROOT, file);
  const raw = fs.readFileSync(fullPath, "utf8");
  const rule = JSON.parse(raw);

  const expectedName = path.basename(file, ".json");
  if (!rule.name || rule.name !== expectedName) {
    throw new Error(`${file}: "name" (${rule.name}) must match filename (${expectedName})`);
  }
  if (!rule.baseURL) {
    throw new Error(`${file}: missing required field "baseURL"`);
  }

  const stat = fs.statSync(fullPath);
  index.push({
    name: rule.name,
    version: String(rule.version || "1.0"),
    useNativePlayer: rule.useNativePlayer !== false,
    author: String(rule.author || ""),
    lastUpdate: Math.floor(stat.mtimeMs),
  });
}

fs.writeFileSync(path.join(ROOT, "index.json"), JSON.stringify(index, null, 2) + "\n", "utf8");
console.log(`Generated index.json with ${index.length} rules.`);
