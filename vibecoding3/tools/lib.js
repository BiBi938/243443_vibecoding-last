// 커스텀 명령어(.claude/commands)가 함께 쓰는 Node 도우미. 외부 패키지 없이 Node 18+에서 돌아간다.
// questions.js와 app.js는 브라우저용 파일이라, 필요한 부분만 vm으로 불러온다.
"use strict";

const fs = require("fs");
const path = require("path");
const vm = require("vm");

const ROOT = path.resolve(__dirname, "..");
const RESULTS_DIR = path.join(ROOT, "results");
const REPORTS_DIR = path.join(ROOT, "reports");
const EXPORT_FORMAT = "quiz-results";
const MODES = { all: "전체도전", category: "카테고리별", speed: "스피드퀴즈" };
const ID_PREFIX = { history: "h", science: "s", geography: "g", general: "n" };

function readText(file) {
  return fs.readFileSync(path.join(ROOT, file), "utf8");
}

// questions.js를 실행해 QUESTIONS, CATEGORIES를 꺼낸다.
function loadQuestions() {
  const code = readText("questions.js");
  return vm.runInNewContext(`${code}\n;({ QUESTIONS, CATEGORIES })`, {}, { filename: "questions.js" });
}

// app.js에서 상수 블록을 잘라 온다. 못 찾으면 바로 알린다(조용히 기본값을 쓰지 않는다).
function extract(source, pattern, name) {
  const match = source.match(pattern);
  if (!match) throw new Error(`app.js에서 ${name}을(를) 찾지 못했습니다. app.js 구조가 바뀌었는지 확인하세요.`);
  return match[0];
}

function appSource() {
  return readText("app.js");
}

// app.js의 validateQuestions()를 그대로 실행한다. DOM에 기대지 않는 함수라 상수만 같이 넣으면 된다.
function runValidateQuestions() {
  const src = appSource();
  const parts = [
    extract(src, /const QUESTIONS_PER_CATEGORY = \d+;/, "QUESTIONS_PER_CATEGORY"),
    extract(src, /const CHOICES_PER_QUESTION = \d+;/, "CHOICES_PER_QUESTION"),
    extract(src, /const DIFFICULTIES = \{[\s\S]*?\n\};/, "DIFFICULTIES"),
    extract(src, /function validateQuestions\(\) \{[\s\S]*?\n\}/, "validateQuestions()")
  ];
  const errors = [];
  const sandbox = { console: { error: (msg) => errors.push(String(msg).replace(/^\[문제 데이터 오류\] /, "")) } };
  const code = `${readText("questions.js")}\n${parts.join("\n")}\n;({ ok: validateQuestions(), perCategory: QUESTIONS_PER_CATEGORY, difficulties: DIFFICULTIES })`;
  const result = vm.runInNewContext(code, sandbox, { filename: "validate.js" });
  return { ok: result.ok, errors, perCategory: result.perCategory, difficulties: result.difficulties };
}

// 점수 규칙 상수 (샘플 기록을 만들 때 앱과 같은 규칙으로 계산하려고 읽는다)
function scoringRules() {
  const src = appSource();
  const num = (name) => Number(extract(src, new RegExp(`const ${name} = (\\d+);`), name).match(/(\d+);/)[1]);
  const combo = vm.runInNewContext(`(${extract(src, /const COMBO_BONUS = \{[^}]*\}/, "COMBO_BONUS").replace("const COMBO_BONUS = ", "")})`);
  const { difficulties } = runValidateQuestions();
  return {
    basePoints: num("BASE_POINTS"),
    timeLimitMs: num("TIME_LIMIT_MS"),
    fastAnswerMs: num("FAST_ANSWER_MS"),
    fastBonus: num("FAST_BONUS"),
    noHintBonus: num("NO_HINT_BONUS"),
    speedQuestions: num("SPEED_QUESTIONS"),
    comboBonus: combo,
    multipliers: Object.fromEntries(Object.entries(difficulties).map(([k, v]) => [k, v.multiplier]))
  };
}

function allQuestions(data = loadQuestions()) {
  return data.CATEGORIES.flatMap(({ key }) => (data.QUESTIONS[key] || []).map((q, i) => ({ ...q, category: key, order: i })));
}

// questions-verification.md에서 표에 기록된 문제 id 모으기
function verifiedIds() {
  const file = path.join(ROOT, "questions-verification.md");
  if (!fs.existsSync(file)) return new Set();
  const ids = new Set();
  fs.readFileSync(file, "utf8").split("\n").forEach((line) => {
    const m = line.match(/^\|\s*([hsgn]\d{2})\s*\|/);
    if (m) ids.add(m[1]);
  });
  return ids;
}

// 앱과 같은 순위 규칙: 점수 높은 순 → 소요 시간 짧은 순 → 먼저 기록한 순
function compareRecords(a, b) {
  return b.score - a.score || a.elapsedSec - b.elapsedSec || a.playedAt.localeCompare(b.playedAt);
}

function isValidRecord(r) {
  return r && typeof r.id === "string" && Object.hasOwn(MODES, r.mode) && typeof r.score === "number" &&
    typeof r.correct === "number" && typeof r.total === "number" && r.total > 0 &&
    typeof r.elapsedSec === "number" && typeof r.playedAt === "string";
}

// results/*.json(프로필 화면 EXPORT RECORDS 파일)을 읽는다.
// 같은 플레이어 파일을 여러 번 내도 기록 id가 같으면 한 번만 센다.
function loadResults(dir = RESULTS_DIR) {
  const report = { files: [], skipped: [], players: [], records: [], duplicates: 0, invalidRecords: 0, hasSample: false };
  if (!fs.existsSync(dir)) return report;
  const players = new Map();
  const seen = new Set();
  fs.readdirSync(dir).filter((f) => f.toLowerCase().endsWith(".json")).sort().forEach((file) => {
    let data;
    try {
      data = JSON.parse(fs.readFileSync(path.join(dir, file), "utf8"));
    } catch (error) {
      report.skipped.push({ file, reason: `JSON을 읽지 못함 (${error.message})` });
      return;
    }
    if (!data || data.format !== EXPORT_FORMAT || !data.player || typeof data.player.id !== "string" || !Array.isArray(data.records)) {
      report.skipped.push({ file, reason: `퀴즈 기록 내보내기 파일 형식(format: "${EXPORT_FORMAT}")이 아님` });
      return;
    }
    report.files.push(file);
    if (data.sample) report.hasSample = true;
    const p = data.player;
    const player = players.get(p.id) || { id: p.id, nickname: p.nickname || "PLAYER", avatar: p.avatar || "", group: p.group || "", sample: Boolean(data.sample), files: [] };
    // 같은 플레이어의 파일이 여럿이면 가장 늦게 내보낸 파일의 이름표를 쓴다.
    if (!player.exportedAt || (data.exportedAt || "") > player.exportedAt) {
      Object.assign(player, { nickname: p.nickname || player.nickname, avatar: p.avatar || player.avatar, group: p.group || "", exportedAt: data.exportedAt || "" });
    }
    player.files.push(file);
    players.set(p.id, player);
    data.records.forEach((r) => {
      if (!isValidRecord(r)) {
        report.invalidRecords += 1;
        return;
      }
      const key = `${p.id}:${r.id}`;
      if (seen.has(key)) {
        report.duplicates += 1;
        return;
      }
      seen.add(key);
      report.records.push({ ...r, playerId: p.id });
    });
  });
  report.players = [...players.values()];
  const byId = new Map(report.players.map((pl) => [pl.id, pl]));
  report.records.forEach((r) => {
    r.player = byId.get(r.playerId).nickname;
  });
  return report;
}

function ensureDir(dir) {
  fs.mkdirSync(dir, { recursive: true });
}

function writeFile(file, content) {
  const full = path.isAbsolute(file) ? file : path.join(ROOT, file);
  ensureDir(path.dirname(full));
  fs.writeFileSync(full, content, "utf8");
  return path.relative(ROOT, full).split(path.sep).join("/");
}

function pct(n, d) {
  return d === 0 ? 0 : Math.round((n / d) * 1000) / 10;
}

function today() {
  const d = new Date();
  const pad = (n) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
}

// 마크다운 표
function table(headers, rows) {
  const esc = (v) => String(v ?? "").replace(/\|/g, "\\|").replace(/\n/g, " ");
  return [
    `| ${headers.map(esc).join(" | ")} |`,
    `| ${headers.map(() => "---").join(" | ")} |`,
    ...rows.map((row) => `| ${row.map(esc).join(" | ")} |`)
  ].join("\n");
}

// --out 파일 옵션
function argValue(name) {
  const i = process.argv.indexOf(name);
  return i === -1 ? null : process.argv[i + 1] || null;
}

module.exports = {
  ROOT, RESULTS_DIR, REPORTS_DIR, MODES, ID_PREFIX, EXPORT_FORMAT,
  loadQuestions, runValidateQuestions, scoringRules, allQuestions, verifiedIds,
  compareRecords, loadResults, ensureDir, writeFile, pct, today, table, argValue
};
