// 선생님 모드: 여러 플레이어의 퀴즈 결과를 모아(collect) 분석하고(analyze) 보고서로 만든다(report).
// 명령어 하나가 단계 하나를 맡고, /teacher-dashboard가 단계를 순서대로 잇는다.
//
//   node tools/teacher.js collect   results/*.json → reports/teacher/class-data.json
//   node tools/teacher.js analyze   class-data.json → reports/teacher/analysis.json
//   node tools/teacher.js report    analysis.json → teacher_report.html (등급 포함)
//   node tools/teacher.js export    보고서와 같은 데이터(graded.json) → report_detailed.csv
"use strict";

const fs = require("fs");
const path = require("path");
const lib = require("./lib");

const TEACHER_DIR = "reports/teacher";
const CLASS_DATA = `${TEACHER_DIR}/class-data.json`;
const ANALYSIS = `${TEACHER_DIR}/analysis.json`;
const REPORT_HTML = "teacher_report.html";
const GRADED = `${TEACHER_DIR}/graded.json`;
const REPORT_CSV = "report_detailed.csv";

const WEAK_RATE = 50;      // 반 전체 정답률이 이보다 낮은 문제는 '보충이 필요한 문제'
const MIN_SAMPLE = 3;      // 과목 강점·약점은 이만큼 풀어 본 과목에서만 고른다
const NEEDS_WORK_RATE = 60; // 약점 과목 정답률이 이보다 낮으면 코멘트에 '보충 필요', 아니면 '상대적 약점'

// 등급: 반 안에서의 순위로 매기는 상대 평가.
// 순위(난이도 가중 정답률 순)를 학생 수로 나눈 누적 비율이 기준 이하이면 그 등급, 모두 넘으면 F.
// 예) 8명: 1등 12.5% → A, 2~4등 → B, 5~6등 → C, 7등 87.5% → D, 8등 → F
// (처음에는 평균 정답률 절대 평가 A 90/B 80/C 70/D 60이었는데, 문제 수준에 따라 한 등급에 몰려 바꿈)
const GRADE_CUTS = [["A", 20], ["B", 50], ["C", 80], ["D", 95]];

function readJson(file) {
  const full = path.join(lib.ROOT, file);
  if (!fs.existsSync(full)) throw new Error(`${file}이 없습니다. 앞 단계 명령어를 먼저 실행하세요.`);
  return JSON.parse(fs.readFileSync(full, "utf8"));
}

// ----- 1. collect -----
function collect() {
  const results = lib.loadResults();
  if (results.records.length === 0) {
    throw new Error("results/ 폴더에 모을 기록이 없습니다. 학생들의 EXPORT RECORDS 파일을 results/에 넣으세요.");
  }
  const data = {
    collectedAt: new Date().toISOString(),
    hasSample: results.hasSample,
    files: results.files,
    skipped: results.skipped,
    duplicates: results.duplicates,
    invalidRecords: results.invalidRecords,
    players: results.players.map(({ id, nickname, avatar, group, sample }) => ({ id, nickname, avatar, group, sample })),
    records: results.records
  };
  lib.writeFile(CLASS_DATA, `${JSON.stringify(data, null, 2)}\n`);
  return data;
}

// ----- 2. analyze -----
function analyze() {
  const data = readJson(CLASS_DATA);
  const qdata = lib.loadQuestions();
  const questions = new Map(lib.allQuestions(qdata).map((q) => [q.id, q]));
  const cats = qdata.CATEGORIES.map(({ key, name }) => ({ key, name }));
  const { multipliers } = lib.scoringRules();

  const rate = (c, t) => lib.pct(c, t);
  const students = data.players.map((p) => {
    const rs = data.records.filter((r) => r.playerId === p.id);
    const answers = rs.flatMap((r) => r.answers || []);
    const correct = rs.reduce((n, r) => n + r.correct, 0);
    const total = rs.reduce((n, r) => n + r.total, 0);
    // 난이도 가중 정답률: hard 문제를 맞히면 더 크게 친다 (배수는 app.js와 같음)
    const wSum = answers.reduce((n, a) => n + (multipliers[a.difficulty] || 1), 0);
    const wCorrect = answers.reduce((n, a) => n + (a.correct ? multipliers[a.difficulty] || 1 : 0), 0);
    const byCategory = Object.fromEntries(cats.map(({ key }) => {
      const as = answers.filter((a) => a.category === key);
      return [key, { correct: as.filter((a) => a.correct).length, total: as.length, rate: rate(as.filter((a) => a.correct).length, as.length) }];
    }));
    const ranked = cats.filter(({ key }) => byCategory[key].total >= MIN_SAMPLE)
      .sort((a, b) => byCategory[b.key].rate - byCategory[a.key].rate);
    const missed = {};
    answers.filter((a) => !a.correct).forEach((a) => { missed[a.id] = (missed[a.id] || 0) + 1; });
    return {
      id: p.id, nickname: p.nickname, avatar: p.avatar, group: p.group,
      games: rs.length, correct, total, rate: rate(correct, total),
      weightedRate: wSum ? Math.round((wCorrect / wSum) * 1000) / 10 : rate(correct, total),
      bestScore: Object.fromEntries(Object.keys(lib.MODES).map((m) => [m, rs.filter((r) => r.mode === m).sort(lib.compareRecords)[0]?.score ?? null])),
      byCategory,
      strong: ranked.length ? ranked[0].key : null,
      weak: ranked.length > 1 ? ranked[ranked.length - 1].key : null,
      avgSec: answers.length ? Math.round(answers.reduce((n, a) => n + (a.ms || 0), 0) / answers.length / 100) / 10 : null,
      hintRate: rate(answers.filter((a) => a.hint).length, answers.length),
      timeouts: answers.filter((a) => a.timedOut).length,
      maxCombo: rs.reduce((m, r) => Math.max(m, r.maxCombo || 0), 0),
      lastPlayed: rs.map((r) => r.playedAt).sort().pop() || null,
      topMissed: Object.entries(missed).sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0])).slice(0, 3).map(([id, n]) => ({ id, times: n }))
    };
  }).filter((s) => s.games > 0);

  // 문항별 반 정답률
  const qstats = new Map();
  data.records.forEach((r) => (r.answers || []).forEach((a) => {
    const s = qstats.get(a.id) || { id: a.id, plays: 0, correct: 0, players: new Set() };
    s.plays += 1;
    if (a.correct) s.correct += 1;
    s.players.add(r.playerId);
    qstats.set(a.id, s);
  }));
  const questionStats = [...qstats.values()].filter((s) => questions.has(s.id)).map((s) => {
    const q = questions.get(s.id);
    return { id: s.id, category: q.category, difficulty: q.difficulty, question: q.question, answer: q.choices[q.answer], plays: s.plays, players: s.players.size, rate: rate(s.correct, s.plays) };
  }).sort((a, b) => a.rate - b.rate || a.id.localeCompare(b.id));

  const allAnswers = data.records.flatMap((r) => r.answers || []);
  const classSummary = {
    students: students.length,
    games: data.records.length,
    questions: students.reduce((n, s) => n + s.total, 0),
    rate: rate(students.reduce((n, s) => n + s.correct, 0), students.reduce((n, s) => n + s.total, 0)),
    byCategory: Object.fromEntries(cats.map(({ key }) => {
      const as = allAnswers.filter((a) => a.category === key);
      return [key, rate(as.filter((a) => a.correct).length, as.length)];
    })),
    byDifficulty: Object.fromEntries(Object.keys(multipliers).map((d) => {
      const as = allAnswers.filter((a) => a.difficulty === d);
      return [d, rate(as.filter((a) => a.correct).length, as.length)];
    })),
    period: [data.records.map((r) => r.playedAt).sort()[0], data.records.map((r) => r.playedAt).sort().pop()]
  };

  const analysis = {
    analyzedAt: new Date().toISOString(), hasSample: data.hasSample, categories: cats,
    classSummary, students, questionStats, weakQuestions: questionStats.filter((q) => q.rate < WEAK_RATE), weakRate: WEAK_RATE
  };
  lib.writeFile(ANALYSIS, `${JSON.stringify(analysis, null, 2)}\n`);
  return analysis;
}

// ----- 3. report: 등급 매기기 + HTML -----
// position: 0부터 센 순위, count: 학생 수
function gradeOf(position, count) {
  const cumulative = ((position + 1) / count) * 100;
  return (GRADE_CUTS.find(([, cut]) => cumulative <= cut) || ["F"])[0];
}

function assignGrades(students) {
  const sorted = students.slice().sort((a, b) => b.weightedRate - a.weightedRate || b.rate - a.rate || b.total - a.total || a.nickname.localeCompare(b.nickname));
  // 가중 정답률과 정답률이 모두 같은 학생은 같은 순위·같은 등급(앞 학생 기준)을 받는다.
  sorted.forEach((s, i) => {
    const prev = sorted[i - 1];
    const tie = prev && prev.weightedRate === s.weightedRate && prev.rate === s.rate;
    s.rank = tie ? prev.rank : i + 1;
    s.grade = gradeOf(s.rank - 1, sorted.length);
  });
  return { students: sorted, rule: `상대 평가(가중 정답률 순위): ${GRADE_CUTS.map(([g, c]) => `${g} 상위 ${c}%까지`).join(", ")}, 그 아래 F` };
}

function comment(s, cats) {
  const name = (key) => cats.find((c) => c.key === key)?.name;
  const parts = [];
  if (s.strong) parts.push(`${name(s.strong)} 강점(${s.byCategory[s.strong].rate}%)`);
  if (s.weak && s.weak !== s.strong) {
    const r = s.byCategory[s.weak].rate;
    parts.push(`${name(s.weak)} ${r < NEEDS_WORK_RATE ? "보충 필요" : "상대적 약점"}(${r}%)`);
  }
  if (s.hintRate >= 25) parts.push(`힌트 사용 ${s.hintRate}%로 많음`);
  if (s.timeouts >= 3) parts.push(`시간 초과 ${s.timeouts}번`);
  if (s.games <= 2) parts.push("참여 횟수 적음");
  return parts.join(" · ") || "고른 실력";
}

const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

// 정답률(0~100)을 셀 배경색으로. 낮을수록 붉게, 높을수록 금빛.
function heat(rate) {
  if (rate === null || Number.isNaN(rate)) return "";
  const t = Math.max(0, Math.min(1, rate / 100));
  const hue = Math.round(355 + (45 - 355 + 360) * t) % 360;
  return `background: hsl(${hue} 55% ${30 + t * 12}%)`;
}

function bar(rate) {
  return `<span class="bar" aria-hidden="true"><span style="width:${Math.max(0, Math.min(100, rate))}%"></span></span>`;
}

function renderHtml(analysis, graded) {
  const { classSummary: c, categories: cats } = analysis;
  const diffLabel = { easy: "EASY ×1", medium: "MEDIUM ×1.5", hard: "HARD ×2" };
  const catName = Object.fromEntries(cats.map((k) => [k.key, k.name]));
  const grades = ["A", "B", "C", "D", "F"].map((g) => [g, graded.students.filter((s) => s.grade === g).length]);
  const maxGrade = Math.max(1, ...grades.map(([, n]) => n));
  const date = (iso) => (iso ? iso.slice(0, 10).replace(/-/g, ".") : "-");

  return `<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>QUIZ SHOW 선생님 보고서</title>
<style>
  :root { --bg:#1c0d06; --panel:#4f2c1c; --inset:#2b160c; --gold:#f4c94a; --cream:#f0dfc0; --muted:#d1ad7f; --line:rgba(244,201,74,.2); --red:#c8283a; }
  * { box-sizing: border-box; }
  body { margin:0; font-family: "Pretendard","Apple SD Gothic Neo","Malgun Gothic",system-ui,sans-serif; color:var(--cream); background:linear-gradient(180deg,#5a3520,var(--bg) 420px); line-height:1.5; }
  main { max-width:1280px; margin:0 auto; padding:32px 20px 48px; display:flex; flex-direction:column; gap:24px; }
  h1 { margin:0; font-family: Georgia, serif; color:var(--gold); font-size:2rem; text-align:center; }
  h2 { margin:0 0 12px; font-size:1.15rem; color:var(--gold); }
  .sub { margin:4px 0 0; text-align:center; color:var(--muted); }
  .sample { padding:10px 14px; border:1px solid var(--red); background:rgba(110,11,25,.55); border-radius:8px; text-align:center; }
  section { background:var(--panel); border:1px solid var(--line); border-radius:10px; padding:20px; }
  .cards { display:grid; grid-template-columns:repeat(auto-fit,minmax(150px,1fr)); gap:10px; margin:0; padding:0; list-style:none; }
  .cards li { background:var(--inset); border:1px solid var(--line); border-radius:8px; padding:12px; text-align:center; }
  .cards span { display:block; font-size:.85rem; color:var(--muted); }
  .cards strong { font-family: Georgia, serif; font-size:1.5rem; color:var(--gold); }
  .two { display:grid; grid-template-columns:1fr; gap:24px; }
  @media (min-width:800px) { .two { grid-template-columns:1fr 1fr; } }
  .rows { margin:0; padding:0; list-style:none; display:flex; flex-direction:column; gap:8px; }
  .rows li { display:grid; grid-template-columns:7.5em 1fr 4.5em; gap:10px; align-items:center; }
  .rows b { text-align:right; font-weight:600; }
  .bar { display:block; height:12px; background:var(--inset); border:1px solid var(--line); border-radius:999px; overflow:hidden; }
  .bar span { display:block; height:100%; background:linear-gradient(90deg,#e0b860,var(--gold)); }
  .table-wrap { overflow-x:auto; }
  table { width:100%; border-collapse:collapse; font-size:.92rem; }
  th, td { padding:8px 6px; border-bottom:1px solid var(--line); text-align:center; white-space:nowrap; }
  th { color:var(--gold); font-weight:700; }
  td.left, th.left { text-align:left; white-space:normal; }
  td.name, th.name { text-align:left; white-space:nowrap; }
  td.comment { min-width:15em; }
  .students-table { font-size:.88rem; }
  td.heat { color:#fff; font-weight:600; }
  .grade { display:inline-block; min-width:2em; padding:1px 8px; border-radius:4px; font-weight:700; color:#1c0d06; }
  .g-A { background:#f4c94a; } .g-B { background:#c9d77a; } .g-C { background:#d1ad7f; } .g-D { background:#e08a5a; } .g-F { background:#c8283a; color:#fff; }
  .note { margin:10px 0 0; color:var(--muted); font-size:.9rem; }
  footer { text-align:center; color:var(--muted); font-size:.85rem; }
  @media print { body { background:#fff; color:#000; } section { border-color:#999; background:#fff; } h1,h2,th { color:#000; } .sample { color:#000; background:#fee; } td.heat { color:#000; } }
</style>
</head>
<body>
<main>
  <header>
    <h1>QUIZ SHOW 선생님 보고서</h1>
    <p class="sub">기간 ${date(c.period[0])} ~ ${date(c.period[1])} · 생성 ${esc(lib.today())}</p>
  </header>
  ${analysis.hasSample ? '<p class="sample">샘플 데이터가 들어 있는 보고서입니다. results/sample-*.json은 실습용으로 만든 가상 기록이며 실제 학생 기록이 아닙니다.</p>' : ""}

  <section aria-labelledby="s-summary">
    <h2 id="s-summary">반 전체 요약</h2>
    <ul class="cards">
      <li><span>학생</span><strong>${c.students}명</strong></li>
      <li><span>플레이</span><strong>${c.games}판</strong></li>
      <li><span>푼 문제</span><strong>${c.questions}</strong></li>
      <li><span>평균 정답률</span><strong>${c.rate}%</strong></li>
      <li><span>보충 필요 문제</span><strong>${analysis.weakQuestions.length}개</strong></li>
    </ul>
  </section>

  <div class="two">
    <section aria-labelledby="s-cat">
      <h2 id="s-cat">과목별 · 난이도별 정답률</h2>
      <ul class="rows">
        ${cats.map((k) => `<li><span>${esc(k.name)}</span>${bar(c.byCategory[k.key])}<b>${c.byCategory[k.key]}%</b></li>`).join("\n        ")}
        ${Object.entries(c.byDifficulty).map(([d, r]) => `<li><span>${esc(diffLabel[d] || d)}</span>${bar(r)}<b>${r}%</b></li>`).join("\n        ")}
      </ul>
    </section>
    <section aria-labelledby="s-grade">
      <h2 id="s-grade">등급 분포</h2>
      <ul class="rows">
        ${grades.map(([g, n]) => `<li><span><span class="grade g-${g}">${g}</span></span>${bar((n / maxGrade) * 100)}<b>${n}명</b></li>`).join("\n        ")}
      </ul>
      <p class="note">${esc(graded.rule)}</p>
    </section>
  </div>

  <section aria-labelledby="s-students">
    <h2 id="s-students">학생별 성적</h2>
    <div class="table-wrap"><table class="students-table">
      <thead><tr><th>순위</th><th class="name">학생</th><th>반</th><th>판</th><th>정답률</th><th>가중 정답률</th><th>등급</th>${Object.values(lib.MODES).map((m) => `<th>${esc(m)} 최고</th>`).join("")}<th>평균 응답</th><th>힌트</th><th class="left">코멘트</th></tr></thead>
      <tbody>
        ${graded.students.map((s) => `<tr><td>${s.rank}</td><td class="name">${esc(s.avatar)} ${esc(s.nickname)}</td><td>${esc(s.group || "-")}</td><td>${s.games}</td><td>${s.rate}% <small>(${s.correct}/${s.total})</small></td><td>${s.weightedRate}%</td><td><span class="grade g-${s.grade}">${s.grade}</span></td>${Object.keys(lib.MODES).map((m) => `<td>${s.bestScore[m] ?? "-"}</td>`).join("")}<td>${s.avgSec ?? "-"}초</td><td>${s.hintRate}%</td><td class="left comment">${esc(s.comment)}</td></tr>`).join("\n        ")}
      </tbody>
    </table></div>
    <p class="note">순위는 난이도 가중 정답률(HARD 정답을 2배로 셈) 순입니다. 정답률 = 맞힌 문제 / 푼 문제.</p>
  </section>

  <section aria-labelledby="s-heat">
    <h2 id="s-heat">학생 × 과목 정답률</h2>
    <div class="table-wrap"><table>
      <thead><tr><th class="left">학생</th>${cats.map((k) => `<th>${esc(k.name)}</th>`).join("")}</tr></thead>
      <tbody>
        ${graded.students.map((s) => `<tr><td class="left">${esc(s.avatar)} ${esc(s.nickname)}</td>${cats.map((k) => {
          const b = s.byCategory[k.key];
          return b.total ? `<td class="heat" style="${heat(b.rate)}">${b.rate}% <small>(${b.correct}/${b.total})</small></td>` : "<td>-</td>";
        }).join("")}</tr>`).join("\n        ")}
      </tbody>
    </table></div>
    <p class="note">붉을수록 정답률이 낮고, 금빛일수록 높습니다. 숫자로도 함께 표시합니다.</p>
  </section>

  <section aria-labelledby="s-weak">
    <h2 id="s-weak">보충이 필요한 문제 (반 정답률 ${analysis.weakRate}% 미만)</h2>
    ${analysis.weakQuestions.length ? `<div class="table-wrap"><table>
      <thead><tr><th>id</th><th>과목</th><th>난이도</th><th class="left">질문</th><th class="left">정답</th><th>정답률</th><th>풀이 수</th></tr></thead>
      <tbody>
        ${analysis.weakQuestions.map((q) => `<tr><td>${esc(q.id)}</td><td>${esc(catName[q.category])}</td><td>${esc(q.difficulty)}</td><td class="left">${esc(q.question)}</td><td class="left">${esc(q.answer)}</td><td>${q.rate}%</td><td>${q.plays}</td></tr>`).join("\n        ")}
      </tbody>
    </table></div>` : "<p>없음</p>"}
  </section>

  <footer>QUIZ SHOW 선생님 모드 · /teacher-dashboard로 생성</footer>
</main>
</body>
</html>
`;
}

function report() {
  const analysis = readJson(ANALYSIS);
  const graded = assignGrades(analysis.students);
  graded.students.forEach((s) => { s.comment = comment(s, analysis.categories); });
  lib.writeFile(GRADED, `${JSON.stringify({ rule: graded.rule, hasSample: analysis.hasSample, categories: analysis.categories, students: graded.students }, null, 2)}\n`);
  lib.writeFile(REPORT_HTML, renderHtml(analysis, graded));
  return graded;
}

// ----- 4. export: CSV -----
// teacher_report.html과 같은 데이터(graded.json)를 쓴다. HTML을 다시 읽어 숫자를 뽑지 않으므로 값이 어긋나지 않는다.
function csvCell(v) {
  const text = String(v ?? "");
  return /[",\n]/.test(text) ? `"${text.replace(/"/g, '""')}"` : text;
}

function exportCsv() {
  const graded = readJson(GRADED);
  const cats = graded.categories;
  const modes = Object.entries(lib.MODES);
  const name = (key) => cats.find((c) => c.key === key)?.name || "";
  const head = ["순위", "닉네임", "반", "판 수", "푼 문제", "맞힌 문제", "정답률(%)", "가중 정답률(%)", "등급",
    ...cats.map((c) => `${c.name} 정답률(%)`), ...modes.map(([, label]) => `${label} 최고 점수`),
    "평균 응답(초)", "힌트 사용(%)", "시간 초과", "최고 콤보", "강점 과목", "약점 과목", "자주 틀린 문제", "최근 플레이", "코멘트"];
  const rows = graded.students.map((s) => [
    s.rank, s.nickname, s.group, s.games, s.total, s.correct, s.rate, s.weightedRate, s.grade,
    ...cats.map((c) => (s.byCategory[c.key].total ? s.byCategory[c.key].rate : "")),
    ...modes.map(([m]) => s.bestScore[m] ?? ""),
    s.avgSec ?? "", s.hintRate, s.timeouts, s.maxCombo, name(s.strong), name(s.weak),
    s.topMissed.map((m) => `${m.id}(${m.times}회)`).join(" "), (s.lastPlayed || "").slice(0, 10), s.comment
  ]);
  const lines = [head, ...rows].map((r) => r.map(csvCell).join(","));
  if (graded.hasSample) lines.push("", csvCell("※ 샘플 데이터 포함: results/sample-*.json은 실습용 가상 기록이며 실제 학생 기록이 아님"));
  lines.push(csvCell(`※ 등급 기준: ${graded.rule}`));
  // 엑셀에서 한글이 깨지지 않도록 UTF-8 BOM을 붙인다.
  lib.writeFile(REPORT_CSV, `\uFEFF${lines.join("\r\n")}\r\n`);
  return { rows: rows.length, columns: head.length };
}

// ----- 실행 -----
const [cmd] = process.argv.slice(2);
try {
  if (cmd === "collect") {
    const d = collect();
    console.log(`수집 완료: 파일 ${d.files.length}개, 학생 ${d.players.length}명, ${d.records.length}판${d.hasSample ? " (샘플 데이터 포함)" : ""}`);
    d.skipped.forEach((s) => console.log(`- 건너뜀: ${s.file} (${s.reason})`));
    if (d.duplicates) console.log(`- 중복 기록 ${d.duplicates}판 제외`);
    if (d.invalidRecords) console.log(`- 형식이 잘못된 기록 ${d.invalidRecords}판 제외`);
    console.log(`(저장: ${CLASS_DATA})`);
  } else if (cmd === "analyze") {
    const a = analyze();
    const c = a.classSummary;
    console.log(`분석 완료: 학생 ${c.students}명, ${c.games}판, 반 평균 정답률 ${c.rate}%`);
    console.log(lib.table(["과목", "반 정답률"], a.categories.map((k) => [k.name, `${c.byCategory[k.key]}%`])));
    console.log(`보충이 필요한 문제(정답률 ${a.weakRate}% 미만): ${a.weakQuestions.map((q) => `${q.id}(${q.rate}%)`).join(", ") || "없음"}`);
    console.log(`(저장: ${ANALYSIS})`);
  } else if (cmd === "report") {
    const g = report();
    console.log(lib.table(["순위", "학생", "정답률", "가중 정답률", "등급", "코멘트"], g.students.map((s) => [s.rank, s.nickname, `${s.rate}%`, `${s.weightedRate}%`, s.grade, s.comment])));
    console.log(`\n등급 기준: ${g.rule}`);
    console.log(`(저장: ${REPORT_HTML}, ${TEACHER_DIR}/graded.json)`);
  } else if (cmd === "export") {
    const e = exportCsv();
    console.log(`내보내기 완료: 학생 ${e.rows}명 × ${e.columns}열`);
    console.log(`(저장: ${REPORT_CSV})`);
  } else {
    console.error("사용: node tools/teacher.js collect | analyze | report | export");
    process.exitCode = 1;
  }
} catch (error) {
  console.error(error.message);
  process.exitCode = 1;
}
