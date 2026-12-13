# -*- coding: utf-8 -*-
"""在「分数已排序」的一维序列上找 8 个切点，把词分成 9 档。

目标函数两项：
  ① 贴合人工分级：五级表 660 条金标准，判错一档罚 weight·|ΔL|；
  ② 档位规模别失衡：每档条数尽量靠近 TARGET，避免某档吞掉半个词库。

用坐标下降：每次只动一个切点，只在受影响的区间内重算代价。
一维单调分段下这是精确的局部最优，几轮就收敛。
"""
import json, math, os, collections

ROOT = r"D:\1\课\人工智能基础\cyjl"
TEMP = ROOT + r"\temp"
DATA = ROOT + r"\data"

A_, B_, C_ = 0.3889, 0.2135, 5.5183
TGT = {"T1": 9, "T2": 8, "T3": 7, "T4": 6, "T5": 5}
GW = {"T1": 3.0, "T2": 3.0, "T3": 2.0, "T4": 1.5, "T5": 1.5}
# 目标条数：常用库（>=3）约 6 800 条
TARGET = {9: 300, 8: 500, 7: 700, 6: 950, 5: 1200, 4: 1450, 3: 1700, 2: 500, 1: 379}
GAMMA = 40.0        # 规模项权重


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
    print(f"金标准 {len(gold)} 条在 pool 内")

    # cut[j] = 第 j+1 档的起始下标（j=0..8），cut[0] 恒为 0
    total_target = sum(TARGET.values())
    cum = 0
    cut = [0]
    for L in range(9, 1, -1):
        cum += TARGET[L]
        cut.append(max(1, min(N - 1, int(N * cum / total_target))))
    cut = sorted(set(cut))
    while len(cut) < 9:
        cut.append(N - 1)
    cut = cut[:9]
    print("初始切点", cut)

    def level_of(i):
        L = 1
        for j in range(1, 9):
            if i >= cut[j]:
                L = j + 1
        return L

    def gold_cost(i0, i1):
        c = 0.0
        for i in range(i0, i1):
            g = gold.get(i)
            if g:
                c += g[1] * abs(level_of(i) - g[0])
        return c

    def size_cost():
        cnt = collections.Counter(level_of(i) for i in range(N))
        c = 0.0
        for L in range(1, 10):
            d = (cnt.get(L, 0) - TARGET[L]) / TARGET[L]
            c += GAMMA * d * d
        return c

    def total_cost():
        return gold_cost(0, N) + size_cost()

    cur = total_cost()
    print(f"初始代价 {cur:.1f}")

    for sweep in range(12):
        improved = False
        for j in range(1, 9):
            lo = cut[j - 1] + 1
            hi = cut[j + 1] - 1 if j + 1 < 9 else N - 1
            if hi <= lo:
                continue
            # 候选位置：在邻域内扫，兼顾速度与精度
            span = max(1, (hi - lo) // 60)
            cands = list(range(lo, hi + 1, span)) + [hi]
            best_p, best_c = cut[j], None
            for p in cands:
                old = cut[j]
                cut[j] = p
                c = total_cost()
                cut[j] = old
                if best_c is None or c < best_c:
                    best_p, best_c = p, c
            if best_c is not None and best_c < cur - 1e-6:
                cut[j] = best_p
                cur = best_c
                improved = True
        print(f"  sweep {sweep}: 代价 {cur:.1f} 切点 {cut}")
        if not improved:
            break

    level = {w: 0 for w in idioms}
    for i, w in enumerate(pool):
        level[w] = level_of(i)

    dist = collections.Counter(level.values())
    print("\n分布:", " ".join(f"{k}:{dist.get(k,0)}" for k in range(9, -1, -1)))
    common = [w for w in idioms if level[w] >= 3]
    print(f"常用库 {len(common)} 条 ({len(common)/len(idioms)*100:.1f}%)")

    ok = ok1 = tot = 0
    conf = collections.Counter()
    for w, c in grade.items():
        if w not in level or level[w] == 0:
            continue
        tot += 1
        d = abs(level[w] - TGT[c])
        if d == 0: ok += 1
        if d <= 1: ok1 += 1
        conf[(TGT[c], level[w])] += 1
    print(f"分级表: 严格 {ok/tot*100:.1f}%  ±1 {ok1/tot*100:.1f}%  (n={tot})")

    print("\n各档样例（最常用的一端）")
    for L in range(9, 0, -1):
        p = [w for w in pool if level[w] == L]
        if p:
            print(f"  L{L} (n={len(p)}): {' '.join(p[:6])} … {' '.join(p[-4:])}")

    must = "一心一意 画蛇添足 守株待兔 亡羊补牢 自相矛盾 井底之蛙 对牛弹琴 掩耳盗铃 刻舟求剑 实事求是 四面八方 五颜六色 七上八下 九牛一毛 十全十美 百发百中 千军万马 万无一失 狐假虎威 画龙点睛 杯弓蛇影 望梅止渴 草木皆兵 破釜沉舟 卧薪尝胆 四面楚歌 指鹿为马 滥竽充数 邯郸学步 东施效颦 塞翁失马 愚公移山 精卫填海 叶公好龙 惊弓之鸟 鹬蚌相争 螳臂当车 安步当车 按图索骥 暗箭伤人 白驹过隙 班门弄斧 半途而废 包罗万象 抱薪救火 杯水车薪 背水一战 闭门造车 鞭长莫及 变本加厉 别出心裁 彬彬有礼 病入膏肓 波澜壮阔 不耻下问 不寒而栗 不胫而走 不劳而获 不谋而合 不求甚解 不速之客 不翼而飞 不约而同 步履维艰 才高八斗 沧海一粟 藏龙卧虎 差强人意 姹紫嫣红 畅所欲言 车水马龙 沉默寡言 称心如意 诚惶诚恐 出类拔萃 唇亡齿寒 从容不迫 大器晚成 呆若木鸡 道听途说 得心应手 独树一帜 断章取义 对答如流 耳濡目染 发人深省 翻天覆地 防微杜渐 废寝忘食 分道扬镳 奋不顾身 风驰电掣 凤毛麟角 赴汤蹈火 高瞻远瞩 各抒己见 功亏一篑 孤注一掷 刮目相看 光怪陆离 鬼斧神工 含辛茹苦 好高骛远 鹤立鸡群 后来居上 囫囵吞枣 华而不实 画饼充饥 家喻户晓 见异思迁 焦头烂额 脚踏实地 津津有味 举一反三 空前绝后 脍炙人口 老马识途 力挽狂澜 两全其美 流连忘返 门庭若市 名副其实 名列前茅 目不转睛 南辕北辙 弄巧成拙 排山倒海 蓬荜生辉 蚍蜉撼树 迫在眉睫 七嘴八舌 旗鼓相当 恰到好处 青梅竹马 轻而易举 情不自禁 全神贯注 如火如荼 入木三分 三顾茅庐 舍己为人 深入浅出 事半功倍 水落石出 司空见惯 死灰复燃 随波逐流 泰然自若 天长地久 同舟共济 亡命之徒 望尘莫及 微不足道 无微不至 五光十色 息息相关 洗耳恭听 喜出望外 相辅相成 心心相印 兴致勃勃 胸有成竹 栩栩如生 雪中送炭 循序渐进 哑口无言 掩人耳目 扬眉吐气 一帆风顺 一鸣惊人 一视同仁 义不容辞 意味深长 迎刃而解 应接不暇 优柔寡断 有条不紊 与日俱增 语重心长 源远流长 再接再厉 斩钉截铁 朝气蓬勃 针锋相对 振振有词 争先恐后 知己知彼 纸上谈兵 众志成城 专心致志 卓有成效 自食其力 走马观花".split()
    bad = [(w, level.get(w, 0)) for w in must if level.get(w, 0) < 4]
    print(f"\n必会探针 {len(must)} 条，L<4 的 {len(bad)} 条: {bad}")

    print("\n各档分数区间")
    for L in range(9, 0, -1):
        ws = [score[w] for w in pool if level[w] == L]
        if ws:
            print(f"  L{L}: {min(ws):.0f} .. {max(ws):.0f}")

    json.dump({w: level[w] for w in idioms},
              open(os.path.join(TEMP, "level_cuts.json"), "w", encoding="utf-8"),
              ensure_ascii=False, separators=(",", ":"))
    print("\n已写 temp/level_cuts.json")


if __name__ == "__main__":
    main()
