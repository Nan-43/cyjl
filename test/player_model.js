// 测试共用的「真实玩家模型」：一组成语 + 一个会学的脑子
//
// 之所以单独抽出来：test_ai.js 的 [7] 和 test/curve.js 都要造玩家，
// 两边各写一份必然漂移（以前就漂过——一个按音记 K 条、一个按常用度概率记）。
//
// 模型要点：
//   1) 词汇量按「常用库占比」抽：常用库（level ≥ 3）抽 n*ratio 条，
//      其余从冷门库抽。这比「每个音认识 K 条」真实得多——常用成语
//      扎堆在少数几个音上，冷门音本来就没几个人认识。
//   2) 会学：机器打出来的词，他当场有 P_SEE 概率记住；
//      收局时对「这局见过但没记住」的再给一次 P_REVIEW 的机会。
//      越常用的词越容易记住（用 commonness 缩放）。
//   3) 全是确定性 PRNG，同 seed 同结果，测试才可复现。
'use strict';

// mulberry32：小、快、够用
function prng(seed) {
  return function () {
    seed |= 0; seed = seed + 0x6D2B79F5 | 0;
    let t = Math.imul(seed ^ seed >>> 15, 1 | seed);
    t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t;
    return ((t ^ t >>> 14) >>> 0) / 4294967296;
  };
}

function shuffle(a, rnd) {
  a = a.slice();
  for (let i = a.length - 1; i > 0; i--) {
    const j = Math.floor(rnd() * (i + 1));
    const t = a[i]; a[i] = a[j]; a[j] = t;
  }
  return a;
}

/* 按常用库/冷门库切分一次，后面反复用 */
function splitLib(ctx) {
  const common = [], rare = [];
  for (let i = 0; i < ctx.DB.n; i++) (ctx.isCommon(i) ? common : rare).push(i);
  return { common, rare };
}

/* 造一个玩家：认识 nKnow 条，其中 ratio 来自常用库。返回 Set。 */
function makePlayer(ctx, lib, nKnow, ratio, seed) {
  const rnd = prng(seed);
  const nC = Math.round(nKnow * ratio), nR = nKnow - nC;
  const know = new Set();
  for (const id of shuffle(lib.common, rnd).slice(0, nC)) know.add(id);
  for (const id of shuffle(lib.rare, rnd).slice(0, nR)) know.add(id);
  return know;
}

/* 看到机器出的 id：当场记住的概率 */
function learnSeen(ctx, know, id, rnd, pSee) {
  if (know.has(id)) return false;
  if (rnd() < pSee * (0.25 + 0.75 * ctx.commonness(id))) { know.add(id); return true; }
  return false;
}

/* 收局复习：这局见过但没记住的，再给一次机会 */
function reviewSeen(ctx, know, seen, rnd, pReview) {
  let n = 0;
  for (const id of seen) {
    if (know.has(id)) continue;
    if (rnd() < pReview * (0.25 + 0.75 * ctx.commonness(id))) { know.add(id); n++; }
  }
  return n;
}

/* 打一局。
   opts: { cap, pSee, pReview, look }
   look=true 时他会挑「下一手接得下去」的词（真实玩家不会主动走进死路）。
   返回 { rounds, why: 'bot' | 'user' | 'cap' | 'start' }。 */
function playGame(ctx, DB, know, rnd, opts) {
  opts = opts || {};
  const cap = opts.cap || 600, pSee = opts.pSee === undefined ? 0.45 : opts.pSee;
  const pReview = opts.pReview === undefined ? 0.25 : opts.pReview;
  ctx.resetGame();
  const knownArr = Array.from(know);
  const start = knownArr[Math.floor(rnd() * knownArr.length)];
  if (start === undefined || !ctx.userPlay(DB.words[start])) return { rounds: 0, why: 'start' };
  const seen = new Set();
  let why = 'cap';
  for (let step = 0; step < cap; step++) {
    const head = DB.ends[ctx.G.last] >> 3;
    const id = ctx.choose(head, ctx.needTone());
    if (id < 0) { why = 'bot'; break; }                  // 机器接不上
    ctx.play(id, 'bot');
    if (!learnSeen(ctx, know, id, rnd, pSee)) seen.add(id);
    ctx.G.faced = DB.ends[ctx.G.last] >> 3;              // botTurn 末尾就是这么记的
    const pool = ctx.cands(DB.ends[ctx.G.last] >> 3, ctx.needTone()).filter(x => know.has(x));
    if (!pool.length) { why = 'user'; break; }           // 他接不上
    let pick = pool[Math.floor(rnd() * pool.length)];
    if (opts.look) {
      const safe = [];
      for (const id2 of pool) {
        const tail = DB.ends[id2] >> 3, list = DB.byStart[tail] || [];
        for (const nx of list) if (know.has(nx) && !ctx.G.used[nx]) { safe.push(id2); break; }
      }
      if (safe.length) pick = safe[Math.floor(rnd() * safe.length)];
    }
    if (!ctx.userPlay(DB.words[pick])) { why = 'user'; break; }
    if (ctx.G.over) { why = 'user'; break; }
  }
  const rounds = ctx.G.rounds;
  if (!ctx.G.over) ctx.endGame('curve', 'bot');           // 触发 finishRound：记失败、累画像
  reviewSeen(ctx, know, seen, rnd, pReview);
  return { rounds, why };
}

module.exports = { prng, shuffle, splitLib, makePlayer, learnSeen, reviewSeen, playGame };
