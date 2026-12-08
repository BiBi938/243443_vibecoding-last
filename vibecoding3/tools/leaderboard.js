// /quiz-leaderboard: results/ 폴더의 플레이 기록을 모아 점수를 집계하고 리더보드를 갱신한다.
// 결과: reports/leaderboard.md (사람이 읽는 표), reports/leaderboard.json (다른 명령어가 읽는 데이터)
// 순위 규칙은 앱과 같다: 점수 높은 순 → 소요 시간 짧은 순 → 먼저 기록한 순.
//
// 사용: node tools/leaderboard.js [--top 10]
"use strict";

const lib = require("./lib");

const TOP = Number(lib.argValue("--top")) || 10;

function build() {
  const data = lib.loadQuestions();
  const catName = Object.fromEntries(data.CATEGORIES.map((c) => [c.key, c.name]));
  const results = lib.loadResults();
  const players = new Map(results.players.map((p) => [p.id, p]));

  const modes = Object.entries(lib.MODES).map(([mode, label]) => {
    const sorted = results.records.filter((r) => r.mode === mode).sort(lib.compareRecords);
    return {
      mode, label, count: sorted.length,
      top: sorted.slice(0, TOP).map((r, i) => ({
        rank: i + 1, player: r.player, avatar: players.get(r.playerId).avatar, category: r.category ? catName[r.category] || r.category : null,
        score: r.score, correct: r.correct, total: r.total, elapsedSec: r.elapsedSec, playedAt: r.playedAt
      }))
    };
  });

  // 플레이어 종합: 전체 정답률 순, 같으면 푼 문제가 많은 순
  const overall = results.players.map((p) => {
    const rs = results.records.filter((r) => r.playerId === p.id);
    const correct = rs.reduce((n, r) => n + r.correct, 0);
    const total = rs.reduce((n, r) => n + r.total, 0);
    const best = Object.fromEntries(Object.keys(lib.MODES).map((m) => {
      const b = rs.filter((r) => r.mode === m).sort(lib.compareRecords)[0];
      return [m, b ? b.score : null];
    }));
    return { player: p.nickname, avatar: p.avatar, group: p.group, games: rs.length, correct, total, rate: lib.pct(correct, total), best };
  }).filter((p) => p.games > 0).sort((a, b) => b.rate - a.rate || b.total - a.total || a.player.localeCompare(b.player));
  overall.forEach((p, i) => { p.rank = i + 1; });

  return {
    updatedAt: new Date().toISOString(), files: results.files, skipped: results.skipped, duplicates: results.duplicates,
    invalidRecords: results.invalidRecords, hasSample: results.hasSample, games: results.records.length, modes, overall
  };
}

function time(sec) {
  return `${Math.floor(sec / 60)}:${String(sec % 60).padStart(2, "0")}`;
}

function toMarkdown(b) {
  const L = [`# 리더보드 (${lib.today()} 갱신)`, ""];
  if (b.hasSample) L.push("> 샘플 데이터가 들어 있음 (results/sample-*.json). 실제 학생 기록이 아님.", "");
  L.push(`- 기록 파일 ${b.files.length}개, ${b.games}판 집계${b.duplicates ? `, 중복 ${b.duplicates}판 제외` : ""}${b.invalidRecords ? `, 형식이 잘못된 기록 ${b.invalidRecords}판 제외` : ""}`);
  b.skipped.forEach((s) => L.push(`- 건너뛴 파일: ${s.file} (${s.reason})`));
  L.push("", "## 플레이어 종합 (정답률 순)", "");
  L.push(b.overall.length ? lib.table(["순위", "플레이어", "판 수", "정답률", ...Object.values(lib.MODES).map((m) => `${m} 최고`)],
    b.overall.map((p) => [p.rank, `${p.avatar} ${p.player}`, p.games, `${p.rate}% (${p.correct}/${p.total})`, ...Object.keys(lib.MODES).map((m) => p.best[m] ?? "-")])) : "기록 없음");
  b.modes.forEach((m) => {
    L.push("", `## ${m.label} TOP ${TOP} (${m.count}판 중)`, "");
    const head = ["순위", "플레이어", ...(m.mode === "category" ? ["과목"] : []), "점수", "정답", "시간", "날짜"];
    L.push(m.top.length ? lib.table(head, m.top.map((r) => [r.rank, `${r.avatar} ${r.player}`, ...(m.mode === "category" ? [r.category || "-"] : []),
      r.score, `${r.correct}/${r.total}`, time(r.elapsedSec), r.playedAt.slice(0, 10)])) : "기록 없음");
  });
  return L.join("\n");
}

const board = build();
const md = toMarkdown(board);
console.log(md);
if (board.games === 0) {
  console.log("\nresults/ 폴더에 집계할 기록이 없습니다. 프로필 화면의 EXPORT RECORDS 파일을 results/에 넣어 주세요.");
  process.exitCode = 1;
} else {
  const a = lib.writeFile("reports/leaderboard.md", `${md}\n`);
  const b = lib.writeFile("reports/leaderboard.json", `${JSON.stringify(board, null, 2)}\n`);
  console.log(`\n(저장: ${a}, ${b})`);
}
