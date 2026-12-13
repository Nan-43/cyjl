# -*- coding: utf-8 -*-
"""把「频次信号」量化成 0..9 的熟悉度等级——用动态规划求精确最优。

为什么用 DP：
  等级必须是单调的（分越高，等级越高），这就是把排好序的词切成 9 段。
  切点怎么选，是一个「有序序列最优分段」问题，可以精确求解：
      cost = Σ_金标准词 |判定等级 − 五级表档位| * 权重   （贴合人工分级）
           + Σ_每个词 alpha / 目标档容量                  （防止某一档吞掉大半）
  状态 = (处理到第几个词, 当前等级)，转移 = 是否升级。O(N·9)，秒级。

分数本身：有 CCL 实测频次就用它；没有就用回归预测的 CCL 频次
（log(CCL+1) = 0.3889·log(THUOCL+1) + 0.2135·log(SUBTLEX+1) + 5.5183，
 中位误差 1.35 倍，r=0.69）。
"""
import json, math, os

ROOT = r"D:\1\课\人工智能基础\cyjl"
TEMP = ROOT + r"\temp"
DATA = ROOT + r"\data"

A_, B_, C_ = 0.3889, 0.2135, 5.5183
# 目标档容量（只影响分布形状，不影响单调性）
TARGET = {9: 400, 8: 550, 7: 700, 6: 900, 5: 1100, 4: 1300, 3: 1500, 2: 300, 1: 500}
# 五级表档位 → 目标等级
TGT = {"T1": 9, "T2": 8, "T3": 7, "T4": 6, "T5": 5}
# 档位权重：T1/T2 最可信，权重高
GW = {"T1": 3.0, "T2": 3.0, "T3": 2.0, "T4": 1.5, "T5": 1.5}
ALPHA = 30.0          # 分布惩罚强度


def load_signal():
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
    return th, su


def main():
    th, su = load_signal()
    ccl_path = os.path.join(DATA, "idiom_ccl.json")
    ccl = json.load(open(ccl_path, encoding="utf-8")) if os.path.exists(ccl_path) else {}
    grade = {}
    gp = os.path.join(TEMP, "grade_rows.json")
    if os.path.exists(gp):
        for g in json.load(open(gp, encoding="utf-8")):
            grade[g["word"]] = g["code"]
    idioms = [d["word"] for d in json.load(open(os.path.join(DATA, "idiom_clean.json"),
                                                encoding="utf-8"))]

    # 连续分数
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
    print(f"有频次信号的词 {N} 条（无信号 {len(idioms)-N} 条记 0 级）")

    # 金标准：在 pool 里的位置
    gold = {}
    for w, code in grade.items():
        if w in score and score[w] > 0:
            gold[w] = TGT[code]
    print(f"金标准可用于拟合 {len(gold)} 条")

    # DP：dp[i][L] = 前 i 个词、第 i 个词等级为 L 的最小代价
    # 等级 1..9，必须非降
    INF = float("inf")
    cost_size = {L: ALPHA / TARGET[L] for L in range(1, 10)}
    dp = [[INF] * 10 for _ in range(N + 1)]
    back = [[0] * 10 for _ in range(N + 1)]
    for L in range(1, 10):
        dp[0][L] = 0.0
    for i in range(1, N + 1):
        w = pool[i - 1]
        g = gold.get(w)
        for L in range(1, 10):
            c = cost_size[L]
            if g is not None:
                c += GW[grade[w]] * abs(L - g)
            # 前一个词的等级 <= L
            bestv, bestk = INF, L
            for k in range(1, L + 1):
                if dp[i - 1][k] < bestv:
                    bestv, bestk = dp[i - 1][k], k
            if bestv == INF:
                continue
            dp[i][L] = bestv + c
            back[i][L] = bestk

    # 回溯
    lastL = min(range(1, 10), key=lambda L: dp[N][L])
    lv = [0] * N
    cur = lastL
    for i in range(N, 0, -1):
        lv[i - 1] = cur
        cur = back[i][cur]
    level = {w: 0 for w in idioms}
    for i, w in enumerate(pool):
        level[w] = lv[i]

    # 统计
    import collections
    dist = collections.Counter(level.values())
    print("等级分布:", " ".join(f"{k}:{dist.get(k,0)}" for k in range(9, -1, -1)))
    common = [w for w in idioms if level[w] >= 3]
    print(f"常用库 level>=3: {len(common)} 条 ({len(common)/len(idioms)*100:.1f}%)")

    ok = ok1 = tot = 0
    conf = collections.Counter()
    for w, code in grade.items():
        if w not in level or level[w] == 0:
            continue
        tot += 1
        d = abs(level[w] - TGT[code])
        if d == 0: ok += 1
        if d <= 1: ok1 += 1
        conf[(TGT[code], level[w])] += 1
    print(f"分级表校验: 严格 {ok/tot*100:.1f}%  ±1 {ok1/tot*100:.1f}%  (n={tot})")

    # 各档样例
    print("\n各档样例")
    for L in range(9, 0, -1):
        p = [w for w in pool if level[w] == L]
        if p:
            print(f"  L{L} (n={len(p)}): {' '.join(p[-8:])}")

    # 必会探针
    must = "一心一意 画蛇添足 守株待兔 亡羊补牢 自相矛盾 井底之蛙 对牛弹琴 掩耳盗铃 刻舟求剑 实事求是 四面八方 五颜六色 七上八下 九牛一毛 十全十美 百发百中 千军万马 万无一失 狐假虎威 画龙点睛 杯弓蛇影 望梅止渴 草木皆兵 破釜沉舟 卧薪尝胆 四面楚歌 指鹿为马 滥竽充数 邯郸学步 东施效颦 塞翁失马 愚公移山 精卫填海 叶公好龙 惊弓之鸟 鹬蚌相争 螳臂当车 安步当车 按图索骥 暗箭伤人 白驹过隙 班门弄斧 半途而废 包罗万象 抱薪救火 杯水车薪 背水一战 闭门造车 鞭长莫及 变本加厉 别出心裁 彬彬有礼 病入膏肓 波澜壮阔 不耻下问 不寒而栗 不胫而走 不劳而获 不谋而合 不求甚解 不速之客 不翼而飞 不约而同 步履维艰 才高八斗 沧海一粟 藏龙卧虎 差强人意 姹紫嫣红 畅所欲言 车水马龙 沉默寡言 称心如意 诚惶诚恐 出类拔萃 唇亡齿寒 从容不迫 大器晚成 呆若木鸡 道听途说 得心应手 独树一帜 断章取义 对答如流 耳濡目染 发人深省 翻天覆地 防微杜渐 废寝忘食 分道扬镳 奋不顾身 风驰电掣 凤毛麟角 赴汤蹈火 高瞻远瞩 各抒己见 功亏一篑 孤注一掷 刮目相看 光怪陆离 鬼斧神工 含辛茹苦 好高骛远 鹤立鸡群 后来居上 囫囵吞枣 华而不实 画饼充饥 家喻户晓 见异思迁 焦头烂额 脚踏实地 津津有味 举一反三 空前绝后 脍炙人口 老马识途 力挽狂澜 两全其美 流连忘返 门庭若市 名副其实 名列前茅 目不转睛 南辕北辙 弄巧成拙 排山倒海 蓬荜生辉 蚍蜉撼树 迫在眉睫 七嘴八舌 旗鼓相当 恰到好处 青梅竹马 轻而易举 情不自禁 全神贯注 如火如荼 入木三分 三顾茅庐 舍己为人 深入浅出 事半功倍 水落石出 司空见惯 死灰复燃 随波逐流 泰然自若 天长地久 同舟共济 亡命之徒 望尘莫及 微不足道 无微不至 五光十色 息息相关 洗耳恭听 喜出望外 相辅相成 心心相印 兴致勃勃 胸有成竹 栩栩如生 雪中送炭 循序渐进 哑口无言 掩人耳目 扬眉吐气 一帆风顺 一鸣惊人 一视同仁 义不容辞 意味深长 迎刃而解 应接不暇 优柔寡断 有条不紊 与日俱增 语重心长 源远流长 再接再厉 斩钉截铁 朝气蓬勃 针锋相对 振振有词 争先恐后 知己知彼 纸上谈兵 众志成城 专心致志 卓有成效 自食其力 走马观花".split()
    bad = [(w, level.get(w, 0)) for w in must if level.get(w, 0) < 4]
    print(f"\n必会探针 {len(must)} 条，L<4 的 {len(bad)} 条: {bad}")

    # 输出阈值表（相邻档的分界值），便于写进 merge_freq.py 固化
    cuts = {}
    for L in range(1, 10):
        ws = [score[w] for w in pool if level[w] == L]
        if ws:
            cuts[L] = (min(ws), max(ws))
    print("\n各档分数区间（可用于固化阈值）")
    for L in range(9, 0, -1):
        if L in cuts:
            lo, hi = cuts[L]
            print(f"  L{L}: {lo:.0f} .. {hi:.0f}")

    json.dump({w: level[w] for w in idioms},
              open(os.path.join(TEMP, "level_dp.json"), "w", encoding="utf-8"),
              ensure_ascii=False, separators=(",", ":"))


if __name__ == "__main__":
    main()
