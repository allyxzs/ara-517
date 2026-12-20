import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync, existsSync } from "node:fs";

const root = new URL("../", import.meta.url);
const app = readFileSync(new URL("src/App.tsx", root), "utf8");
const vite = readFileSync(new URL("vite.config.ts", root), "utf8");
const html = readFileSync(new URL("index.html", root), "utf8");
const pkg = JSON.parse(readFileSync(new URL("package.json", root), "utf8"));

test("entry files and scripts exist", () => {
  for (const f of ["index.html", "src/App.tsx", "src/main.tsx", "vite.config.ts"]) {
    assert.ok(existsSync(new URL(f, root)), f);
  }
  assert.match(pkg.scripts.build, /vite build/);
});

test("all API calls stay same-origin through the /api proxy", () => {
  assert.match(app, /const API='';/);
  assert.doesNotMatch(app, /fetch\(['"`]https?:\/\//);
  for (const route of ["/api/demo", "/api/upload", "/api/analyze", "/api/report"]) {
    assert.ok(app.includes(route), route);
  }
  assert.match(vite, /'\/api':\{target:env\.API_TARGET\|\|'http:\/\/localhost:8000'/);
});

test("index is pt-BR with title and root mount", () => {
  assert.match(html, /lang="pt-BR"/);
  assert.match(html, /<title>ARA 517/);
  assert.match(html, /id="root"/);
});

test("demo fallback is explicit when the API is unavailable", () => {
  assert.match(app, /API indisponível/);
  assert.match(app, /setDemo\(true\)/);
});
