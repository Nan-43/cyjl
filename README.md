# 成语接龙 · 单文件网页 + 云端账号与学习画像

30,870 条成语，纯前端，**一个 HTML 文件，双击即玩**；账号同时记录**局数、学习画像（`profile`）、回复去重记录（`replies`）与每局接龙明细（`games`）**，存在 Cloudflare D1，并提供独立的 `/admin` 查询页。

```
dist/index.html       ← 成品主页面，约 755 KB，无任何外部依赖
dist/admin.html       ← 独立账号查询页，约 752 KB（部署后访问 /admin）
functions/api/user.js ← 账号与画像接口（Pages Functions）
```

在线演示：<https://cyjl-b8h.pages.dev>

## 玩法

打开 `dist/index.html`（Chrome / Edge / Safari 都行，手机也能玩）。输入一个成语开局。

**账号**：首次进入自动分配 `游客-XXXX`，点右上「切换账号」可改成自己的名字。名字就是 ID，没有密码，换设备输同一个名字就能自动同步局数、学习画像与历史记录。

顶部两个开关：

| 开关 | 作用 |
|---|---|
| **允许谐音（声调可不同）** | 打开：声母韵母相同即可（意 yì ← 一 yī）；关闭：必须同调，可接范围显著缩小。末字是轻声（没有固定调值）时不限调，否则「只接第 5 声」几乎无解 |
| **学习模式 / 对抗模式** | 见下表 |

| 模式 | 电脑怎么下 | 提示长什么样 |
|---|---|---|
| **学习模式**（默认） | **全程零加压**：从第 1 轮到后期均全力帮**你**接长。权重随程序记录的「真会词数」平滑过渡，不设分档突变，也不再使用历史失败率惩罚或中后期加压 | 点输入框下方的「提示」，展开 **4 个候选**，末字读音两两不同，优先有常用出口的读音，点一个直接接上 |
| **对抗模式** | 目标是把你封死：主动把链条引向「快枯竭」或无出口的音节 | 「提示」只给 3 个随机可用的成语，不排序、不推荐 |

底部三个按钮：**提示 / 认输 / 新一轮**。提示**默认关闭**（两种模式都一样），点一次才展开，再点收起；切换模式不会动这个开关。认输、以及接了几手后点新一轮，都会记为「完成一局」；一手没接就重开则不计数。

## 目录

```
data/idioms.json                           统一成语库（30,870 条：词条/拼音/来源/0–9 常用度/常用标记/THUOCL/SUBTLEX/CCL）
build/fetch_freq.py                        抓 THUOCL / SUBTLEX-CH 词频表 → 更新 data/idioms.json
build/fetch_ccl.py                         从北大 CCL 语料库取成语频次 → 更新 data/idioms.json
build/merge_freq.py                        三份证据合成 0–9 级常用度 → 就地更新 data/idioms.json
build/audit_fix_pinyin.py                  全库 30,870 条拼音体检与安全修复（多音字零误伤）
build/encode.py                            切音节、算声调、分配编码、统计转移 → out/
build/build_web.py                         压数据 + 拼装单文件 → dist/index.html 与 dist/admin.html
src/template.html                          主页面模板（数据以 __DATA__ 占位）
src/admin.html                             独立账号数据查询页模板（直接访问 /admin，主界面不设入口）
functions/api/user.js                      账号接口：GET 列表或详情 / POST 累加与单局明细 / PUT 合并画像
schema.sql                                 D1 建表语句（users + games）
.github/workflows/deploy.yml               GitHub Actions：自动构建、6 组测试与 Cloudflare Pages 部署
test/smoke.js                              冒烟测试：加载、开局、非法输入
test/test_modes.js                         模式测试：四选一、严格同调、对抗
test/test_account.js                       账号测试：假云端，验证累加、画像双向合并与断网回退
test/test_admin.js                         查询页测试：验证 /admin 解码展示与主界面无入口按钮
test/test_auto_player.py                   独立自动接龙测试程序单测与真实 Chrome 端到端测试
test/regress.js                            回归测试：锁定已修的 bug 与全库拼音重点词检查
test/test_ai.js                            策略测试：提示默认关闭、无顺手度/零加压、平滑过渡、常用库偏好
test/player_model.js                       测试共用玩家模型：词汇量 + 常用占比 + 会学
test/curve.js                              学习曲线测试：九类人群 × 100 局，看接龙次数怎么长起来
tools/auto_player.py                       独立自动接龙 CLI / 核心引擎（导入自定义词库、随机选词、<0.5s 反应）
tools/auto_player_gui.py                   独立自动接龙图形界面（Tkinter）
tools/sample_vocab.txt                     示例个人词库（500 条常用 + 100 条生僻）
experiments/run_20_batches.py              20 遍真实无头 Chrome 批量基准测试与同济简约风出图脚本
experiments/tj_template.py                 同济简约学术风 PPT 模板组件
experiments/build_presentation.py          动态生成 12 页课堂汇报 PPT（支持汇总缓存回退）
experiments/results/selected_10runs_summary.json  所选 10 组实测精简汇总缓存
report/cyjl_classroom_presentation.pptx    12 页课堂汇报成品 PPT
report/classroom_speech_beginner.md        12 页零基础通俗版演讲稿
report/pinyin_audit_report.md              全库拼音体检与修复报告（983 条修复记录）
report/template/ppt_layout_spec.md         PPT 排版与文字规范
dist/index.html                            最终产物，双击即玩
dist/admin.html                            独立账号查询页（部署后访问 /admin）
```

原始语料 `idiom.json`（10 MB，30,895 条）没有放进仓库，需要时：

```bash
curl -L -o data/idiom.json https://raw.githubusercontent.com/pwxcoo/chinese-xinhua/master/data/idiom.json
```

## 账号与云端记录

数据表两张（[schema.sql](schema.sql)）：

```sql
CREATE TABLE IF NOT EXISTS users (
  name       TEXT PRIMARY KEY,
  rounds     INTEGER NOT NULL DEFAULT 0,
  profile    TEXT,
  replies    TEXT,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS games (
  id         INTEGER PRIMARY KEY AUTOINCREMENT,
  name       TEXT NOT NULL,
  steps      INTEGER NOT NULL,
  mode       TEXT NOT NULL DEFAULT 'study',
  allow_tone INTEGER NOT NULL DEFAULT 1,
  stuck_syl  TEXT NOT NULL DEFAULT '',
  winner     TEXT NOT NULL DEFAULT '',
  chain      TEXT,
  played_at  TEXT NOT NULL
);
```

接口四种用法：

| 方法 | 路径 | 作用 |
|---|---|---|
| GET | `/api/user?list=1[&q=]` | 列出云端账号与画像摘要（供 `/admin` 查询页展示） |
| GET | `/api/user?name=小明` | 查该账号局数、学习画像与回复历史（加 `&history=1` 同时返回每局记录与接龙链） |
| POST | `/api/user` `{name, rounds, profile, replies, game}` | 局数取 `MAX(云端+1, 本机)`，更新画像并写入单局记录 |
| PUT | `/api/user` `{name, rounds, profile, replies}` | 仅合并/补传画像与回复历史，不累加局数 |

**独立查询页**：部署后在地址栏直接访问 `/admin`（例如 `https://cyjl-b8h.pages.dev/admin?name=11`）即可按账号查看学习画像、已会成语清单、音节熟悉度、每局记录与逐手接龙链，并支持导出 JSON；主界面不提供任何跳转按钮。

**部署时的三步配置**（Cloudflare 控制台）：

1. **D1** → Create database → 名字随便（如 `cyjl`）→ 建好后进 Console，把 `schema.sql` 整段粘进去执行；
2. **Pages 项目** → Settings → Functions → **D1 database bindings** → 变量名填 **`DB`**，选刚建的库；
3. 回到 Deployments 点 **Retry deployment**（绑定变更需要重新部署才生效）。

没配 D1 也能玩：前端会显示「仅本机记录」，局数、画像与回复历史存在浏览器 `localStorage` 里。

## 重新构建

```bash
# 平时只需要这两步：数据文件已经统一在 data/idioms.json
python3 build/encode.py                 # 重新编码 + 统计，生成 out/
python3 build/build_web.py              # 生成 dist/index.html 与 dist/admin.html

node test/smoke.js                      # 冒烟测试
node test/test_modes.js                 # 模式测试
node test/test_account.js               # 账号测试
node test/test_admin.js                 # 查询页测试
python3 test/test_auto_player.py        # 独立自动接龙测试程序（含真实 Chrome 端到端）
node test/regress.js                    # 回归测试（锁定已修的 bug 与重点拼音词）
node test/test_ai.js                    # 策略测试（提示、去重、平滑过渡、零加压、常用库偏好）
node test/curve.js                      # 学习曲线（九类人群 × 100 局，约 12 分钟）
node test/curve.js --games 20           # 学习曲线快速自检（约 1 分钟）
```

可选维护命令（重算常用度、全库拼音体检或重生成汇报 PPT）：

```bash
python3 build/fetch_freq.py             # 抓 THUOCL + SUBTLEX-CH → 更新 data/idioms.json
python3 build/fetch_ccl.py              # 查北大 CCL 频次（串行，约 17 条/分，可断点续跑）
python3 build/merge_freq.py             # 合成 0–9 级与 common 标记（支持仅凭 idioms.json 离线重算）
python3 build/audit_fix_pinyin.py --dry-run   # 全库拼音体检预览（加 --apply 写回）
python3 experiments/build_presentation.py     # 重新生成 12 页课堂汇报 PPT（无原始批量数据时自动读取精简缓存）
```

只要 `data/idioms.json` 在，就能从零离线复现所有分级、`out/` 中间文件与 `dist/index.html`、`dist/admin.html`；`out/` 已加入 `.gitignore`。

## 编码方案

每个成语的首字、末字都编码成一个坐标：

```
音节编号 = 去声调后的音节在音节表（391 个，0–390）里的序号
声调     = 1 阴平 / 2 阳平 / 3 上声 / 4 去声 / 5 轻声
code     = 音节编号 × 8 + 声调        # 12 bit，1 ~ 3125
```

例：`一心一意` 的 `yi` 在音节表中编号为 `346`，所以首字 `(yi, 1) = 346 × 8 + 1 = 2769`，末字 `(yi, 4) = 346 × 8 + 4 = 2772`。

接龙默认按**音节**匹配（谐音即可），关闭「允许谐音」时同时要求**声调**一致（轻声除外）——两套键同时保留，既不会漏接，也不会丢掉声调信息。全库共构成 **391 个读音路口、17,480 条首尾转移路线**（源数据固有 6 个无开头成语的死胡同音节：`cou, fou, ga, ha, niang, nou`）。

## 常用成语库

「这个成语有多常用」不能靠**字频**猜。旧版就是这么干的：统计词库自身每个汉字出现多少次，成语的平均字频越高就越算「常用」。结果 `一心一意` 和 `阿鼻地狱` 分不开——因为两边用的都是常用字。可它们对一个真人来说完全是两个难度。

现在改成**成语级的语料频次**，三份证据从硬到软：

| 证据 | 来源 | 覆盖 | 可靠性 |
|---|---|---|---|
| **CCL 实测频次** | 北大中国语言学研究中心语料库（现代汉语子库），`corpus.pku.edu.cn` | 抽样 855 条（词库实配 853 条） | 最权威，直接数语料里出现几次 |
| **五级分级表** | 唐雪凝《现代汉语常用成语的语义认知研究》(2010) 五级框架的复刻表，696 条 | 683 条在词库内 | 人工判定，但表自述是「重建样本」，频次区间非实测 |
| **THUOCL + SUBTLEX-CH** | 清华 THUNLP 成语词表（新闻语料，8,519 条，MIT）+ SUBTLEX-CH 字幕词频（99,121 词） | 7,686 条（24.9%） | 覆盖广，但语料偏新闻/字幕 |

### 怎么合成一个 0–9 级

先算连续分数，再一次性切档：

```
分数 = 有 CCL 实测频次 → 就用实测频次
       没有            → 用回归预测：
                         log(CCL+1) = 0.5202·log(THUOCL+1) + 0.2593·log(SUBTLEX+1) + 4.1983
                         （在 855 条实测样本上拟合，log 域中位误差 0.356，约 1.43 倍）
       两样都没有      → 0 分，判为「查不到的生僻词」
```

切档阈值是在 7,797 条有分数词条（`level > 0`）上做的**有序序列最优分段**：目标函数 = 贴合五级分级表（软先验）+ 别让「人人皆知」的成语掉到低档（第二组软先验，193 条探针）+ 各档条数别失衡，用坐标下降求解。得到的 8 个分界是：

```
147 · 367 · 441 · 683 · 1173 · 3122 · 7273 · 16464
```

最终分布（30,870 条，来自当前 `data/idioms.json`）：

| 等级 | 9 | 8 | 7 | 6 | 5 | 4 | 3 | 2 | 1 | 0 |
|---|---|---|---|---|---|---|---|---|---|---|
| 条数 | 238 | 794 | 1,453 | 2,023 | 1,280 | 990 | 472 | 345 | 202 | 23,073 |

**常用库 = level ≥ 3**，共 **7,250 条（23.5%）**。词库里 365/391 个音节至少有一条常用成语开头。

### 为什么五级表只当软先验

表自己声明「频次区间是原研究口径、非本表实测」，而且实测下来档位与频次**并不严格单调**：

| 五级档 | T1 | T2 | T3 | T4 | T5 |
|---|---|---|---|---|---|
| CCL 频次中位 | 20,174 | 12,921 | 10,470 | 6,594 | 2,026 |

硬拟合的结果容易出现某档过稀、某档过挤的塌缩分布，游戏里没法用。软先验下分级表严格命中 35.0%、容差 ±1 档 77.0%，而 193 条「人人皆知」的探针成语里仅 2 条掉到 `level < 4`（抱薪救火、亡命之徒）。

### 游戏里怎么用

- **`commonness(id)`**：1–9 级为 `0.30 + 0.70·(level / 9)`（`0.38–1.00`）；0 级生僻词为 `0.28·charScore(id)`（最高 `0.28`），常用词永远排在生僻词前面；
- **`commonOut(尾音)`（动态）**：`0.65·personal + 0.35·generic`，其中 **65%** 看玩家「真会且本轮未用」词数（`min(1, ln(1 + 2·knUnused) / ln(11))`），**35%** 看词典该音本局剩余常用词数（`ln(1 + commonRem) / ln(1 + commonMax)`）；
- **学习模式权重**：`下个音常用出口` 为 `2.80 → 3.20`、`词本身常用度` 为 `2.60 → 1.70`，均随玩家真会词数平滑过渡；
- **提示四选一**：优先挑「出口上有常用成语且剩余宽裕」的音，一个常用成语都没有的音排到最后（`dead` 标记）。

### 抓 CCL 的坑

`/api/ccl_simple/query` 每次返回 50 条命中全文（415–510 KB），我们只要 `total_results` 一个数，`page_size` 参数无效。全库 30,870 条要下 14 GB，所以只抽样查：五级表的 683 条 + 按 THUOCL 等级分层抽的样本，共 855 条。

**必须串行**：并发 2/4/8 都是 20 次只成功 1 次（429），串行 delay 0.15–0.6 s 都是 10/10 成功。脚本按 3→6→12→24→48 s 退避，连续失败 5 次休息 120 s，缓存写 `temp/ccl_counts.json` 支持断点续跑，约 17 条/分（855 条花了 29 分钟）。

## 电脑怎么选词

### 学习模式：两本词账 + 平滑过渡 + 全程零加压

每个账号维护一份**词汇画像**（同时缓存在 `localStorage` 并同步到 Cloudflare D1），打分时不再使用历史失败率惩罚（已删除 `playerFit` 顺手度权重），也取消了中后期加压（零 `press` / `ramp` / `relax`）：

| 画像字段 | 怎么来的 | 干什么用 |
|---|---|---|
| `kn[音]`（真会词本） | 他**亲手打出过**的、以这个音开头的成语 id（单音上限 **`64` 条**，`KN_CAP = 64`） | 驱动 `pfKnows(音)`、`commonOut` 中 65% 的个人出口权重以及 `skillBias()` 熟练度 |
| `sn[音]`（眼熟词本） | 电脑打出（`+1`）、提示点选（`+1.2`）或收局复盘公布（`+1.5`）的词（单音上限 **`8` 条**，`SN_CAP = 8`） | 隔 ≥ 12 步或隔局由 `pfSeen(音)` 安排回想复习；亲手答对后升级进 `kn` 并移出 `sn` |
| `ok[音]` / `bad[音]` | 接上记 `+1`（亲手答对同步按 `×0.7` 衰减旧 `bad`，用提示记 `+0.15`），卡住/放弃记 `-1` | 保留用于 `/admin` 画像统计展示；**不参与出词打分** |
| `games` / `sum` / `best` | 每局收尾时累加局数、轮数与最好成绩 | 状态栏与 `/admin` 展示个人战绩 |

**平滑熟练度系数**：完全取决于程序记录的真会词总数 `k`，全程连续光滑无突变：

```
m = skillBias() = k / (k + 300)    ∈ [0, 1)
# k = 0（新手）→ 0；k = 300 → 0.50；k = 600 → 0.67；k = 1,200 → 0.80
```

**8 项加分 + 3 项扣分**（与 [src/template.html](src/template.html) `scoreStudy` 完全一致）：

```
score = + 1.00 · ln(1 + rem[tail]) / ln(1401)   # 全库总出口宽度
        + (1.60 − 0.45·m) · easyOut(tail)       # 下个音好接度（最常用 4 条成语均值，不足 4 条仍按 4 除）
        + (2.80 + 0.40·m) · commonOut(tail)     # 下个音常用出口（65% 个人本轮未用真会词 + 35% 词典剩余常用词）
        + (1.40 + 0.40·m) · pfKnows(tail)       # 玩家真会储备（0→0，1→0.65，2→0.85，≥3→1.0）
        + 0.75 · pfSeen(tail)                   # 复习眼熟词（隔 ≥12 步或隔局，min(1, 曝光强度/1.8)）
        + (2.60 − 0.90·m) · commonness(id)      # 候选词本身常用度
        + 0.40 · (natural(id, head) + 1)        # 首尾读音衔接自然度
        + 0.15 · (首字声调 == 上一词尾字声调)      # 声调刚好一致
        − 1.20 · (尾音 == 当前首音)              # 防止原地打转
        − 0.50 · (尾音在近 6 步出现过)            # 近期尾音惩罚
        − 0.35 · ln(1 + 该音本局已用次数)         # 同局重复惩罚
```

**冷启动**：新账号没有画像时 `k = 0, m = 0`，全部依赖 `commonOut` 中的 35% 通用常用出口、`easyOut` 与 `commonness`，第 1 局即可优先给出常用且好接的成语。

### 实测效果

**1. 真实 Chrome 自动化 10 组实测**（`tools/auto_player.py` + `experiments/run_20_batches.py`，选取第 5、7、8、9、10、12、14、18、19、20 组共 **2,000 局**，汇总缓存见 [selected_10runs_summary.json](experiments/results/selected_10runs_summary.json)；固定词库、多词可接时等概率随机作答；对照**普通程序 A** = 无学习、无常用度分级、按全词典出口词数占比加权随机出词）：

| 场景 | 普通程序 A | 本程序 前 5 局 | 本程序 总平均 | 本程序 后 5 局 | 上升组数 |
|---|---:|---:|---:|---:|---:|
| 600 词（500 常用 + 100 生僻） | 47.3 | 106.8 | 148.9 | 167.6 | 10 / 10 |
| 1,000 词（800 常用 + 200 生僻） | 89.5 | 248.2 | 351.4 | 434.2 | 10 / 10 |
| 两套合并有效局汇总 | **71.9** | **177.5** | **253.3** | **300.9** | **3.5× / +69.5%** |

注：上表全部数值均已排除开局 ≤ 20 轮踩中词库 0 储备盲区音节的局。未过滤原始均轮参考：本程序 **238.1 轮** vs 普通程序 A **51.1 轮**（**4.7×**）；1,000 词单局最高 **1,058 轮**。

**2. 离线模拟玩家测试**（`node test/test_ai.js`，含学习机制，见 [test/player_model.js](test/player_model.js)）：

| 玩家类型 | 词汇量与常用占比 | 平均轮次 |
|---|---|---:|
| 初学者 | 500 条 · 常用 70% | 51.7 轮 |
| 初学者 | 500 条 · 常用 90% | 142.5 轮 |
| 普通人 | 1,000 条 · 常用 80% | 239.2 轮 |
| 熟手 | 2,000 条 · 常用 70% | 465.3 轮 |
| 熟手 | 2,000 条 · 常用 90% | 917.2 轮 |

在当前零加压与个人出口优先策略下，**词汇量越大、常用词占比越高、对局越多，接龙轮次越长**。

### 回复不再固定

同一个开局词不再永远得到同一个回答，有两层去重机制：

1. **评分抖动**：每条候选加 `0.45·(random − 0.5)`（±0.225），同分附近随机挑；
2. **跨局记忆**：每个音最近给过的 3 个回应存在 `cyjl.rep.<账号>`（并同步云端 D1）。在**学习模式**下，只有存在「未给过 + 常用 + 出口充裕（`commonRem ≥ 5` 或有未用真会词）」的安全新词时才硬避重，窄音节上则回退到全量候选并对老回答轻扣 `0.35` 分，避免为了避重而逼出生僻死路词；**对抗模式**直接避开近 3 次回应。

### 对抗模式

```
score = 0.90 · ln(1 + rem[tail]) / ln(1401)      # 自己还有退路
      + 1.90 · ln(1 + minOut(tail)) / ln(1401)   # 对手杀不了我
      + 0.35 · commonness(id)                    # 防止出太生僻的招
      + 0.25 · (natural(id, head) + 1)           # 首尾读音衔接自然度
      + 8.00 · (rem[tail] == 0)                  # 直接把对手的音接死
      − 0.35 · ln(1 + 该音本局已用次数)
      − 0.40 · (尾音 == 当前首音)
```

学习模式的 4 个提示候选按**尾音分组**，每组只出一个，所以末字读音两两不同；优先排除原地打转、没有常用出口以及总出口不足 30 条的音节。

### 画像的存取

浏览器 `localStorage` 本地缓存键（联网时同步至 Cloudflare D1 `users` / `games` 表）：

```
cyjl.pf.<账号>     画像（ok / bad / kn / sn / games / sum / best）
cyjl.rep.<账号>    每个音最近给过的 3 个回应
cyjl.rounds.<账号> 已完成局数
```

换账号时先把上一个人的画像强制落盘（并在联网且有数据时通过 `PUT /api/user` 同步上云），再载入新账号的，所以**甲的习惯不会漏到乙头上**。为了不每手都序列化整份 JSON，普通更新 800ms 内合并成一次写盘，一局结束（`pfFinish`）、切账号与页面隐藏时强制写。词库版本变化时，`kn` / `sn` / `rep` 里对不上的旧 id 会被丢弃。

## 数据来源与演进记录

- 成语：[pwxcoo/chinese-xinhua](https://github.com/pwxcoo/chinese-xinhua)，MIT，30,895 条；
- 汉字读音：同仓库 `word.json`（16,142 字），用于逐字核对拼音。

| 批次 | 处理 |
|---|---|
| 第一轮 | 人工校对 72 条：采纳 47、删除 25 |
| 第二轮 | 按字典修正 34 条 + 特读 6 处 |
| 第三轮 | 修正 ü 的编码（lǚ 曾错成 luv）与 j/q/x/y 后的 ü、5 条 yiě/yiè 笔误，音节 392 → 391 |
| 第四轮 | 提示默认关闭；回复加入抖动与跨局去重；学习模式改为按账号词汇画像选词 |
| 第五轮 | 常用度从「字频」换成「语料频次」：接入北大 CCL、五级分级表、THUOCL/SUBTLEX，合成 0–9 级 |
| 第六轮 | 统一测试共用玩家模型与 9 类人群学习曲线测试 |
| 第七轮 | 全库拼音体检与安全修复 **983 条**（含常用成语 114 条，修复「物美价廉」音节颠倒等错误，报告见 [pinyin_audit_report.md](report/pinyin_audit_report.md)），当前常用库（`level ≥ 3`）为 **7,250 条** |
| 第八轮 | 删除 `playerFit` 顺手度与加压策略，改为**全程零加压**；熟练度改为按真会词数平滑过渡 `k / (k + 300)`；新增眼熟词本 `sn`（上限 8）与收局复盘、`kn` 单音上限扩至 64、`commonOut` 个人未用词占比升至 65%；接入 Cloudflare D1 画像/单局明细存储与 `/admin` 独立查询页 |

## 部署

**Cloudflare Pages**（推荐，国内可访问）

- 线上地址：<https://cyjl-b8h.pages.dev>（查询页：`/admin`）
- 推送至 `main` 分支会触发 `.github/workflows/deploy.yml`，自动构建并运行全部 6 组 Node.js 测试；配置仓库 Secret `CLOUDFLARE_API_TOKEN` 后自动部署到 Cloudflare Pages
- 控制台手动配置：Build command 留空，Build output directory 填 `dist`，并按前文绑定 D1 变量 **`DB`**
- 注意：`*.workers.dev` 在大陆基本打不开，不要用 Workers 那条路

**GitHub Pages**（需公开仓库，纯静态无云端账号接口）

Settings → Pages → 分支 `main`、目录 `/dist`。

## 已知限制

- 账号**没有密码**：名字即身份，谁知道你的名字谁就能看到/修改数据。仅用于课程统计，不要当真实账号用；
- 只能输入词库内的成语（30,870 条覆盖大部分常用成语）；
- 严格同调模式下，391 × 4 = 1,564 个非轻声 `(音节, 声调)` 组合中有 **33.4%**（522 个）在词库里没有任何开头成语（若按含轻声 391 × 5 = 1,955 计则为 **46.6%**），这是 3 万条语料本身的稀疏性；
- 常用度是**抽样标定**出来的：CCL 抽样 855 条（词库实配 853 条，全查要下 14 GB），其余 **6,944 条**有分数的词条靠 THUOCL/SUBTLEX 回归预测，log 域中位误差约 1.43 倍；没进任何词频表的 **23,073 条**一律判 0 级，其中难免有个别其实不算生僻的；
- 五级分级表与 CCL 的档位并不严格单调，所以它只当软先验，严格命中 35.0%；
- 贪心 + 一步预判，没有多层搜索；
- 词汇画像、回复去重记录与单局明细均会同步至 Cloudflare D1（未部署 D1 时自动降级为仅本机 `localStorage` 缓存）；
- 离线学习曲线测试里的玩家是**模拟**的：词汇量按「常用库抽 n·ratio 条、冷门库抽剩下的」给定，学到新词的概率 `P_SEE=0.45`、`P_REVIEW=0.25` 为经验设定，不是实测的人类学习速率；
- 对抗模式通常十几步就结束：词库里存在 6 个没有任何成语开头的死胡同音节，电脑会主动引过去，这是规则内的正解；
- 释义、出处没有打包进去（会把文件撑到 2 MB 以上）。
