# -*- coding: utf-8 -*-
"""最终标定：把连续熟悉度分数切成 9 档。

关键取舍（写进 README 也要讲）：
  五级分级表的档位是**人工判定**的，表自己声明「频次区间是原研究口径、非本表实测」。
  实测发现 T4/T5 的词在 CCL 上并不比 T3 低（T4 中位 6594、T5 中位 2026，
  而 T3 中位 10470）——也就是说这张表的档位并不严格按频次单调。
  所以不能拿它当硬约束（硬拟合会让某档只剩 200 条、某档塞进 4 000 条）。
  正确做法：用频次分数定排序，把五级表当**软先验**（判错一档才罚一点），
  同时约束每档规模，保证 9 档都有人、不塌缩。
"""
import json, math, os, collections

ROOT = r"D:\1\课\人工智能基础\cyjl"
TEMP = ROOT + r"\temp"
DATA = ROOT + r"\data"

A_, B_, C_ = 0.5202, 0.2593, 4.1983
TGT = {"T1": 9, "T2": 8, "T3": 7, "T4": 6, "T5": 5}
# 软先验权重：T1/T2 最可信给高一点，T4/T5 低（它们的频次与档位不自洽）
GW = {"T1": 1.2, "T2": 1.0, "T3": 0.6, "T4": 0.3, "T5": 0.3}
# 第二组金标准：一个受过普通教育的成年人肯定认识的成语。
# 这些词在游戏里必须落在「常用库」深处（level>=5），否则玩家会觉得电脑在出怪词。
MUST_TARGET = 6
MUST_W = 8.0
# 目标条数：9 档从窄到宽，常用库（>=3）合计 6 800
TARGET = {9: 320, 8: 520, 7: 760, 6: 1000, 5: 1250, 4: 1450, 3: 1500, 2: 500, 1: 379}
GAMMA = 60.0


def main():
    th = {}
    for line in open(TEMP + r"\THUOCL_chengyu.txt", encoding="utf-8"):
        p = [x.strip() for x in line.split("\t") if x.strip()]
        if len(p) >= 2:
            try:
                th[p[0]] = int(p[1])
            except ValueError:
                pass
    su = {r["Word"]: r["WCount"]
          for r in json.load(open(TEMP + r"\subtlex-ch-wf.json", encoding="utf-8"))["data"]
          if r.get("Word")}
    ccl = json.load(open(os.path.join(DATA, "idiom_ccl.json"), encoding="utf-8"))
    grade = {g["word"]: g["code"]
             for g in json.load(open(TEMP + r"\grade_rows.json", encoding="utf-8"))}
    idioms = [d["word"] for d in json.load(open(os.path.join(DATA, "idiom_clean.json"),
                                                encoding="utf-8"))]

    score = {}
    for w in idioms:
        n = ccl.get(w)
        if n is not None:
            score[w] = float(n)
        else:
            t, s = th.get(w, 0), su.get(w, 0)
            score[w] = math.expm1(A_ * math.log1p(t) + B_ * math.log1p(s) + C_) if (t or s) else 0.0

    pool = sorted((w for w in idioms if score[w] > 0), key=lambda w: score[w])
    N = len(pool)
    print(f"有信号 {N} 条；无信号 {len(idioms)-N} 条 → 0 级")

    gold = {}
    for i, w in enumerate(pool):
        c = grade.get(w)
        if c:
            gold[i] = (TGT[c], GW[c])

    # 「人人皆知」探针在 pool 里的下标
    MUST = ("一心一意 画蛇添足 守株待兔 亡羊补牢 自相矛盾 井底之蛙 对牛弹琴 掩耳盗铃 "
            "刻舟求剑 实事求是 四面八方 五颜六色 七上八下 九牛一毛 十全十美 百发百中 "
            "千军万马 万无一失 狐假虎威 画龙点睛 杯弓蛇影 望梅止渴 草木皆兵 破釜沉舟 "
            "卧薪尝胆 四面楚歌 指鹿为马 滥竽充数 邯郸学步 东施效颦 塞翁失马 愚公移山 "
            "精卫填海 叶公好龙 惊弓之鸟 鹬蚌相争 螳臂当车 安步当车 按图索骥 暗箭伤人 "
            "白驹过隙 班门弄斧 半途而废 包罗万象 抱薪救火 杯水车薪 背水一战 闭门造车 "
            "鞭长莫及 变本加厉 别出心裁 彬彬有礼 病入膏肓 波澜壮阔 不耻下问 不寒而栗 "
            "不胫而走 不劳而获 不谋而合 不求甚解 不速之客 不翼而飞 不约而同 步履维艰 "
            "才高八斗 沧海一粟 藏龙卧虎 差强人意 姹紫嫣红 畅所欲言 车水马龙 沉默寡言 "
            "称心如意 诚惶诚恐 出类拔萃 唇亡齿寒 从容不迫 大器晚成 呆若木鸡 道听途说 "
            "得心应手 独树一帜 断章取义 对答如流 耳濡目染 发人深省 翻天覆地 防微杜渐 "
            "废寝忘食 分道扬镳 奋不顾身 风驰电掣 凤毛麟角 赴汤蹈火 高瞻远瞩 各抒己见 "
            "功亏一篑 孤注一掷 刮目相看 光怪陆离 鬼斧神工 含辛茹苦 好高骛远 鹤立鸡群 "
            "后来居上 囫囵吞枣 华而不实 画饼充饥 家喻户晓 见异思迁 焦头烂额 脚踏实地 "
            "津津有味 举一反三 空前绝后 脍炙人口 老马识途 力挽狂澜 两全其美 流连忘返 "
            "门庭若市 名副其实 名列前茅 目不转睛 南辕北辙 弄巧成拙 排山倒海 蓬荜生辉 "
            "蚍蜉撼树 迫在眉睫 七嘴八舌 旗鼓相当 恰到好处 青梅竹马 轻而易举 情不自禁 "
            "全神贯注 如火如荼 入木三分 三顾茅庐 舍己为人 深入浅出 事半功倍 水落石出 "
            "司空见惯 死灰复燃 随波逐流 泰然自若 天长地久 同舟共济 亡命之徒 望尘莫及 "
            "微不足道 无微不至 五光十色 息息相关 洗耳恭听 喜出望外 相辅相成 心心相印 "
            "兴致勃勃 胸有成竹 栩栩如生 雪中送炭 循序渐进 哑口无言 掩人耳目 扬眉吐气 "
            "一帆风顺 一鸣惊人 一视同仁 义不容辞 意味深长 迎刃而解 应接不暇 优柔寡断 "
            "有条不紊 与日俱增 语重心长 源远流长 再接再厉 斩钉截铁 朝气蓬勃 针锋相对 "
            "振振有词 争先恐后 知己知彼 纸上谈兵 众志成城 专心致志 卓有成效 自食其力 "
            "走马观花").split()
    pos = {w: i for i, w in enumerate(pool)}
    must_idx = [pos[w] for w in MUST if w in pos]
    print(f"必会探针 {len(MUST)} 条，pool 内 {len(must_idx)} 条")

    total = sum(TARGET.values())
    cum, cut = 0, [0]
    for L in range(9, 1, -1):
        cum += TARGET[L]
        cut.append(max(1, min(N - 1, int(N * cum / total))))
    cut = sorted(set(cut))
    while len(cut) < 9:
        cut.append(N - 1)
    cut = cut[:9]

    def level_of(i, c):
        L = 1
        for j in range(1, 9):
            if i >= c[j]:
                L = j + 1
        return L

    def gold_cost(c):
        s = 0.0
        for i, (g, wt) in gold.items():
            s += wt * abs(level_of(i, c) - g)
        return s

    # 「人人皆知」探针：低于 MUST_TARGET 才罚，已经很高不再加奖励
    def must_cost(c):
        s = 0.0
        for i in must_idx:
            d = MUST_TARGET - level_of(i, c)
            if d > 0:
                s += MUST_W * d
        return s

    def size_cost(c):
        cnt = collections.Counter(level_of(i, c) for i in range(N))
        s = 0.0
        for L in range(1, 10):
            d = (cnt.get(L, 0) - TARGET[L]) / TARGET[L]
            s += GAMMA * d * d
        return s

    def total_cost(c):
        return gold_cost(c) + size_cost(c) + must_cost(c)

    cur = total_cost(cut)
    print(f"初始代价 {cur:.1f} 切点 {cut}")

    for sweep in range(14):
        improved = False
        for j in range(1, 9):
            lo = cut[j - 1] + 1
            hi = cut[j + 1] - 1 if j + 1 < 9 else N - 1
            if hi <= lo:
                continue
            span = max(1, (hi - lo) // 80)
            best_p, best_c = cut[j], None
            for p in list(range(lo, hi + 1, span)) + [hi]:
                old = cut[j]
                cut[j] = p
                c = total_cost(cut)
                cut[j] = old
                if best_c is None or c < best_c:
                    best_p, best_c = p, c
            if best_c is not None and best_c < cur - 1e-9:
                cut[j] = best_p
                cur = best_c
                improved = True
        print(f"  sweep {sweep}: {cur:.1f} {cut}")
        if not improved:
            break

    level = {w: 0 for w in idioms}
    for i, w in enumerate(pool):
        level[w] = level_of(i, cut)

    dist = collections.Counter(level.values())
    print("\n分布:", " ".join(f"{k}:{dist.get(k,0)}" for k in range(9, -1, -1)))
    common = [w for w in idioms if level[w] >= 3]
    print(f"常用库 {len(common)} 条 ({len(common)/len(idioms)*100:.1f}%)")

    ok = ok1 = tot = 0
    for w, c in grade.items():
        if w not in level or level[w] == 0:
            continue
        tot += 1
        d = abs(level[w] - TGT[c])
        if d == 0: ok += 1
        if d <= 1: ok1 += 1
    print(f"分级表（软先验，仅供参考）: 严格 {ok/tot*100:.1f}%  ±1 {ok1/tot*100:.1f}%  (n={tot})")

    print("\n各档样例")
    for L in range(9, 0, -1):
        p = [w for w in pool if level[w] == L]
        if p:
            print(f"  L{L} (n={len(p)}): {' '.join(p[:6])} … {' '.join(p[-3:])}")

    must = "一心一意 画蛇添足 守株待兔 亡羊补牢 自相矛盾 井底之蛙 对牛弹琴 掩耳盗铃 刻舟求剑 实事求是 四面八方 五颜六色 七上八下 九牛一毛 十全十美 百发百中 千军万马 万无一失 狐假虎威 画龙点睛 杯弓蛇影 望梅止渴 草木皆兵 破釜沉舟 卧薪尝胆 四面楚歌 指鹿为马 滥竽充数 邯郸学步 东施效颦 塞翁失马 愚公移山 精卫填海 叶公好龙 惊弓之鸟 鹬蚌相争 螳臂当车 安步当车 按图索骥 暗箭伤人 白驹过隙 班门弄斧 半途而废 包罗万象 抱薪救火 杯水车薪 背水一战 闭门造车 鞭长莫及 变本加厉 别出心裁 彬彬有礼 病入膏肓 波澜壮阔 不耻下问 不寒而栗 不胫而走 不劳而获 不谋而合 不求甚解 不速之客 不翼而飞 不约而同 步履维艰 才高八斗 沧海一粟 藏龙卧虎 差强人意 姹紫嫣红 畅所欲言 车水马龙 沉默寡言 称心如意 诚惶诚恐 出类拔萃 唇亡齿寒 从容不迫 大器晚成 呆若木鸡 道听途说 得心应手 独树一帜 断章取义 对答如流 耳濡目染 发人深省 翻天覆地 防微杜渐 废寝忘食 分道扬镳 奋不顾身 风驰电掣 凤毛麟角 赴汤蹈火 高瞻远瞩 各抒己见 功亏一篑 孤注一掷 刮目相看 光怪陆离 鬼斧神工 含辛茹苦 好高骛远 鹤立鸡群 后来居上 囫囵吞枣 华而不实 画饼充饥 家喻户晓 见异思迁 焦头烂额 脚踏实地 津津有味 举一反三 空前绝后 脍炙人口 老马识途 力挽狂澜 两全其美 流连忘返 门庭若市 名副其实 名列前茅 目不转睛 南辕北辙 弄巧成拙 排山倒海 蓬荜生辉 蚍蜉撼树 迫在眉睫 七嘴八舌 旗鼓相当 恰到好处 青梅竹马 轻而易举 情不自禁 全神贯注 如火如荼 入木三分 三顾茅庐 舍己为人 深入浅出 事半功倍 水落石出 司空见惯 死灰复燃 随波逐流 泰然自若 天长地久 同舟共济 亡命之徒 望尘莫及 微不足道 无微不至 五光十色 息息相关 洗耳恭听 喜出望外 相辅相成 心心相印 兴致勃勃 胸有成竹 栩栩如生 雪中送炭 循序渐进 哑口无言 掩人耳目 扬眉吐气 一帆风顺 一鸣惊人 一视同仁 义不容辞 意味深长 迎刃而解 应接不暇 优柔寡断 有条不紊 与日俱增 语重心长 源远流长 再接再厉 斩钉截铁 朝气蓬勃 针锋相对 振振有词 争先恐后 知己知彼 纸上谈兵 众志成城 专心致志 卓有成效 自食其力 走马观花".split()
    bad = [(w, level.get(w, 0)) for w in must if level.get(w, 0) < 4]
    print(f"\n必会探针 {len(must)} 条，L<4 的 {len(bad)} 条: {bad}")

    # 固化阈值：相邻档的分界分数（升序 8 个）
    cuts = []
    for j in range(1, 9):
        i = cut[j]
        cuts.append(score[pool[i]])
    print("\n分界分数（升序）:")
    print("  " + ", ".join(f"{x:.0f}" for x in cuts))

    json.dump({"cuts": cuts, "level": {w: level[w] for w in idioms}},
              open(os.path.join(TEMP, "level_final.json"), "w", encoding="utf-8"),
              ensure_ascii=False, separators=(",", ":"))
    print("已写 temp/level_final.json")


if __name__ == "__main__":
    main()
