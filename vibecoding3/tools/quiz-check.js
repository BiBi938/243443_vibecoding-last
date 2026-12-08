// /quiz-check: 모든 퀴즈 문제가 규칙대로 들어 있는지 자동으로 검증한다. 파일은 고치지 않는다.
// 오류가 하나라도 있으면 종료 코드 1을 돌려준다. 그래서 `/quiz-check && /quiz-stats`처럼 체이닝하면
// 검증에 실패했을 때 다음 명령이 실행되지 않는다. 경고는 종료 코드에 영향을 주지 않는다.
//
// 사용: node tools/quiz-check.js [--out reports/quiz-check.md] [--json]
"use strict";

const lib = require("./lib");

// 비교용으로 공백·문장부호를 지운다.
function normalize(text) {
  return String(text).toLowerCase().replace(/[\s.,!?·'"‘’“”()\[\]~\-]/g, "");
}

// 글자 2개씩 묶은 조각(bigram)이 얼마나 겹치는지(자카드 유사도, 0~1)
function similarity(a, b) {
  const grams = (s) => {
    const set = new Set();
    for (let i = 0; i < s.length - 1; i++) set.add(s.slice(i, i + 2));
    return set;
  };
  const A = grams(normalize(a));
  const B = grams(normalize(b));
  if (A.size === 0 || B.size === 0) return 0;
  let inter = 0;
  A.forEach((g) => { if (B.has(g)) inter += 1; });
  return inter / (A.size + B.size - inter);
}

const SIMILAR_THRESHOLD = 0.6; // 이 이상이면 비슷한 문제로 경고

function sentences(text) {
  return String(text).split(/(?<=[.!?])\s+/).filter((s) => s.trim()).length;
}

function check() {
  const data = lib.loadQuestions();
  const validation = lib.runValidateQuestions();
  const list = lib.allQuestions(data);
  const verified = lib.verifiedIds();
  const errors = validation.errors.map((message) => ({ id: "-", message: `validateQuestions(): ${message}` }));
  const warnings = [];
  const err = (id, message) => errors.push({ id, message });
  const warn = (id, message) => warnings.push({ id, message });

  // 1. id: 전체에서 하나뿐, 과목 접두어와 맞는지
  const ids = new Map();
  list.forEach((q) => {
    if (typeof q.id !== "string" || !/^[a-z]\d{2}$/.test(q.id)) err(q.id || `${q.category} ${q.order + 1}번`, "id 형식이 '과목 접두어 + 두 자리 숫자'(예: h01)가 아님");
    else if (lib.ID_PREFIX[q.category] && q.id[0] !== lib.ID_PREFIX[q.category]) err(q.id, `${q.category} 문제인데 id 접두어가 '${lib.ID_PREFIX[q.category]}'가 아님`);
    if (ids.has(q.id)) err(q.id, `id가 겹침 (${ids.get(q.id)}번째 문제와 같음)`);
    ids.set(q.id, q.order + 1);
  });

  // 2. 문제 하나 안의 형식
  list.forEach((q) => {
    ["question", "explanation"].forEach((field) => {
      if (typeof q[field] !== "string" || !q[field].trim()) err(q.id, `${field}가 비어 있음`);
    });
    if (Array.isArray(q.choices)) {
      if (q.choices.some((c) => typeof c !== "string" || !c.trim())) err(q.id, "빈 보기가 있음");
      const norm = q.choices.map(normalize);
      const dup = norm.filter((c, i) => norm.indexOf(c) !== i);
      if (dup.length) err(q.id, `보기가 겹침: ${q.choices.filter((c) => dup.includes(normalize(c))).join(", ")}`);
    }
    if (typeof q.explanation === "string" && sentences(q.explanation) > 2) warn(q.id, `해설이 ${sentences(q.explanation)}문장 (규칙: 1~2문장)`);
    if (!verified.has(q.id)) warn(q.id, "questions-verification.md에 검증 기록이 없음");
  });

  // 3. 문제끼리 중복: 같은 질문, 비슷한 질문
  for (let i = 0; i < list.length; i++) {
    for (let j = i + 1; j < list.length; j++) {
      const a = list[i];
      const b = list[j];
      if (normalize(a.question) === normalize(b.question)) {
        err(`${a.id}, ${b.id}`, "질문이 같음");
        continue;
      }
      const sim = similarity(a.question, b.question);
      const sameAnswer = Array.isArray(a.choices) && Array.isArray(b.choices) &&
        normalize(a.choices[a.answer]) === normalize(b.choices[b.answer]);
      if (sim >= SIMILAR_THRESHOLD) warn(`${a.id}, ${b.id}`, `질문이 비슷함 (유사도 ${sim.toFixed(2)})`);
      else if (sameAnswer && a.category === b.category) warn(`${a.id}, ${b.id}`, `같은 과목에서 정답이 같음 ('${a.choices[a.answer]}')`);
    }
  }

  // 4. 한국사: 배열 순서가 연도순인지, year가 해설에 나오는지
  data.CATEGORIES.filter((c) => c.chronological).forEach(({ key }) => {
    const qs = data.QUESTIONS[key] || [];
    qs.forEach((q, i) => {
      if (i > 0 && typeof q.year === "number" && typeof qs[i - 1].year === "number" && q.year < qs[i - 1].year) {
        warn(q.id, `연도순이 아님 (${qs[i - 1].id} ${qs[i - 1].year}년 다음에 ${q.year}년). 게임은 year로 다시 정렬하므로 출제에는 지장 없음`);
      }
      if (typeof q.year === "number" && typeof q.explanation === "string" && !q.explanation.includes(String(q.year))) {
        warn(q.id, `year(${q.year})가 해설에 나오지 않음. 해설 속 사건 연도와 같은지 확인`);
      }
    });
  });

  // 5. 난이도 정리: 과목별 분포
  const levels = Object.keys(validation.difficulties);
  const difficulty = data.CATEGORIES.map(({ key, name }) => {
    const qs = data.QUESTIONS[key] || [];
    const counts = Object.fromEntries(levels.map((l) => [l, qs.filter((q) => q.difficulty === l).map((q) => q.id)]));
    return { key, name, total: qs.length, counts };
  });
  const spread = levels.map((l) => difficulty.map((d) => d.counts[l].length));
  spread.forEach((counts, i) => {
    if (Math.max(...counts) - Math.min(...counts) > 1) {
      warn("-", `과목마다 ${levels[i]} 문제 수 차이가 2개 이상 (${difficulty.map((d, k) => `${d.name} ${counts[k]}`).join(", ")})`);
    }
  });

  return { total: list.length, perCategory: validation.perCategory, validateOk: validation.ok, errors, warnings, difficulty, levels };
}

function toMarkdown(r) {
  const lines = [];
  lines.push(`# /quiz-check 결과 (${lib.today()})`, "");
  lines.push(`- 검사한 문제: ${r.total}개 (과목마다 ${r.perCategory}개 필요)`);
  lines.push(`- validateQuestions(): ${r.validateOk ? "통과" : "실패"}`);
  lines.push(`- 오류 ${r.errors.length}개 · 경고 ${r.warnings.length}개 → **${r.errors.length === 0 ? "PASS" : "FAIL"}**`, "");
  lines.push("## 난이도 정리", "");
  lines.push(lib.table(["과목", "문제 수", ...r.levels.map((l) => l)], r.difficulty.map((d) => [
    d.name, d.total, ...r.levels.map((l) => `${d.counts[l].length} (${d.counts[l].join(" ") || "-"})`)
  ])), "");
  lines.push("## 오류", "");
  lines.push(r.errors.length ? lib.table(["id", "내용"], r.errors.map((e) => [e.id, e.message])) : "없음", "");
  lines.push("## 경고", "");
  lines.push(r.warnings.length ? lib.table(["id", "내용"], r.warnings.map((w) => [w.id, w.message])) : "없음", "");
  return lines.join("\n");
}

const result = check();
if (process.argv.includes("--json")) {
  console.log(JSON.stringify(result, null, 2));
} else {
  const md = toMarkdown(result);
  console.log(md);
  const out = lib.argValue("--out");
  if (out) console.log(`\n(저장: ${lib.writeFile(out, md)})`);
}
process.exitCode = result.errors.length === 0 ? 0 : 1;
