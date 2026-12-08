// /quiz-daily가 쓰는 도우미. 일일 업데이트에서 계산·백업·리포트처럼 매번 똑같이 해야 하는 일을 맡는다.
//
//   node tools/quiz-daily.js plan                 ①②③④ 구조·분포·결손·중복 체크용 정보 (JSON)
//   node tools/quiz-daily.js backup <label>       ⑥ 데이터 백업 → backups/<날짜-시각>-<label>/
//   node tools/quiz-daily.js restore <백업 폴더>   실패했을 때 백업으로 되돌리기
//   node tools/quiz-daily.js report <백업 폴더>    ⑦ 백업과 지금을 비교해 reports/daily-<날짜>.md 작성
"use strict";

const fs = require("fs");
const path = require("path");
const { execFileSync } = require("child_process");
const lib = require("./lib");

// 일일 업데이트가 고칠 수 있는 파일 = 백업할 파일
const DATA_FILES = ["questions.js", "questions-verification.md", "app.js", "PRD.md"];
const BACKUP_DIR = path.join(lib.ROOT, "backups");
const LEVEL_PRIORITY = ["hard", "medium", "easy"]; // 모자란 난이도가 같으면 이 순서로 채운다

function stamp() {
  const d = new Date();
  const pad = (n) => String(n).padStart(2, "0");
  return `${d.getFullYear()}${pad(d.getMonth() + 1)}${pad(d.getDate())}-${pad(d.getHours())}${pad(d.getMinutes())}${pad(d.getSeconds())}`;
}

// ①~④: 지금 구조와 분포, 과목마다 채울 난이도와 다음 id, 중복 체크용 기존 질문·정답 목록
function plan() {
  const data = lib.loadQuestions();
  const validation = lib.runValidateQuestions();
  const levels = Object.keys(validation.difficulties);
  const list = lib.allQuestions(data);
  const categories = data.CATEGORIES.map(({ key, name, chronological }) => {
    const qs = list.filter((q) => q.category === key);
    const counts = Object.fromEntries(levels.map((l) => [l, qs.filter((q) => q.difficulty === l).length]));
    const min = Math.min(...Object.values(counts));
    const target = LEVEL_PRIORITY.find((l) => counts[l] === min);
    const prefix = lib.ID_PREFIX[key];
    const maxNum = Math.max(0, ...qs.map((q) => Number(String(q.id).slice(1)) || 0));
    const positions = [0, 1, 2, 3].map((i) => qs.filter((q) => q.answer === i).length);
    return {
      key, name, chronological: Boolean(chronological), count: qs.length, difficulty: counts,
      gap: { difficulty: target, reason: `${target}가 ${min}개로 가장 적음` },
      nextId: `${prefix}${String(maxNum + 1).padStart(2, "0")}`,
      suggestedAnswerIndex: positions.indexOf(Math.min(...positions)),
      answerPositions: positions,
      existing: qs.map((q) => ({ id: q.id, question: q.question, answer: q.choices[q.answer], ...(q.year ? { year: q.year } : {}) }))
    };
  });
  return {
    validateOk: validation.ok,
    validateErrors: validation.errors,
    perCategory: validation.perCategory,
    nextPerCategory: validation.perCategory + 1,
    files: DATA_FILES,
    categories
  };
}

function backup(label) {
  const safe = String(label || "manual").replace(/[^a-z0-9_-]/gi, "_");
  const dir = path.join(BACKUP_DIR, `${stamp()}-${safe}`);
  lib.ensureDir(dir);
  const files = DATA_FILES.filter((f) => fs.existsSync(path.join(lib.ROOT, f)));
  files.forEach((f) => fs.copyFileSync(path.join(lib.ROOT, f), path.join(dir, f)));
  if (fs.existsSync(lib.RESULTS_DIR)) {
    lib.ensureDir(path.join(dir, "results"));
    fs.readdirSync(lib.RESULTS_DIR).filter((f) => f.endsWith(".json"))
      .forEach((f) => fs.copyFileSync(path.join(lib.RESULTS_DIR, f), path.join(dir, "results", f)));
  }
  // 백업이 제대로 됐는지 크기로 확인한다.
  const bad = files.filter((f) => fs.statSync(path.join(dir, f)).size !== fs.statSync(path.join(lib.ROOT, f)).size);
  if (bad.length) throw new Error(`백업 확인 실패: ${bad.join(", ")}`);
  return path.relative(lib.ROOT, dir).split(path.sep).join("/");
}

function resolveBackup(dirArg) {
  if (!dirArg) throw new Error("백업 폴더를 적어 주세요. 예: backups/20261208-090000-before");
  const dir = path.resolve(lib.ROOT, dirArg);
  if (!dir.startsWith(BACKUP_DIR + path.sep) || !fs.existsSync(dir)) throw new Error(`백업 폴더가 없습니다: ${dirArg}`);
  return dir;
}

function restore(dirArg) {
  const dir = resolveBackup(dirArg);
  const restored = DATA_FILES.filter((f) => fs.existsSync(path.join(dir, f)));
  restored.forEach((f) => fs.copyFileSync(path.join(dir, f), path.join(lib.ROOT, f)));
  return restored;
}

function loadQuestionsFrom(file) {
  const vm = require("vm");
  return vm.runInNewContext(`${fs.readFileSync(file, "utf8")}\n;({ QUESTIONS, CATEGORIES })`);
}

function runCheck() {
  try {
    execFileSync(process.execPath, [path.join(__dirname, "quiz-check.js"), "--out", "reports/quiz-check.md"], { cwd: lib.ROOT, stdio: "pipe" });
    return "PASS";
  } catch {
    return "FAIL";
  }
}

// ⑦: 백업(작업 전)과 지금을 비교한 결과 리포트
function report(dirArg) {
  const dir = resolveBackup(dirArg);
  const before = lib.allQuestions(loadQuestionsFrom(path.join(dir, "questions.js")));
  const after = lib.allQuestions();
  const beforeById = new Map(before.map((q) => [q.id, q]));
  const afterIds = new Set(after.map((q) => q.id));
  const added = after.filter((q) => !beforeById.has(q.id));
  const changed = after.filter((q) => beforeById.has(q.id) && JSON.stringify({ ...beforeById.get(q.id), order: 0 }) !== JSON.stringify({ ...q, order: 0 }));
  const removed = before.filter((q) => !afterIds.has(q.id));
  const verified = lib.verifiedIds();
  const check = runCheck();
  const count = (list) => list.length;
  const byCat = (list) => Object.entries(lib.ID_PREFIX).map(([key]) => list.filter((q) => q.category === key).length).join(" / ");

  const L = [`# 일일 업데이트 리포트 (${lib.today()})`, ""];
  L.push(`- 작업 전 백업: \`${path.relative(lib.ROOT, dir).split(path.sep).join("/")}\``);
  L.push(`- 문제 수: ${count(before)} → ${count(after)} (한국사 / 과학 / 지리 / 일반상식: ${byCat(before)} → ${byCat(after)})`);
  L.push(`- 추가 ${added.length} · 수정 ${changed.length} · 삭제 ${removed.length}`);
  L.push(`- /quiz-check: **${check}** (reports/quiz-check.md)`, "");
  L.push("## 추가한 문제", "");
  L.push(added.length ? lib.table(["id", "난이도", "질문", "정답", "검증 기록"], added.map((q) => [q.id, q.difficulty, q.question, q.choices[q.answer], verified.has(q.id) ? "있음" : "**없음**"])) : "없음");
  if (changed.length) L.push("", "## 수정한 문제", "", lib.table(["id", "질문"], changed.map((q) => [q.id, q.question])));
  if (removed.length) L.push("", "## 삭제한 문제", "", lib.table(["id", "질문"], removed.map((q) => [q.id, q.question])));
  const md = L.join("\n");
  const file = lib.writeFile(`reports/daily-${lib.today()}.md`, `${md}\n`);
  return { md, file, check, added: added.length, missingVerification: added.filter((q) => !verified.has(q.id)).map((q) => q.id) };
}

const [cmd, arg] = process.argv.slice(2);
try {
  if (cmd === "plan") {
    console.log(JSON.stringify(plan(), null, 2));
  } else if (cmd === "backup") {
    console.log(`백업 완료: ${backup(arg)}`);
  } else if (cmd === "restore") {
    console.log(`되돌림: ${restore(arg).join(", ")}`);
  } else if (cmd === "report") {
    const r = report(arg);
    console.log(r.md);
    console.log(`\n(저장: ${r.file})`);
    if (r.check !== "PASS" || r.missingVerification.length) process.exitCode = 1;
  } else {
    console.error("사용: node tools/quiz-daily.js plan | backup <label> | restore <백업 폴더> | report <백업 폴더>");
    process.exitCode = 1;
  }
} catch (error) {
  console.error(error.message);
  process.exitCode = 1;
}
