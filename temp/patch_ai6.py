import io

p = r'D:\1\课\人工智能基础\cyjl\test\test_ai.js'
s = io.open(p, encoding='utf-8').read()

start = s.index("  // ---------- 6. 难度随轮数爬升 ----------")
end = s.index("  // ---------- 7. 真实玩家模型")

new = (
"  // ---------- 6. 难度随轮数爬升，但有上限 ----------\n"
"  // 原来只比 easyOut：那个值从 0.991 掉到 0.984，断言等于没测（差别在噪声里）。\n"
"  // 真正随压力变化的是「选的词把玩家送去的那个音有多常用」——commonOut。\n"
"  // 另外必须锁住上限：早期版本 press 不封顶，后期会把玩家会的词全压掉，一局永远长不了。\n"
"  console.log('\\n[6] 难度爬升（不会永远接得下去，但也不会压死）');\n"
"  function probeAt(rounds) {\n"
"    let easy = 0, ctail = 0, n = 0;\n"
"    for (let s = 0; s < DB.syls.length; s += 7) {\n"
"      if (!DB.byStart[s]) continue;\n"
"      ctx.PF = ctx.newProfile();\n"
"      ctx.resetGame();\n"
"      ctx.G.last = DB.byStart[s][0];\n"
"      ctx.G.rounds = rounds;\n"
"      ctx.RP = Object.create(null);\n"
"      const id = ctx.choose(s, 0);\n"
"      if (id < 0) continue;\n"
"      easy += ctx.easyOut(DB.ends[id] >> 3);\n"
"      ctail += ctx.commonOut(DB.ends[id] >> 3);\n"
"      n++;\n"
"    }\n"
"    return { easy: easy / n, ctail: ctail / n, n };\n"
"  }\n"
"  const p0 = probeAt(0), p400 = probeAt(400), p5000 = probeAt(5000);\n"
"  check('第 400 轮把玩家送去的音比开局生僻',\n"
"    p400.ctail < p0.ctail - 0.04,\n"
"    `出口常用度 ${p0.ctail.toFixed(3)} → ${p400.ctail.toFixed(3)}`);\n"
"  check('压力封顶后不再继续恶化（不会压死玩家）',\n"
"    p5000.ctail > 0.4 && Math.abs(p5000.ctail - p400.ctail) < 0.1,\n"
"    `第 400 轮 ${p400.ctail.toFixed(3)} → 第 5000 轮 ${p5000.ctail.toFixed(3)}`);\n"
"  check('开局仍然优先走常用的出口', p0.ctail > 0.6,\n"
"    `开局出口常用度 ${p0.ctail.toFixed(3)}`);\n"
"\n"
)

s = s[:start] + new + s[end:]
io.open(p, 'w', encoding='utf-8', newline='\n').write(s)
print('patched [6]')
