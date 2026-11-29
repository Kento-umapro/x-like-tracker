#!/usr/bin/env node
// log.py の Node 版（Python が無い環境用）。data.json に追記して index.html を作り直す。
//   node log.js --dir kanematsu --search 20 --q クレーンゲーム --followers 2
//   node log.js --dir kanematsu --foryou 4 --time 17:20
// index.html は「const DATA = ...;」の行だけを差し替える（無ければ ryo/index.html をひな形にする）。
const fs = require("fs");
const path = require("path");

const BASE = __dirname;
const args = process.argv.slice(2);
const opt = (name, def = null) => {
  const i = args.indexOf("--" + name);
  return i >= 0 ? args[i + 1] : def;
};
const flag = (name) => args.includes("--" + name);
const num = (name) => (opt(name) == null ? null : parseInt(opt(name), 10));

const jst = new Date(Date.now() + 9 * 3600 * 1000).toISOString(); // JST 固定
const today = jst.slice(0, 10);
const nowHM = jst.slice(11, 16);

const dsdir = opt("dir") ? path.resolve(BASE, opt("dir")) : BASE;
const datafile = path.join(dsdir, "data.json");
const d = JSON.parse(fs.readFileSync(datafile, "utf8"));
const days = (d.days = d.days || []);
const date = opt("date", today);

let row = days.find((r) => r.date === date);
if (!row) {
  row = { date, foryou: 0, following: 0, search: 0, followers: null, followingCount: null };
  days.push(row);
}
const fy = num("foryou") || 0, fl = num("following") || 0, s = num("search") || 0;
if (flag("replace")) {
  row.foryou = fy; row.following = fl; row.search = s;
} else {
  row.foryou = (row.foryou || 0) + fy;
  row.following = (row.following || 0) + fl;
  row.search = (row.search || 0) + s;
}
if (num("followers") != null) row.followers = num("followers");
if (num("following-count") != null) row.followingCount = num("following-count");
if (num("received") != null) row.likesReceived = num("received");
if (!flag("no-run") && !flag("replace") && (fy || fl || s)) {
  // 同じ時刻のランがあれば1マスにまとめる（検索はワード別に qs へ）
  const t = opt("time") || nowHM;
  row.runs = row.runs || [];
  let run = row.runs.find((r) => r.t === t);
  if (!run) { run = { t, fy: 0, fl: 0 }; row.runs.push(run); }
  run.fy = (run.fy || 0) + fy;
  run.fl = (run.fl || 0) + fl;
  if (s) {
    if (run.q && !run.qs) { run.qs = { [run.q]: run.s }; delete run.q; }
    run.s = (run.s || 0) + s;
    const q = opt("q") || "?";
    if (run.qs) run.qs[q] = (run.qs[q] || 0) + s;
    else if (run.s === s) run.q = q;
    else run.qs = { [q]: s };
  }
  if (num("followers") != null) run.f = num("followers");
  if (flag("warn")) run.w = 1;
}
days.sort((a, b) => (a.date < b.date ? -1 : 1));
d.updated = today + " " + nowHM;
fs.writeFileSync(datafile, JSON.stringify(d, null, 2) + "\n", "utf8");
console.log("記録:", JSON.stringify(row));

// build
const out = path.join(dsdir, "index.html");
const tpl = fs.existsSync(out) ? out : path.join(BASE, "ryo", "index.html");
let html = fs.readFileSync(tpl, "utf8");
const lines = html.split("\n");
const i = lines.findIndex((l) => l.startsWith("const DATA = "));
if (i < 0) throw new Error("const DATA の行が見つかりません: " + tpl);
lines[i] = "const DATA = " + JSON.stringify(d) + ";";
html = lines.join("\n").replace(
  /<meta name="description" content="[^"]*">/,
  `<meta name="description" content="@${d.account} の日々のいいね数とフォロワー増減の記録">`
);
fs.writeFileSync(out, html, "utf8");
console.log("built:", out, `(${days.length} days)`);
