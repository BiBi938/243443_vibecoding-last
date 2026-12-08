// /quiz-stats: 퀴즈 데이터 전체를 분석해 진행 현황, 난이도 분포, 보기 편향을 수치로 보여 준다.
// results/ 폴더에 플레이 기록(EXPORT RECORDS 파일)이 있으면 문항별 실제 정답률도 함께 본다. 파일은 고치지 않는다.
//
// 사용: node tools/quiz-stats.js [--out reports/quiz-stats.md] [--json]
"use strict";

const lib = require("./lib");

// 보기 편향 판단 기준. 보기가 4개라 정답 위치가 고르면 칸마다 25%다.
const POSITION_HIGH = 35;      // 전체에서 한 위치가 이 % 넘으면 편향
const POSITION_LOW = 15;       // 전체에서 한 위치가 이 % 밑이면 편향
const LONGEST_HIGH = 40;       // 정답이 '가장 긴 보기'인 비율이 이 % 넘으면 편향 (고르면 25% 안팎)
const MIN_PLAYS = 5;           // 문항별 실제 정답률은 이만큼 풀린 문제만 본다
const EXPECTED = { easy: [70, 100], medium: [45, 85], hard: [0, 60] }; // 난이도별 기대 정답률(%) 범위

function stats() {
  const data = lib.loadQuestions();
  const list = lib.allQuestions(data);
  const levels = Object.keys(lib.runValidateQuestions().difficulties);
  const verified = lib.verifiedIds();
  const choiceCount = Math.max(...list.map((q) => q.choices.length));
  const flags = [];

  // 진행 현황
  const byCategory = data.CATEGORIES.map(({ key, name }) => {
    const qs = list.filter((q) => q.category === key);
    return {
      name,
      total: qs.length,
      levels: Object.fromEntries(levels.map((l) => [l, qs.filter((q) => q.difficulty === l).length])),
      verified: qs.filter((q) => verified.has(q.id)).length,
      positions: Array.from({ length: choiceCount }, (_, i) => qs.filter((q) => q.answer === i).length)
    };
  });

  // 정답 위치 분포 (데이터 기준. 게임은 보기를 섞어 보여 주지만, 데이터도 고르게 두는 것이 규칙)
  const positions = Array.from({ length: choiceCount }, (_, i) => list.filter((q) => q.answer === i).length);
  positions.forEach((n, i) => {
    const p = lib.pct(n, list.length);
    if (p > POSITION_HIGH) flags.push(`정답 위치 ${i + 1}번이 ${p}%로 많음 (기준 ${POSITION_HIGH}% 이하)`);
    if (p < POSITION_LOW) flags.push(`정답 위치 ${i + 1}번이 ${p}%로 적음 (기준 ${POSITION_LOW}% 이상)`);
  });
  byCategory.forEach((c) => {
    const max = Math.max(...c.positions);
    if (max > Math.ceil(c.total / 2)) flags.push(`${c.name}: 정답 위치 ${c.positions.indexOf(max) + 1}번에 ${max}/${c.total}개가 몰림`);
  });

  // 정답이 가장 긴 보기인 비율 (길이만 보고 찍어도 맞힐 수 있는지)
  const longest = list.filter((q) => {
    const lens = q.choices.map((c) => c.length);
    const max = Math.max(...lens);
    return lens[q.answer] === max && lens.filter((l) => l === max).length === 1;
  });
  const longestPct = lib.pct(longest.length, list.length);
  if (longestPct > LONGEST_HIGH) flags.push(`정답이 가장 긴 보기인 문제가 ${longestPct}% (기준 ${LONGEST_HIGH}% 이하)`);

  // 실제 플레이 기록
  const results = lib.loadResults();
  const byQuestion = new Map(list.map((q) => [q.id, { q, plays: 0, correct: 0, hint: 0, timeout: 0, ms: 0 }]));
  results.records.forEach((r) => (r.answers || []).forEach((a) => {
    const s = byQuestion.get(a.id);
    if (!s) return;
    s.plays += 1;
    if (a.correct) s.correct += 1;
    if (a.hint) s.hint += 1;
    if (a.timedOut) s.timeout += 1;
    s.ms += a.ms || 0;
  }));
  const played = [...byQuestion.values()].filter((s) => s.plays >= MIN_PLAYS)
    .map((s) => ({ ...s, rate: lib.pct(s.correct, s.plays), avgSec: Math.round(s.ms / s.plays / 100) / 10 }));
  const mismatched = played.filter((s) => {
    const [lo, hi] = EXPECTED[s.q.difficulty] || [0, 100];
    return s.rate < lo || s.rate > hi;
  });
  const byLevel = levels.map((l) => {
    const ss = played.filter((s) => s.q.difficulty === l);
    const plays = ss.reduce((n, s) => n + s.plays, 0);
    return { level: l, questions: ss.length, plays, rate: lib.pct(ss.reduce((n, s) => n + s.correct, 0), plays) };
  });

  return {
    total: list.length, levels, byCategory, positions, longest: longest.map((q) => q.id), longestPct, flags,
    play: {
      files: results.files.length, players: results.players.length, games: results.records.length,
      hasSample: results.hasSample, minPlays: MIN_PLAYS, byLevel, mismatched,
      hardest: played.slice().sort((a, b) => a.rate - b.rate || b.plays - a.plays).slice(0, 5),
      easiest: played.slice().sort((a, b) => b.rate - a.rate || b.plays - a.plays).slice(0, 5)
    }
  };
}

function toMarkdown(r) {
  const L = [];
  L.push(`# /quiz-stats 결과 (${lib.today()})`, "");
  L.push("## 진행 현황", "");
  L.push(lib.table(["과목", "문제 수", ...r.levels, "검증 기록"], r.byCategory.map((c) => [c.name, c.total, ...r.levels.map((l) => c.levels[l]), `${c.verified}/${c.total}`])));
  L.push("", `- 전체 ${r.total}문제, 검증 기록 ${r.byCategory.reduce((n, c) => n + c.verified, 0)}/${r.total}`, "");

  L.push("## 보기 편향", "");
  L.push(lib.table(["정답 위치", ...r.positions.map((_, i) => `${i + 1}번`)], [
    ["전체", ...r.positions.map((n) => `${n} (${lib.pct(n, r.total)}%)`)],
    ...r.byCategory.map((c) => [c.name, ...c.positions])
  ]));
  L.push("", `- 정답이 가장 긴 보기인 문제: ${r.longest.length}개 (${r.longestPct}%) ${r.longest.join(" ")}`);
  L.push(`- 판정: ${r.flags.length ? `편향 ${r.flags.length}건` : "편향 없음"}`);
  r.flags.forEach((f) => L.push(`  - ${f}`));
  L.push("");

  L.push("## 플레이 기록 (results/)", "");
  if (r.play.games === 0) {
    L.push("results/ 폴더에 플레이 기록이 없어 실제 정답률은 건너뜀. (프로필 화면 EXPORT RECORDS 파일을 넣으면 분석함)");
    return L.join("\n");
  }
  L.push(`- 파일 ${r.play.files}개 · 플레이어 ${r.play.players}명 · ${r.play.games}판${r.play.hasSample ? " · **샘플 데이터 포함**" : ""}`);
  L.push(`- 문항별 정답률은 ${r.play.minPlays}번 이상 풀린 문제만 계산`, "");
  L.push(lib.table(["난이도", "문제 수", "풀이 수", "실제 정답률"], r.play.byLevel.map((b) => [b.level, b.questions, b.plays, `${b.rate}%`])), "");
  const row = (s) => [s.q.id, s.q.difficulty, s.q.question, `${s.rate}% (${s.correct}/${s.plays})`, `${s.avgSec}초`];
  L.push("### 가장 어려웠던 문제", "", lib.table(["id", "난이도", "질문", "정답률", "평균 시간"], r.play.hardest.map(row)), "");
  L.push("### 가장 쉬웠던 문제", "", lib.table(["id", "난이도", "질문", "정답률", "평균 시간"], r.play.easiest.map(row)), "");
  L.push("### 난이도 표시와 실제 정답률이 어긋난 문제", "");
  L.push(r.play.mismatched.length
    ? lib.table(["id", "표시 난이도", "실제 정답률", "기대 범위"], r.play.mismatched.map((s) => [s.q.id, s.q.difficulty, `${s.rate}%`, `${EXPECTED[s.q.difficulty].join("~")}%`]))
    : "없음");
  return L.join("\n");
}

const result = stats();
if (process.argv.includes("--json")) {
  console.log(JSON.stringify(result, null, 2));
} else {
  const md = toMarkdown(result);
  console.log(md);
  const out = lib.argValue("--out");
  if (out) console.log(`\n(저장: ${lib.writeFile(out, md)})`);
}
