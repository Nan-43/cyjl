# -*- coding: utf-8 -*-
"""体检：常用库（level>=3）里到底装了些什么词？"""
import json, random, collections

ROOT = r"D:\1\课\人工智能基础\cyjl"
freq = json.load(open(ROOT + r"\data\idiom_freq.json", encoding="utf-8"))
idioms = [d["word"] for d in json.load(open(ROOT + r"\data\idiom_clean.json", encoding="utf-8"))]
lv = {w: freq[w]["l"] for w in idioms}
common = [w for w in idioms if lv[w] >= 3]

out = []
out.append(f"常用库 {len(common)} 条")

# 1) 必会成语是否都在
must = "一心一意 画蛇添足 守株待兔 亡羊补牢 自相矛盾 井底之蛙 对牛弹琴 掩耳盗铃 刻舟求剑 实事求是 四面八方 五颜六色 七上八下 九牛一毛 十全十美 百发百中 千军万马 万无一失 狐假虎威 画龙点睛 杯弓蛇影 望梅止渴 草木皆兵 破釜沉舟 卧薪尝胆 四面楚歌 指鹿为马 滥竽充数 邯郸学步 东施效颦 塞翁失马 愚公移山 精卫填海 叶公好龙 惊弓之鸟 鹬蚌相争 螳臂当车 安步当车 按图索骥 暗箭伤人 白驹过隙 班门弄斧 半途而废 包罗万象 抱薪救火 杯水车薪 背水一战 闭门造车 鞭长莫及 变本加厉 别出心裁 彬彬有礼 病入膏肓 波澜壮阔 不耻下问 不寒而栗 不胫而走 不劳而获 不谋而合 不求甚解 不速之客 不翼而飞 不约而同 步履维艰 才高八斗 沧海一粟 藏龙卧虎 差强人意 姹紫嫣红 畅所欲言 车水马龙 沉默寡言 称心如意 诚惶诚恐 出类拔萃 唇亡齿寒 从容不迫 大器晚成 呆若木鸡 道听途说 得心应手 独树一帜 断章取义 对答如流 耳濡目染 发人深省 翻天覆地 防微杜渐 废寝忘食 分道扬镳 奋不顾身 风驰电掣 凤毛麟角 赴汤蹈火 高瞻远瞩 各抒己见 功亏一篑 孤注一掷 刮目相看 光怪陆离 鬼斧神工 含辛茹苦 好高骛远 鹤立鸡群 后来居上 囫囵吞枣 华而不实 画饼充饥 家喻户晓 见异思迁 焦头烂额 脚踏实地 津津有味 举一反三 空前绝后 脍炙人口 老马识途 力挽狂澜 两全其美 流连忘返 门庭若市 名副其实 名列前茅 目不转睛 南辕北辙 弄巧成拙 排山倒海 蓬荜生辉 蚍蜉撼树 迫在眉睫 七嘴八舌 旗鼓相当 恰到好处 青梅竹马 轻而易举 情不自禁 全神贯注 如火如荼 入木三分 三顾茅庐 舍己为人 深入浅出 事半功倍 水落石出 司空见惯 死灰复燃 随波逐流 泰然自若 天长地久 同舟共济 亡命之徒 望尘莫及 微不足道 无微不至 五光十色 息息相关 洗耳恭听 喜出望外 相辅相成 心心相印 兴致勃勃 胸有成竹 栩栩如生 雪中送炭 循序渐进 哑口无言 掩人耳目 扬眉吐气 一帆风顺 一鸣惊人 一视同仁 义不容辞 意味深长 迎刃而解 应接不暇 优柔寡断 有条不紊 与日俱增 语重心长 源远流长 再接再厉 斩钉截铁 朝气蓬勃 针锋相对 振振有词 争先恐后 知己知彼 纸上谈兵 众志成城 专心致志 卓有成效 自食其力 走马观花".split()
miss = [w for w in must if w not in lv]
out.append(f"\n探针 {len(must)} 条必会成语，词库里没有的 {len(miss)} 条: {miss}")
notcommon = [(w, lv[w]) for w in must if w in lv and lv[w] < 3]
out.append(f"在词库里但不在常用库的 {len(notcommon)} 条: {notcommon}")

# 2) 常用库里随机抽 40 条，看是否真的眼熟
random.seed(11)
out.append("\n常用库随机 40 条（按等级分组）")
for L in [9, 8, 7, 6, 5, 4, 3]:
    pool = [w for w in common if lv[w] == L]
    out.append(f"  level {L} (n={len(pool)}): {' '.join(random.sample(pool, min(14, len(pool))))}")

# 3) 生僻库里随机抽，看是否真的生僻
out.append("\nlevel 0 随机 30 条")
p0 = [w for w in idioms if lv[w] == 0]
out.append("  " + " ".join(random.sample(p0, 30)))
out.append("\nlevel 1-2 随机 30 条")
p12 = [w for w in idioms if 1 <= lv[w] <= 2]
out.append("  " + " ".join(random.sample(p12, 30)))

# 4) 分级表各档在常用库里的覆盖
grade = json.load(open(ROOT + r"\temp\grade_rows.json", encoding="utf-8"))
for code in ["T1", "T2", "T3", "T4", "T5"]:
    ws = [g["word"] for g in grade if g["code"] == code and g["word"] in lv]
    inc = [w for w in ws if lv[w] >= 3]
    out.append(f"分级表 {code}: {len(ws)} 条，常用库里 {len(inc)} 条")

# 5) 音节出口：常用库覆盖
import csv
rows = list(csv.DictReader(open(ROOT + r"\out\idioms_coded.csv", encoding="utf-8-sig")))
byid = {r["word"]: r for r in rows}
head = collections.Counter()
for w in common:
    r = byid.get(w)
    if r:
        head[r["first_syl"]] += 1
out.append(f"\n常用库覆盖音节 {len(head)}/386；出口<3 的音节 "
           f"{sum(1 for s in head if head[s] < 3)} 个")

open(ROOT + r"\temp\an_quality.txt", "w", encoding="utf-8").write("\n".join(out))
print("ok")
