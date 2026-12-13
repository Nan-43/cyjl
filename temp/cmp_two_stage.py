# -*- coding: utf-8 -*-
"""两阶段分级：先用拟合阈值判「是不是常用」，再在常用库内按分数排名细分 3..9。

这样做的理由：
  · 游戏真正用到的分界是「常用 / 冷门」（level>=3），这条线要跟五级表对齐；
  · 常用库内部的 3..9 只影响排序，用排名切分能让每档都有词、不会挤成一坨；
  · 冷门库内部 1..2 同理。
"""
import json, math, collections

ROOT = r"D:\1\课\人工智能基础\cyjl"
TEMP = ROOT + r"\temp"
DATA = ROOT + r"\data"

th = {}
for line in open(TEMP + r"\THUOCL_chengyu.txt", encoding="utf-8"):
    p = [x.strip() for x in line.split("\t") if x.strip()]
    if len(p) >= 2:
        try:
            th[p[0]] = int(p[1])
        except ValueError:
            pass
su = {r["Word"]: r["WCount"]
      for r in json.load(open(TEMP + r"\subtlex-ch-wf.json", encoding="utf-8"))["data"] if r.get("Word")}
ccl = json.load(open(DATA + r"\idiom_ccl.json", encoding="utf-8"))
grade = {g["word"]: g["code"] for g in json.load(open(TEMP + r"\grade_rows.json", encoding="utf-8"))}
idioms = [d["word"] for d in json.load(open(DATA + r"\idiom_clean.json", encoding="utf-8"))]
tgt = {"T1": 9, "T2": 8, "T3": 7, "T4": 6, "T5": 5}

A_, B_, C_ = 0.3889, 0.2135, 5.5183
def pred(t, s):
    return math.expm1(A_ * math.log1p(t) + B_ * math.log1p(s) + C_) if (t or s) else 0.0

# 连续分：有 CCL 用真值，否则回归预测；都没有就是 0
score = {}
for w in idioms:
    n = ccl.get(w)
    score[w] = float(n) if n is not None else pred(th.get(w, 0), su.get(w, 0))

# 常用/冷门分界：分级表 T1-T5 全算常用，ladder 判 level>=3 的也算。
# 拟合出的边界等价于「预测 CCL >= 约 1000」，先用它。
COMMON_CUT = 1000.0
common = [w for w in idioms if score[w] >= COMMON_CUT]
rare = [w for w in idioms if 0 < score[w] < COMMON_CUT]
none_ = [w for w in idioms if score[w] <= 0]
print(f"常用 {len(common)} / 冷门(有信号) {len(rare)} / 无信号 {len(none_)}")

# 分级表校验：T 档是否都落在常用库
miss = [w for w, c in grade.items() if w in score and score[w] < COMMON_CUT]
print(f"分级表 {len(grade)} 条里被判成冷门的 {len(miss)} 条: {miss[:12]}")

# 常用库内按分数排名切 7 档（3..9）；冷门库内切 2 档（1..2）
# 常用库内部：越靠前（分数高）等级越高。分配比例让高档不至于太窄。
COMMON_FRACS = [0.10, 0.20, 0.31, 0.43, 0.57, 0.74]   # 6 个切点 → 7 档
def assign_rank(pool, fracs, lo):
    pool = sorted(pool, key=lambda w: score[w])
    n = len(pool)
    out = {}
    cuts = [int(n * f) for f in fracs]
    for i, w in enumerate(pool):
        L = lo
        for k, c in enumerate(cuts):
            if i >= c:
                L = lo + k + 1
        out[w] = L
    return out

lv = {}
lv.update(assign_rank(common, COMMON_FRACS, 3))
lv.update(assign_rank(rare, [0.55], 1))
for w in none_:
    lv[w] = 0

dist = collections.Counter(lv.values())
print("分布:", " ".join(f"{k}:{dist.get(k,0)}" for k in range(9, -1, -1)))
print("  level>=3:", sum(1 for w in idioms if lv[w] >= 3))

ok = ok1 = tot = 0
conf = collections.Counter()
for w, c in grade.items():
    if w not in lv or lv[w] == 0:
        continue
    tot += 1
    d = abs(lv[w] - tgt[c])
    if d == 0: ok += 1
    if d <= 1: ok1 += 1
    conf[(tgt[c], lv[w])] += 1
print(f"分级表: 严格 {ok/tot*100:.1f}%  ±1 {ok1/tot*100:.1f}%  (n={tot})")
print("混淆（行=金标准，列=判定）")
print("        " + " ".join(f"{i:>4}" for i in range(9, 0, -1)))
for t in range(9, 4, -1):
    print(f"  {t:>2}    " + " ".join(f"{conf.get((t,a),0):>4}" for a in range(9, 0, -1)))

print("\n各档样例（前 10）")
for L in range(9, 0, -1):
    pool = [w for w in idioms if lv[w] == L]
    print(f"  L{L} (n={len(pool)}): {' '.join(pool[:10])}")

must = "一心一意 画蛇添足 守株待兔 亡羊补牢 自相矛盾 井底之蛙 对牛弹琴 掩耳盗铃 刻舟求剑 实事求是 四面八方 五颜六色 七上八下 九牛一毛 十全十美 百发百中 千军万马 万无一失 狐假虎威 画龙点睛 杯弓蛇影 望梅止渴 草木皆兵 破釜沉舟 卧薪尝胆 四面楚歌 指鹿为马 滥竽充数 邯郸学步 东施效颦 塞翁失马 愚公移山 精卫填海 叶公好龙 惊弓之鸟 鹬蚌相争 螳臂当车 安步当车 按图索骥 暗箭伤人 白驹过隙 班门弄斧 半途而废 包罗万象 抱薪救火 杯水车薪 背水一战 闭门造车 鞭长莫及 变本加厉 别出心裁 彬彬有礼 病入膏肓 波澜壮阔 不耻下问 不寒而栗 不胫而走 不劳而获 不谋而合 不求甚解 不速之客 不翼而飞 不约而同 步履维艰 才高八斗 沧海一粟 藏龙卧虎 差强人意 姹紫嫣红 畅所欲言 车水马龙 沉默寡言 称心如意 诚惶诚恐 出类拔萃 唇亡齿寒 从容不迫 大器晚成 呆若木鸡 道听途说 得心应手 独树一帜 断章取义 对答如流 耳濡目染 发人深省 翻天覆地 防微杜渐 废寝忘食 分道扬镳 奋不顾身 风驰电掣 凤毛麟角 赴汤蹈火 高瞻远瞩 各抒己见 功亏一篑 孤注一掷 刮目相看 光怪陆离 鬼斧神工 含辛茹苦 好高骛远 鹤立鸡群 后来居上 囫囵吞枣 华而不实 画饼充饥 家喻户晓 见异思迁 焦头烂额 脚踏实地 津津有味 举一反三 空前绝后 脍炙人口 老马识途 力挽狂澜 两全其美 流连忘返 门庭若市 名副其实 名列前茅 目不转睛 南辕北辙 弄巧成拙 排山倒海 蓬荜生辉 蚍蜉撼树 迫在眉睫 七嘴八舌 旗鼓相当 恰到好处 青梅竹马 轻而易举 情不自禁 全神贯注 如火如荼 入木三分 三顾茅庐 舍己为人 深入浅出 事半功倍 水落石出 司空见惯 死灰复燃 随波逐流 泰然自若 天长地久 同舟共济 亡命之徒 望尘莫及 微不足道 无微不至 五光十色 息息相关 洗耳恭听 喜出望外 相辅相成 心心相印 兴致勃勃 胸有成竹 栩栩如生 雪中送炭 循序渐进 哑口无言 掩人耳目 扬眉吐气 一帆风顺 一鸣惊人 一视同仁 义不容辞 意味深长 迎刃而解 应接不暇 优柔寡断 有条不紊 与日俱增 语重心长 源远流长 再接再厉 斩钉截铁 朝气蓬勃 针锋相对 振振有词 争先恐后 知己知彼 纸上谈兵 众志成城 专心致志 卓有成效 自食其力 走马观花".split()
bad = [(w, lv.get(w, 0)) for w in must if lv.get(w, 0) < 4]
print(f"\n必会探针 {len(must)} 条，L<4 的 {len(bad)} 条: {bad}")
