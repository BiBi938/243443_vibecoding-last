// 선생님 모드 실습용 샘플 플레이 기록을 만든다. 실제 학생 기록이 아니다.
// 가상의 학생 8명이 몇 판씩 푼 것으로 계산하고, 점수는 app.js와 같은 규칙으로 매긴다.
// 파일마다 "sample": true를 넣어 보고서에 '샘플 데이터'라고 표시되게 한다.
// 시드가 고정이라 다시 실행해도 같은 파일이 나온다.
//
// 사용: node tools/make-sample-results.js   → results/sample-*.json
"use strict";

const lib = require("./lib");

// 시드가 있는 난수 (mulberry32)
function rng(seed) {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

// 가상의 학생: 과목별 실력(0~1), 속도(빠를수록 작음), 힌트를 쓰는 정도
const STUDENTS = [
  { file: "student01", nickname: "민준", avatar: "🦊", skill: { history: 0.9, science: 0.85, geography: 0.8, general: 0.85 }, speed: 0.7, hint: 0.05, games: 5 },
  { file: "student02", nickname: "서연", avatar: "🌟", skill: { history: 0.75, science: 0.9, geography: 0.7, general: 0.8 }, speed: 0.8, hint: 0.1, games: 4 },
  { file: "student03", nickname: "지호", avatar: "🐯", skill: { history: 0.6, science: 0.55, geography: 0.75, general: 0.65 }, speed: 1.0, hint: 0.2, games: 4 },
  { file: "student04", nickname: "하은", avatar: "🎤", skill: { history: 0.8, science: 0.6, geography: 0.65, general: 0.9 }, speed: 0.9, hint: 0.1, games: 3 },
  { file: "student05", nickname: "도윤", avatar: "🐼", skill: { history: 0.45, science: 0.5, geography: 0.5, general: 0.55 }, speed: 1.2, hint: 0.35, games: 3 },
  { file: "student06", nickname: "수아", avatar: "🎭", skill: { history: 0.7, science: 0.75, geography: 0.85, general: 0.7 }, speed: 0.85, hint: 0.15, games: 4 },
  { file: "student07", nickname: "예준", avatar: "🐧", skill: { history: 0.55, science: 0.8, geography: 0.6, general: 0.6 }, speed: 0.75, hint: 0.25, games: 3 },
  { file: "student08", nickname: "지우", avatar: "🎩", skill: { history: 0.65, science: 0.65, geography: 0.55, general: 0.75 }, speed: 1.1, hint: 0.2, games: 2 }
];
const GROUP = "샘플 3학년 1반";
const DIFF_FACTOR = { easy: 1.1, medium: 0.9, hard: 0.7 };
const START = Date.parse("2026-11-24T19:00:00+09:00");
const DAY = 86400000;

function shuffle(arr, rand) {
  const a = arr.slice();
  for (let i = a.length - 1; i > 0; i--) {
    const j = Math.floor(rand() * (i + 1));
    [a[i], a[j]] = [a[j], a[i]];
  }
  return a;
}

function iso(ms) {
  const d = new Date(ms + 9 * 3600000); // KST로 표기
  return `${d.toISOString().slice(0, 19)}+09:00`;
}

function play(student, mode, category, questions, rules, rand, playedAtMs, id) {
  let combo = 0;
  let maxCombo = 0;
  let score = 0;
  let elapsed = 0;
  const categoryScores = {};
  const answers = questions.map((q) => {
    categoryScores[q.category] = categoryScores[q.category] || 0;
    const hint = rand() < student.hint;
    const p = Math.min(0.97, student.skill[q.category] * DIFF_FACTOR[q.difficulty] + (hint ? 0.15 : 0));
    let ms = Math.round((3000 + rand() * 9000 + (q.difficulty === "hard" ? 2500 : 0)) * student.speed);
    const timedOut = ms >= rules.timeLimitMs;
    if (timedOut) ms = rules.timeLimitMs;
    const correct = !timedOut && rand() < p;
    let points = 0;
    if (correct) {
      combo += 1;
      maxCombo = Math.max(maxCombo, combo);
      points = rules.basePoints * rules.multipliers[q.difficulty] +
        (ms < rules.fastAnswerMs ? rules.fastBonus : 0) + (hint ? 0 : rules.noHintBonus) + (rules.comboBonus[combo] || 0);
      categoryScores[q.category] += 1;
    } else {
      combo = 0;
    }
    score += points;
    elapsed += ms + 2500; // 피드백을 읽고 '다음'을 누르는 시간
    return { id: q.id, category: q.category, difficulty: q.difficulty, correct, timedOut, hint, ms, points };
  });
  return {
    id: String(id),
    mode,
    category,
    score,
    correct: answers.filter((a) => a.correct).length,
    total: answers.length,
    maxCombo,
    categoryScores,
    elapsedSec: Math.round(elapsed / 1000),
    playedAt: iso(playedAtMs),
    answers
  };
}

function main() {
  const data = lib.loadQuestions();
  const rules = scoringOrExit();
  const all = lib.allQuestions(data);
  const cats = data.CATEGORIES.map((c) => c.key);
  const written = [];

  STUDENTS.forEach((student, si) => {
    const rand = rng(20261208 + si * 97);
    const playerId = `psample${String(si + 1).padStart(2, "0")}`;
    const records = [];
    for (let g = 0; g < student.games; g++) {
      const roll = rand();
      const mode = g === 0 || roll < 0.35 ? "all" : roll < 0.7 ? "category" : "speed";
      let category = null;
      let questions;
      if (mode === "all") {
        questions = cats.flatMap((key) => {
          const qs = all.filter((q) => q.category === key);
          return data.CATEGORIES.find((c) => c.key === key).chronological ? qs.slice().sort((a, b) => a.year - b.year) : shuffle(qs, rand);
        });
      } else if (mode === "category") {
        category = cats[Math.floor(rand() * cats.length)];
        questions = shuffle(all.filter((q) => q.category === category), rand);
      } else {
        questions = shuffle(all, rand).slice(0, rules.speedQuestions);
      }
      const at = START + Math.floor(rand() * 13) * DAY + Math.floor(rand() * 4 * 3600000);
      records.push(play(student, mode, category, questions, rules, rand, at, at + si));
    }
    records.sort((a, b) => a.playedAt.localeCompare(b.playedAt));
    const payload = {
      format: lib.EXPORT_FORMAT,
      version: 1,
      sample: true,
      note: "선생님 모드 실습용 샘플 데이터. 실제 학생 기록이 아님 (tools/make-sample-results.js로 생성)",
      exportedAt: "2026-12-08T09:00:00+09:00",
      player: { id: playerId, nickname: student.nickname, avatar: student.avatar, group: GROUP },
      records
    };
    written.push(lib.writeFile(`results/sample-${student.file}.json`, `${JSON.stringify(payload, null, 2)}\n`));
  });
  console.log(`샘플 기록 ${written.length}개를 만들었습니다:\n${written.map((f) => `- ${f}`).join("\n")}`);
}

function scoringOrExit() {
  try {
    return lib.scoringRules();
  } catch (error) {
    console.error(error.message);
    process.exit(1);
  }
}

main();
