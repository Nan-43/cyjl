# -*- coding: utf-8 -*-
"""试探：按 THUOCL/SUBTLEX 频次给成语分「熟悉度等级」，看分布与连通性。"""
import json, math, collections, sys

ROOT = r"D:\1\课\人工智能基础\cyjl"
th = {}
for line in open(ROOT + r"\temp\THUOCL_chengyu.txt", encoding="utf-8"):
    p = [x.strip() for x in line.split("\t") if x.strip()]
    if len(p) >= 2:
        try:
            th[p[0]] = int(p[1])
        except ValueError:
            pass
su = {r["Word"]: r["WCount"] for r in json.load(open(ROOT + r"\temp\subtlex-ch-wf.json", encoding="utf-8"))["data"]}
idioms = [d["word"] for d in json.load(open(ROOT + r"\data\idiom_clean.json", encoding="utf-8"))]

LADDER = [(9, 5000, 300), (8, 2000, 150), (7, 1000, 100), (6, 600, 60),
          (5, 300, 35), (4, 150, 20), (3, 80, 10), (2, 40, 5), (1, 1, 1)]


def level(w):
    t, s = th.get(w, 0), su.get(w, 0)
    for lv, a, b in LADDER:
        if t >= a or s >= b:
            return lv
    return 0


lv = {w: level(w) for w in idioms}
cnt = collections.Counter(lv.values())
out = []
out.append("等级分布: " + " ".join(f"{k}:{cnt.get(k,0)}" for k in range(10, -1, -1)))
for th2 in [1, 2, 3, 4, 5, 6, 7]:
    n = sum(1 for w in idioms if lv[w] >= th2)
    out.append(f"  level>={th2}: {n} 条 ({n/len(idioms)*100:.1f}%)")

probe = "一心一意 画蛇添足 守株待兔 亡羊补牢 自相矛盾 井底之蛙 对牛弹琴 掩耳盗铃 刻舟求剑 实事求是 四面八方 五颜六色 七上八下 九牛一毛 十全十美 百发百中 千军万马 万无一失 狐假虎威 画龙点睛 杯弓蛇影 望梅止渴 草木皆兵 破釜沉舟 卧薪尝胆 四面楚歌 指鹿为马 滥竽充数 邯郸学步 东施效颦 塞翁失马 愚公移山 精卫填海 叶公好龙 惊弓之鸟 鹬蚌相争 螳臂当车 安步当车 按图索骥 暗箭伤人 白驹过隙 班门弄斧 半途而废 包罗万象 抱薪救火 杯水车薪 背水一战 闭门造车 鞭长莫及 变本加厉 别出心裁 彬彬有礼 病入膏肓 波澜壮阔 不耻下问 不寒而栗 不胫而走 不劳而获 不谋而合 不求甚解 不速之客 不翼而飞 不约而同 步履维艰 才高八斗 沧海一粟 藏龙卧虎 差强人意 姹紫嫣红 畅所欲言 车水马龙 沉默寡言 称心如意 诚惶诚恐 出类拔萃 唇亡齿寒 从容不迫 大器晚成 呆若木鸡 道听途说 得心应手 独树一帜 断章取义 对答如流 耳濡目染 发人深省 翻天覆地 防微杜渐 废寝忘食 分道扬镳 奋不顾身 风驰电掣 凤毛麟角 赴汤蹈火 高瞻远瞩 各抒己见 功亏一篑 孤注一掷 刮目相看 光怪陆离 鬼斧神工 含辛茹苦 好高骛远 鹤立鸡群 后来居上 囫囵吞枣 华而不实 画饼充饥 家喻户晓 见异思迁 焦头烂额 脚踏实地 津津有味 举一反三 空前绝后 脍炙人口 滥竽充数 老马识途 力挽狂澜 两全其美 流连忘返 门庭若市 名副其实 名列前茅 目不转睛 南辕北辙 弄巧成拙 排山倒海 蓬荜生辉 蚍蜉撼树 迫在眉睫 七嘴八舌 旗鼓相当 恰到好处 青梅竹马 轻而易举 情不自禁 全神贯注 如火如荼 入木三分 三顾茅庐 舍己为人 深入浅出 事半功倍 水落石出 司空见惯 死灰复燃 随波逐流 泰然自若 天长地久 同舟共济 亡命之徒 望尘莫及 微不足道 无微不至 五光十色 息息相关 洗耳恭听 喜出望外 相辅相成 心心相印 兴致勃勃 胸有成竹 栩栩如生 雪中送炭 循序渐进 哑口无言 掩人耳目 扬眉吐气 一帆风顺 一鸣惊人 一视同仁 义不容辞 意味深长 迎刃而解 应接不暇 优柔寡断 有条不紊 与日俱增 语重心长 源远流长 再接再厉 斩钉截铁 朝气蓬勃 针锋相对 振振有词 争先恐后 知己知彼 纸上谈兵 众志成城 专心致志 卓有成效 自食其力 走马观花".split()
low = [(w, lv[w]) for w in probe if lv[w] < 4]
out.append(f"常见成语探针 {len(probe)} 条，level<4 的 {len(low)} 条: {low}")

# 每个音节的「常用出口数」
head = collections.defaultdict(int)
for w in idioms:
    if lv[w] >= 3:
        head[w[0]] += 0
# 用编码表拿首音节
import csv
rows = list(csv.DictReader(open(ROOT + r"\out\idioms_coded.csv", encoding="utf-8-sig")))
byid = {r["word"]: r for r in rows}
syl = collections.defaultdict(lambda: [0, 0, 0])
for w in idioms:
    r = byid.get(w)
    if not r:
        continue
    s = r["first_syl"]
    syl[s][0] += 1
    if lv[w] >= 3:
        syl[s][1] += 1
    if lv[w] >= 5:
        syl[s][2] += 1
out.append(f"音节数 {len(syl)}")
for k, label in [(0, "全部"), (1, "level>=3"), (2, "level>=5")]:
    ns = [v[k] for v in syl.values()]
    out.append(f"  {label}: 有出口的音节 {sum(1 for x in ns if x>0)}，"
               f">=2 个出口的 {sum(1 for x in ns if x>=2)}，>=5 的 {sum(1 for x in ns if x>=5)}")
worst = sorted(((s, v[1]) for s, v in syl.items()), key=lambda x: x[1])[:20]
out.append(f"level>=3 出口最少的音: {worst}")

open(ROOT + r"\temp\an_level.txt", "w", encoding="utf-8").write("\n".join(out))
print("ok")
