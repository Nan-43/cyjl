import io

p = r'D:\1\课\人工智能基础\cyjl\test\test_ai.js'
s = io.open(p, encoding='utf-8').read()

start = s.index('  // 旧模型是「每个音只认识最眼熟的 K 条」')
end = s.index('  // ---------- 8. 机器优先出常用成语 ----------')

new = (
"  // 旧模型是「每个音只认识最眼熟的 K 条」——等于假设玩家对每个音都平均认识几条。\n"
"  // 这既不真实（常用成语扎堆在少数几个音上，冷门音根本没人认识），\n"
"  // 也高估了冷门音的可接性。现在改用 test/player_model.js 里的共享模型：\n"
"  // 常用库里抽 n*ratio 条、冷门库里抽剩下的，对局中还会学到机器打出的新词。\n"
"  // 九类人群 × 100 局的学习曲线由 test/curve.js 专门测，这里只做快速核对。\n"
"  console.log('\\n[7] 真实玩家模型（常用库按比例认识 + 少量冷门）');\n"
"  const lib = PM.splitLib(ctx);\n"
"  const PROFILES = [\n"
"    ['初学者', 500, 0.7], ['初学者', 500, 0.9],\n"
"    ['普通人', 1000, 0.8],\n"
"    ['熟手', 2000, 0.7], ['熟手', 2000, 0.9],\n"
"  ];\n"
"  const PROFILE_GAMES = 12;\n"
"  const profileRes = [];\n"
"  for (const [tier, n, ratio] of PROFILES) {\n"
"    const know = PM.makePlayer(ctx, lib, n, ratio, 1000 + profileRes.length);\n"
"    ctx.PF = ctx.newProfile();\n"
"    const rnd = PM.prng(7000 + profileRes.length);\n"
"    let total = 0;\n"
"    for (let g = 0; g < PROFILE_GAMES; g++) {\n"
"      total += PM.playGame(ctx, DB, know, rnd, { cap: 600 }).rounds;\n"
"    }\n"
"    const mean = total / PROFILE_GAMES;\n"
"    profileRes.push({ tier, n, ratio, mean, learned: know.size - n });\n"
"    check(`${tier}（${n} 条 · 常用 ${Math.round(ratio * 100)}%）平均能接 15 轮以上`,\n"
"      mean > 15, `平均 ${mean.toFixed(1)} 轮`);\n"
"  }\n"
"  const tierAvg = t => {\n"
"    const xs = profileRes.filter(r => r.tier === t).map(r => r.mean);\n"
"    return xs.reduce((a, b) => a + b, 0) / xs.length;\n"
"  };\n"
"  check('熟手比普通人接得长', tierAvg('熟手') > tierAvg('普通人'),\n"
"    `${tierAvg('普通人').toFixed(1)} → ${tierAvg('熟手').toFixed(1)} 轮`);\n"
"  check('普通人比初学者接得长', tierAvg('普通人') > tierAvg('初学者'),\n"
"    `${tierAvg('初学者').toFixed(1)} → ${tierAvg('普通人').toFixed(1)} 轮`);\n"
"  check('对局里真的学到了新词', profileRes.every(r => r.learned > 0),\n"
"    profileRes.map(r => `${r.tier}${Math.round(r.ratio * 100)}%+${r.learned}`).join(' '));\n"
"\n"
"  // [8] 用固定的开局词，不再依赖上面删掉的 starts\n"
"  const starts = [];\n"
"  for (let i = 0; i < 10; i++) starts.push((2026 + i * 271) % DB.n);\n"
"\n"
)

s = s[:start] + new + s[end:]

# 顶部引入共享玩家模型
anchor = "const fs = require('fs'), vm = require('vm'), path = require('path');\n"
if "require('./player_model.js')" not in s:
    s = s.replace(anchor, anchor + "const PM = require('./player_model.js');\n", 1)

io.open(p, 'w', encoding='utf-8', newline='\n').write(s)
print('patched')
