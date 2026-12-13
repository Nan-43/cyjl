# 成语接龙 · 单文件网页 + 云端账号

30 870 条成语，纯前端，**一个 HTML 文件，双击即玩**；账号只记录「玩了几局」，存在 Cloudflare D1。

```
dist/index.html      ← 成品，700 KB，无任何外部依赖
functions/api/user.js ← 账号接口（Pages Functions）
```

## 玩法

打开 `dist/index.html`（Chrome / Edge / Safari 都行，手机也能玩）。输入一个成语开局。

**账号**：首次进入自动分配 `游客-XXXX`，点右上「切换账号」可改成自己的名字。名字就是 ID，没有密码，换设备输同一个名字就能接上之前的局数。

顶部两个开关：

| 开关 | 作用 |
|---|---|
| **允许谐音（声调可不同）** | 打开：声母韵母相同即可（意 yì ← 一 yī）；关闭：必须同调，可接范围缩到约 1/5 |
| **学习模式 / 对抗模式** | 见下表 |

| 模式 | 电脑怎么下 | 提示长什么样 |
|---|---|---|
| **学习模式**（默认） | 目标是让链子接得下去：优先选出口宽、对手没有一杀、字面不生僻的成语 | 点输入框下方的「提示」，展开 **4 个候选**，末字读音两两不同，点一个直接接上 |
| **对抗模式** | 目标是把你封死：主动把链条引向"快枯竭"的音节 | 「提示」只给 3 个随机可用的成语，不排序、不推荐 |

底部三个按钮：**提示 / 认输 / 新一轮**。认输、以及接了几手后点新一轮，都会记为“完成一局”；一手没接就重开则不计数。

## 目录

```
data/idiom_clean.json   清洗后的 30 870 条，word + pinyin，唯一数据源（2.5 MB）
build/encode.py         切音节、算声调、分配编码、统计转移
build/build_web.py      压数据 + 拼装单文件
src/template.html       页面模板（数据以 __DATA__ 占位）
functions/api/user.js   账号接口：GET 查局数 / POST 累加一局
schema.sql              D1 建表语句
test/smoke.js           冒烟测试：加载、开局、非法输入
test/test_modes.js      模式测试：四选一、严格同调、对抗
test/test_account.js    账号测试：假云端，验证累加与断网回退
dist/index.html         最终产物，双击即玩
```

原始语料 `idiom.json`（10 MB，30 895 条）没有放进仓库，需要时：

```bash
curl -L -o data/idiom.json https://raw.githubusercontent.com/pwxcoo/chinese-xinhua/master/data/idiom.json
```

## 账号与云端记录

数据表只有一张：

```sql
CREATE TABLE IF NOT EXISTS users (
  name       TEXT PRIMARY KEY,
  rounds     INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
```

接口两个：

| 方法 | 路径 | 作用 |
|---|---|---|
| GET | `/api/user?name=小明` | 查该账号局数，没有就返回 0 |
| POST | `/api/user` `{name}` | 局数 +1，返回最新值 |

**部署时的三步配置**（Cloudflare 控制台）：

1. **D1** → Create database → 名字随便（如 `cyjl`）→ 建好后进 Console，把 `schema.sql` 整段粘进去执行；
2. **Pages 项目** → Settings → Functions → **D1 database bindings** → 变量名填 **`DB`**，选刚建的库；
3. 回到 Deployments 点 **Retry deployment**（绑定变更需要重新部署才生效）。

没配 D1 也能玩：前端会显示「仅本机记录」，局数存在浏览器 `localStorage` 里。

## 重新构建

```bash
python build/encode.py        # 重新编码 + 统计，生成 out/
python build/build_web.py     # 生成 dist/index.html
node test/smoke.js            # 冒烟测试
node test/test_modes.js       # 模式测试
node test/test_account.js     # 账号测试
```

只要 `data/idiom_clean.json` 在，两步就能从零复现 `dist/index.html`；`out/` 是中间产物，已加入 `.gitignore`。

## 编码方案

每个成语的首字、末字都编码成一个坐标：

```
音节编号 = 去声调后的音节在音节表（392 个）里的序号
声调     = 1 阴平 / 2 阳平 / 3 上声 / 4 去声 / 5 轻声
code     = 音节编号 × 8 + 声调        # 12 bit，0 ~ 3135
```

例：`一心一意` 首字 (yi,1)=2929，末字 (yi,4)=2932。

接龙按**音节**匹配（谐音即可），声调只用来标注和加分——两套键同时保留，既不会漏接，也不会丢掉声调信息。

## 电脑怎么选词

**学习模式**

```
score = 2.0 · 自己出口宽
      + 1.2 · 对手杀不了我
      + 0.5 · 自然度 P(尾|首)
      + 1.5 · 常用度（按字频估算）
      + 0.15 · 同调
      − 1.0 · 尾音与当前首音相同（原地打转）
      − 0.45 · 最近接过这个音
      − 0.35·ln(1+该音已用次数)
```

**对抗模式**

```
score = 0.9 · 自己还有退路
      + 1.9 · 对手杀不了我
      + 8   · 直接把对手的音接死
      + 常用度 / 自然度（防止出太生僻的招）
```

所有分量都归一到 0~1 再加权。学习模式的 4 个候选按**尾音分组**，每组只出一个，所以末字读音一定两两不同，平均出口都在 300 条以上。

## 数据来源

- 成语：[pwxcoo/chinese-xinhua](https://github.com/pwxcoo/chinese-xinhua)，MIT，30 895 条；
- 汉字读音：同仓库 `word.json`（16 142 字），用于逐字核对拼音。

清洗记录：

| 批次 | 处理 |
|---|---|
| 第一轮 | 人工校对 72 条：采纳 47、删除 25 |
| 第二轮 | 按字典修正 34 条 + 特读 6 处 |
| 结果 | 30 870 条全部通过逐字校验，音节从 413 收敛到 392 |

## 部署

**Cloudflare Pages**（推荐，国内可访问）

- 连接仓库，Build command 留空，Build output directory 填 `dist`
- 域名形如 `https://cyjl.pages.dev`
- 注意：`*.workers.dev` 在大陆基本打不开，不要用 Workers 那条路

**GitHub Pages**（需公开仓库）

Settings → Pages → 分支 `main`、目录 `/dist`。

## 已知限制

- 账号**没有密码**：名字即身份，谁知道你的名字谁就能看到/增加局数。仅用于课程统计，不要当真实账号用；
- 只能输入词库内的成语（3 万条覆盖大部分常用成语）；
- 贪心 + 一步预判，没有多层搜索；
- 对抗模式通常十几步就结束：词库里存在"没有任何成语以它开头"的音节，电脑会主动引过去，这是规则内的正解；
- 释义、出处没有打包进去（会把文件撑到 2 MB 以上）。
