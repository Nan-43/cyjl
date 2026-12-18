# 成语接龙 · 独立自动接龙测试程序

这是一个**完全独立于网页本身**的自动化测试程序（不修改网页源码）。它会读取你自行导入的成语词库，实时读取网页上机器人给出的成语末尾读音，在所有未使用且符合要求（音节、是否允许谐音/严格同调）的成语中**随机挑选一个**并快速填入提交。

- **纯反应耗时**：控制在 **0.5 秒以内**（通常仅 20–80 ms），基于 `MutationObserver` DOM 监听 + 单次状态快照实现。
- **可控作答间隔**：支持单独设置每次提交前的作答间隔（如 `0` 秒极速模式、`0.5` 秒固定间隔，或 `--interval 0.3 --interval-max 1.0` 区间随机间隔）。

---

## 一、环境准备

需要 Python 3.9+ 与 `playwright`（以及系统已安装的 Chrome / Edge，或执行一次 `playwright install chromium`）：

```bash
pip install -r tools/requirements.txt
# 若本机没有安装 Chrome 或 Edge，再补跑一次：
playwright install chromium
```

---

## 二、图形界面（GUI）用法

```bash
python3 tools/auto_player_gui.py
# 或者：
python3 tools/auto_player.py --gui
```

在界面中可以：
1. 点击 **导入文件 (.txt/.csv/.json)** 选择自己的词库文件，或直接粘贴到词库文本框；也可以点击 **加载示例词库(600词)** 立即体验（500 条常用 + 100 条生僻）。
2. 设置网页地址（默认 `https://cyjl-b8h.pages.dev/`，也可选择本地 `dist/index.html`）、测试账号名、模式、是否严格同调、作答间隔（秒）与连续局数。
3. 点击 **开始自动接龙**，程序会自动在浏览器里完成开局、读题、随机选词与作答，并在下方实时统计每一步的反应时间。

---

## 三、命令行（CLI）用法

### 1. 极速测试（0 秒附加间隔，反应 < 0.5s，连打 3 局）

```bash
python3 tools/auto_player.py \
  --vocab tools/sample_vocab.txt \
  --url https://cyjl-b8h.pages.dev/ \
  --account 自动测试员 \
  --rounds 3 \
  --interval 0
```

### 2. 自定义作答间隔（例如每次等待 0.8 秒后再填词提交）

```bash
python3 tools/auto_player.py \
  --vocab tools/sample_vocab.txt \
  --interval 0.8 \
  --rounds 5
```

也支持随机间隔（例如每次在 `0.3s ~ 1.2s` 之间随机等待）：

```bash
python3 tools/auto_player.py --vocab tools/sample_vocab.txt --interval 0.3 --interval-max 1.2 --rounds 5
```

### 3. 连接你当前已经打开的 Chrome 窗口（CDP 模式）

先以调试端口启动 Chrome（或使用已有调试窗口），随后让程序直接接管当前网页：

```bash
google-chrome --remote-debugging-port=9222
# 再运行自动接龙：
python3 tools/auto_player.py --vocab tools/sample_vocab.txt --cdp http://127.0.0.1:9222 --rounds 3
```

### 4. 生成自己的测试词库

```bash
python3 tools/auto_player.py --gen-vocab my_vocab.txt --common 500 --rare 100
```

---

## 四、支持的词库文件格式

1. **纯文本 `.txt`**：
   - 每行一个成语（也支持逗号、空格分隔；`#` 开头为注释）；
   - 如词库里有极冷门或自造双音词，可显式附带拼音，例如：`一心一意,yī xīn yī yì` 或 `一心一意 yi1 yi4`。
2. **表格 `.csv`**：自动识别 `word` / `idiom` / `成语` 列及可选的 `pinyin` / `first_syl`+`first_tone` 列（兼容 `out/idioms_coded.csv`）。
3. **JSON `.json`**：兼容 `["成语1", ...]`、`[{"word": "...", "pinyin": "..."}]`、`data/idioms.json` 格式以及 `/admin` 页面「导出 JSON」得到的 `known_idioms` 列表。

> 提示：只要导入的是网页词库内的标准成语，即使只写纯汉字、不提供拼音，程序在打开网页时也会自动从网页内嵌词典解析出多音字读音。

---

## 五、反应时间与作答间隔的区别

- **反应时间 (`react_ms`)**：从网页 DOM 渲染出电脑的回答开始计时，经过读取 DOM、词库筛选与随机抽词、填入输入框并点击「接」为止（**主动休眠的作答间隔不计入反应耗时**），通常在 **20–80 ms**，确保严格满足 `< 0.5 秒` 的要求。
- **作答间隔 (`--interval`)**：选词后额外等待的时间；设为 `0` 时即以极限速度连答。
