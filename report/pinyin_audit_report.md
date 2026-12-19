# 成语词库全量拼音体检与修复报告

- 词库总数：**30,870 条**（`data/idioms.json`）
- 本次修复总数：**983 条**（其中常用成语 `level >= 3`：**114 条**）
- 源词疑似错别字跳过（保留本字读音）：**8 条**
- 按问题类型：
  - 音节前后颠倒（`A_swapped`）：**9 条**
  - 非法音节或读音完全不符（`B_mismatch`）：**565 条**
  - 漏标声调（`C_missing_tone`）：**80 条**
  - 声调错误（`D_bad_tone`）：**329 条**
- 按出错位置：涉及首字 **219 条**、涉及尾字 **305 条**、涉及首或尾 **474 条**、仅词中 **509 条**

## 一、典型修复案例（含用户发现的「物美价廉」）

| 成语 | 常用等级 | 问题类型 | 原错误拼音 | 修复后拼音 |
| :--- | :---: | :--- | :--- | :--- |
| 物美价廉 | 8 | 音节前后颠倒 | `jià lián wù měi` | `wù měi jià lián` |
| 各有所长 | 7 | 非法音节/读音错误 | `gè yǒu suǒ chéng` | `gè yǒu suǒ cháng` |
| 官运亨通 | 6 | 非法音节/读音错误 | `guān yùn hēng gōng` | `guān yùn hēng tōng` |
| 以德报德 | 5 | 非法音节/读音错误 | `yǐ dé bào yu` | `yǐ dé bào dé` |
| 味同嚼蜡 | 6 | 非法音节/读音错误 | `wèi tóng jiáo cù` | `wèi tóng jiáo là` |
| 贩夫走卒 | 6 | 非法音节/读音错误 | `fàn fū zǒu fú` | `fàn fū zǒu zú` |
| 不越雷池 | 5 | 非法音节/读音错误 | `bù yuè léi shi` | `bù yuè léi chí` |
| 内圣外王 | 5 | 非法音节/读音错误 | `nèi shèng wài zhǔ` | `nèi shèng wài wáng` |
| 积土成山 | 5 | 非法音节/读音错误 | `jī shuǐ wéi shān` | `jī tǔ chéng shān` |
| 苍白无力 | 6 | 非法音节/读音错误 | `āng bái búi lì` | `cāng bái wú lì` |
| 惊心动魄 | 9 | 非法音节/读音错误 | `jīng xīng dòng pò` | `jīng xīn dòng pò` |
| 叶落归根 | 6 | 非法音节/读音错误 | `yè luò huī gēn` | `yè luò guī gēn` |
| 层见错出 | 0 | 音节前后颠倒 | `céng chū cuò jiàn` | `céng jiàn cuò chū` |
| 情急智生 | 0 | 音节前后颠倒 | `qíng jí shēng zhì` | `qíng jí zhì shēng` |
| 周游列国 | 6 | 非法音节/读音错误 | `zhōu yuó liè guó` | `zhōu yóu liè guó` |
| 虚晃一枪 | 6 | 非法音节/读音错误 | `xiù huàng yī qiāng` | `xū huàng yī qiāng` |

## 二、全部常用成语（`level >= 3`）修复清单

| 成语 | 等级 | 类型 | 原拼音 | 新拼音 |
| :--- | :---: | :--- | :--- | :--- |
| 挨家挨户 | 9 | 非法音节/读音错误 | `āi ji āi hù` | `āi jiā āi hù` |
| 罢黜百家 | 5 | 声调错误 | `bā chù bǎi jiā` | `bà chù bǎi jiā` |
| 百花争妍 | 5 | 声调错误 | `bǎi huā zhēng yàn` | `bǎi huā zhēng yán` |
| 半丝半缕 | 5 | 声调错误 | `bàn sī bàn lǜ` | `bàn sī bàn lǚ` |
| 便宜行事 | 5 | 声调错误 | `biàn yì xíng shì` | `biàn yí xíng shì` |
| 不紧不慢 | 7 | 声调错误 | `bù jīn bù màn` | `bù jǐn bù màn` |
| 不破不立 | 6 | 非法音节/读音错误 | `bù può bù lì` | `bù pò bù lì` |
| 不贪为宝 | 3 | 非法音节/读音错误 | `bù tān wé bǎo` | `bù tān wéi bǎo` |
| 不徇私情 | 6 | 声调错误 | `bù xún sī qíng` | `bù xùn sī qíng` |
| 不越雷池 | 5 | 非法音节/读音错误 | `bù yuè léi shi` | `bù yuè léi chí` |
| 财大气粗 | 7 | 声调错误 | `cái dà qì cù` | `cái dà qì cū` |
| 苍白无力 | 6 | 非法音节/读音错误 | `āng bái búi lì` | `cāng bái wú lì` |
| 草船借箭 | 5 | 声调错误 | `cǎo chuǎn jiè jiàn` | `cǎo chuán jiè jiàn` |
| 长生不死 | 4 | 声调错误 | `cháng shēng bū sǐ` | `cháng shēng bù sǐ` |
| 尺寸之功 | 4 | 非法音节/读音错误 | `chǐ cù zhī gōng` | `chǐ cùn zhī gōng` |
| 愁眉不展 | 7 | 声调错误 | `chóu méi bù zhān` | `chóu méi bù zhǎn` |
| 春秋笔法 | 5 | 声调错误 | `chūn qiū bǐ fá` | `chūn qiū bǐ fǎ` |
| 纯属骗局 | 4 | 声调错误 | `chún shú piàn jú` | `chún shǔ piàn jú` |
| 打肿脸充胖子 | 6 | 声调错误 | `dǎ zhǒng liǎn chōng pàng zī` | `dǎ zhǒng liǎn chōng pàng zi` |
| 大步流星 | 6 | 声调错误 | `dǎ bù liú xīng` | `dà bù liú xīng` |
| 大雨滂沱 | 6 | 声调错误 | `dà yǔ páng tuó` | `dà yǔ pāng tuó` |
| 单枪匹马 | 8 | 声调错误 | `dān qiāng pí mǎ` | `dān qiāng pǐ mǎ` |
| 地动山摇 | 5 | 非法音节/读音错误 | `dì dòng shēn yáo` | `dì dòng shān yáo` |
| 帝王将相 | 5 | 非法音节/读音错误 | `dì wáng jiòn xiàng` | `dì wáng jiàng xiàng` |
| 杜鹃啼血 | 4 | 声调错误 | `dù juān tí xuě` | `dù juān tí xuè` |
| 扼腕叹息 | 7 | 声调错误 | `è wǎn tàn xī` | `è wàn tàn xī` |
| 耳濡目染 | 8 | 声调错误 | `ěr rǔ mù rǎn` | `ěr rú mù rǎn` |
| 耳顺之年 | 5 | 声调错误 | `ér shùn zhī nián` | `ěr shùn zhī nián` |
| 贩夫走卒 | 6 | 非法音节/读音错误 | `fàn fū zǒu fú` | `fàn fū zǒu zú` |
| 放长线钓大鱼 | 6 | 声调错误 | `fáng cháng xiàn diào dà yú` | `fàng cháng xiàn diào dà yú` |
| 风行一时 | 6 | 声调错误 | `fēng xíng yī shī` | `fēng xíng yī shí` |
| 风云变幻 | 8 | 非法音节/读音错误 | `fēng yún bià huàn` | `fēng yún biàn huàn` |
| 风姿绰约 | 6 | 声调错误 | `fēng zī chuō yué` | `fēng zī chuò yuē` |
| 负债累累 | 8 | 漏标声调 | `fù zhai lèi lèi` | `fù zhài lèi lèi` |
| 赶鸭子上架 | 6 | 声调错误 | `gǎn yā zī shàng jià` | `gǎn yā zi shàng jià` |
| 钢筋铁骨 | 6 | 非法音节/读音错误 | `gāng jīng tiě gǔ` | `gāng jīn tiě gǔ` |
| 各有所长 | 7 | 非法音节/读音错误 | `gè yǒu suǒ chéng` | `gè yǒu suǒ cháng` |
| 官运亨通 | 6 | 非法音节/读音错误 | `guān yùn hēng gōng` | `guān yùn hēng tōng` |
| 怀才不遇 | 6 | 声调错误 | `huái cái bū yù` | `huái cái bù yù` |
| 欢呼雀跃 | 6 | 声调错误 | `huān hū qué yué` | `huān hū què yuè` |
| 积土成山 | 5 | 非法音节/读音错误 | `jī shuǐ wéi shān` | `jī tǔ chéng shān` |
| 简明扼要 | 7 | 声调错误 | `jiǎn míng é yào` | `jiǎn míng è yào` |
| 进德修业 | 3 | 声调错误 | `jìn dè xiū yè` | `jìn dé xiū yè` |
| 进退两难 | 8 | 声调错误 | `jǐn tuì liǎng nán` | `jìn tuì liǎng nán` |
| 惊心动魄 | 9 | 非法音节/读音错误 | `jīng xīng dòng pò` | `jīng xīn dòng pò` |
| 开怀畅饮 | 6 | 非法音节/读音错误 | `kāi huán chàng yǐn` | `kāi huái chàng yǐn` |
| 快刀斩乱麻 | 6 | 非法音节/读音错误 | `kuài dāo jiǎn luàn má` | `kuài dāo zhǎn luàn má` |
| 锒铛入狱 | 8 | 非法音节/读音错误 | `láng kāng rù yù` | `láng dāng rù yù` |
| 唠唠叨叨 | 6 | 声调错误 | `lāo lāo dāo dāo` | `láo láo dāo dāo` |
| 梨花带雨 | 5 | 非法音节/读音错误 | `lí hu ài yǔ` | `lí huā dài yǔ` |
| 令人捧腹 | 6 | 声调错误 | `lìng rén pěng fǔ` | `lìng rén pěng fù` |
| 屡教不改 | 7 | 非法音节/读音错误 | `lǚ jiàn bù gǎi` | `lǚ jiào bù gǎi` |
| 屡战屡败 | 6 | 声调错误 | `lǚ zhàn lǜ bài` | `lǚ zhàn lǚ bài` |
| 冒天下之大不韪 | 6 | 声调错误 | `mào tiān xià zhī dà bù wéi` | `mào tiān xià zhī dà bù wěi` |
| 内圣外王 | 5 | 非法音节/读音错误 | `nèi shèng wài zhǔ` | `nèi shèng wài wáng` |
| 念念有词 | 7 | 声调错误 | `niàn niàn yǒu cǐ` | `niàn niàn yǒu cí` |
| 宁缺毋滥 | 6 | 声调错误 | `nìng quē wù làn` | `nìng quē wú làn` |
| 滂沱大雨 | 6 | 声调错误 | `páng tuó dà yǔ` | `pāng tuó dà yǔ` |
| 跑了和尚跑不了庙 | 3 | 非法音节/读音错误 | `pǎo le hé shàng pǎo bù le miào` | `pǎo le hé shàng pǎo bù liǎo miào` |
| 偏听偏信 | 6 | 非法音节/读音错误 | `piān tīng piāng xìn` | `piān tīng piān xìn` |
| 胼手胝足 | 5 | 非法音节/读音错误 | `pián shǒ zhī zú` | `pián shǒu zhī zú` |
| 泣不成声 | 8 | 声调错误 | `qǐ bù chéng shēng` | `qì bù chéng shēng` |
| 千姿万态 | 3 | 漏标声调 | `qiān zī wàn tai` | `qiān zī wàn tài` |
| 敲竹杠 | 5 | 声调错误 | `qiāo zhū gàng` | `qiāo zhú gàng` |
| 请君入瓮 | 6 | 非法音节/读音错误 | `qǐng jūng rù wèng` | `qǐng jūn rù wèng` |
| 曲里拐弯 | 5 | 非法音节/读音错误 | `qū lǐ guǎn wān` | `qū lǐ guǎi wān` |
| 取而代之 | 9 | 非法音节/读音错误 | `qǔ é dài zhī` | `qǔ ér dài zhī` |
| 缺吃少穿 | 5 | 非法音节/读音错误 | `quē chī xhǎo chuān` | `quē chī shǎo chuān` |
| 人才难得 | 5 | 非法音节/读音错误 | `rén cái cái dé` | `rén cái nán dé` |
| 人情世态 | 4 | 漏标声调 | `rén qíng shì tai` | `rén qíng shì tài` |
| 如之奈何 | 3 | 漏标声调 | `rú zhī nai hé` | `rú zhī nài hé` |
| 若即若离 | 6 | 声调错误 | `ruò jì ruò lí` | `ruò jí ruò lí` |
| 生杀予夺 | 6 | 声调错误 | `shēng shā yù duó` | `shēng shā yǔ duó` |
| 狮子大开口 | 6 | 声调错误 | `shī zī dà kāi kǒu` | `shī zi dà kāi kǒu` |
| 世态人情 | 4 | 漏标声调 | `shì tai rén qíng` | `shì tài rén qíng` |
| 受制于人 | 7 | 声调错误 | `shòu zhì yù rén` | `shòu zhì yú rén` |
| 瘦骨嶙峋 | 7 | 非法音节/读音错误 | `shòu gǔ lí xún` | `shòu gǔ lín xún` |
| 书声琅琅 | 6 | 声调错误 | `shū shēng lǎng lǎng` | `shū shēng láng láng` |
| 岁寒三友 | 6 | 非法音节/读音错误 | `suì hán sā yǒu` | `suì hán sān yǒu` |
| 岁月不居 | 4 | 声调错误 | `suì yuè bù jú` | `suì yuè bù jū` |
| 添砖加瓦 | 7 | 非法音节/读音错误 | `tiān zhuān jiē wǎ` | `tiān zhuān jiā wǎ` |
| 同室操戈 | 6 | 非法音节/读音错误 | `tóng shì sāo gē` | `tóng shì cāo gē` |
| 汪洋恣肆 | 5 | 声调错误 | `wāng yáng zī sì` | `wāng yáng zì sì` |
| 味同嚼蜡 | 6 | 非法音节/读音错误 | `wèi tóng jiáo cù` | `wèi tóng jiáo là` |
| 畏首畏尾 | 7 | 非法音节/读音错误 | `wèi shǒ wèi wěi` | `wèi shǒu wèi wěi` |
| 稳操胜券 | 7 | 声调错误 | `wén cāo shèng quàn` | `wěn cāo shèng quàn` |
| 无病呻吟 | 6 | 声调错误 | `wú bìng shēn yīn` | `wú bìng shēn yín` |
| 无可比拟 | 7 | 声调错误 | `wú kě bǐ nì` | `wú kě bǐ nǐ` |
| 物竞天择 | 6 | 非法音节/读音错误 | `wù jìn tiān zé` | `wù jìng tiān zé` |
| 物美价廉 | 8 | 音节前后颠倒 | `jià lián wù měi` | `wù měi jià lián` |
| 习焉不察 | 5 | 声调错误 | `xī yān bù chá` | `xí yān bù chá` |
| 喜怒不形于色 | 5 | 声调错误 | `xǐ nù bù xìng yú sè` | `xǐ nù bù xíng yú sè` |
| 心无挂碍 | 4 | 非法音节/读音错误 | `xīn wú guài ài` | `xīn wú guà ài` |
| 虚晃一枪 | 6 | 非法音节/读音错误 | `xiù huàng yī qiāng` | `xū huàng yī qiāng` |
| 咬紧牙关 | 7 | 声调错误 | `yǎo jīn yá guān` | `yǎo jǐn yá guān` |
| 叶落归根 | 6 | 非法音节/读音错误 | `yè luò huī gēn` | `yè luò guī gēn` |
| 一板一眼 | 7 | 非法音节/读音错误 | `yī bǎn yīn yǎn` | `yī bǎn yī yǎn` |
| 一览无遗 | 7 | 非法音节/读音错误 | `yī lǎi wú yí` | `yī lǎn wú yí` |
| 一览无余 | 8 | 非法音节/读音错误 | `yī lǎi wú yú` | `yī lǎn wú yú` |
| 一丘之貉 | 5 | 声调错误 | `yī qiū zhī hè` | `yī qiū zhī hé` |
| 一五一十 | 7 | 声调错误 | `yī wú yī shí` | `yī wǔ yī shí` |
| 以德报德 | 5 | 非法音节/读音错误 | `yǐ dé bào yu` | `yǐ dé bào dé` |
| 以身许国 | 5 | 非法音节/读音错误 | `yǐ shēng xǔ guó` | `yǐ shēn xǔ guó` |
| 以身殉国 | 5 | 非法音节/读音错误 | `yǐ shēng xùn guó` | `yǐ shēn xùn guó` |
| 英雄辈出 | 6 | 非法音节/读音错误 | `yīng xóng bèi chū` | `yīng xióng bèi chū` |
| 游必有方 | 4 | 声调错误 | `yōu bì yǒu fāng` | `yóu bì yǒu fāng` |
| 有的放矢 | 8 | 声调错误 | `yǒu dǐ fàng shǐ` | `yǒu dì fàng shǐ` |
| 有隙可乘 | 3 | 声调错误 | `yǒu xì kě chèng` | `yǒu xì kě chéng` |
| 语不惊人 | 5 | 声调错误 | `yǔ bù jīng rèn` | `yǔ bù jīng rén` |
| 约定俗成 | 7 | 声调错误 | `yuè dìng sú chéng` | `yuē dìng sú chéng` |
| 约法三章 | 7 | 声调错误 | `yuè fǎ sān zhāng` | `yuē fǎ sān zhāng` |
| 葬身鱼腹 | 5 | 声调错误 | `zàng shēn yū fù` | `zàng shēn yú fù` |
| 周游列国 | 6 | 非法音节/读音错误 | `zhōu yuó liè guó` | `zhōu yóu liè guó` |
| 自我吹嘘 | 4 | 声调错误 | `zì wǒ chuí xū` | `zì wǒ chuī xū` |

## 三、多音字与轻声保护校验

以下古音/多音字/口语轻声读音经 `pypinyin(heteronym=True)` 与保护表确认，均**保持原样未误伤**：

- **博闻强识**：`bó wén qiáng zhì`
- **箪食壶浆**：`dān sì hú jiāng`
- **丢三落四**：`diū sān là sì`
- **丢卒保车**：`diū zú bǎo jū`
- **儿女亲家**：`ér nǚ qìng jiā`
- **浑身解数**：`hún shēn xiè shù`
- **虚与委蛇**：`xū yǔ wēi yí`
- **一针见血**：`yī zhēn jiàn xiě`
- **乐山乐水**：`yào shān yào shuǐ`
- **狐狸尾巴**：`hú li wěi ba`
- **大人先生**：`dà rén xiān sheng`
- **八面张罗**：`bā miàn zhāng luo`

## 四、源词疑似错别字提示（未改词面与拼音）

以下词条的汉字本身疑为源词库笔误（如将「己」误作「已」），原拼音对应的是正确本字，因此保持原样未强改，仅作记录提示：

| 序号 | 词条 | 等级 | 原拼音 | 说明 |
| ---: | :--- | :---: | :--- | :--- |
| 116 | 安分守已 | 0 | `ān fěn shǒu jǐ` | 源词疑为错别字（保护本字读音） |
| 1211 | 闭合思过 | 0 | `bì gé sī guò` | 源词疑为错别字（保护本字读音） |
| 1212 | 闭合自责 | 0 | `bì gé zì zé` | 源词疑为错别字（保护本字读音） |
| 7756 | 膏梁纨裦 | 0 | `gāo liáng wán kù` | 源词疑为错别字（保护本字读音） |
| 7760 | 膏粱纨裦 | 0 | `gāo liáng wán kù` | 源词疑为错别字（保护本字读音） |
| 9594 | 花枝招飍 | 0 | `huā zhī zhāo zhǎn` | 源词疑为错别字（保护本字读音） |
| 9659 | 画龙点晴 | 0 | `huà lóng diǎn jīng` | 源词疑为错别字（保护本字读音） |
| 25467 | 严于律已 | 3 | `yán yú lǜ jǐ` | 源词疑为错别字（保护本字读音） |

## 五、全部修复明细（涉及首/尾字）

| 序号 | 成语 | 等级 | 类型 | 原拼音 | 新拼音 |
| ---: | :--- | :---: | :--- | :--- | :--- |
| 176 | 安于一隅 | 0 | D_bad_tone | `ān yù yī yù` | `ān yú yī yú` |
| 353 | 抜格不入 | 0 | B_mismatch | `hàn gé bù rù` | `bá gé bù rù` |
| 416 | 罢黜百家 | 5 | D_bad_tone | `bā chù bǎi jiā` | `bà chù bǎi jiā` |
| 575 | 百花争妍 | 5 | D_bad_tone | `bǎi huā zhēng yàn` | `bǎi huā zhēng yán` |
| 654 | 百万买宅，千万买邻 | 0 | B_mismatch | `bǎ wàn mǎi zhái，qiān wàn mǎi lín` | `bǎi wàn mǎi zhái，qiān wàn mǎi lín` |
| 702 | 摆袖却金 | 0 | D_bad_tone | `bài xiù què jīn` | `bǎi xiù què jīn` |
| 767 | 半筹莫展 | 0 | B_mismatch | `bàn chóu mò chǎn` | `bàn chóu mò zhǎn` |
| 790 | 半丝半缕 | 5 | D_bad_tone | `bàn sī bàn lǜ` | `bàn sī bàn lǚ` |
| 840 | 褒贬与夺 | 0 | D_bad_tone | `bǎo biǎn yǔ duó` | `bāo biǎn yǔ duó` |
| 993 | 北鄙之声 | 0 | D_bad_tone | `bēi bǐ zhī shēng` | `běi bǐ zhī shēng` |
| 994 | 北鄙之音 | 0 | D_bad_tone | `bēi bǐ zhī yīn` | `běi bǐ zhī yīn` |
| 995 | 北辰星拱 | 0 | D_bad_tone | `bēi chén xīng gǒng` | `běi chén xīng gǒng` |
| 996 | 北窗高卧 | 0 | D_bad_tone | `bēi chuāng gāo wò` | `běi chuāng gāo wò` |
| 1159 | 秕言谬说 | 0 | D_bad_tone | `bǐ yán miù shuò` | `bǐ yán miù shuō` |
| 1225 | 闭门合辙 | 0 | B_mismatch | `bì kǒu hé shé` | `bì mén hé zhé` |
| 1233 | 闭门扫迹 | 0 | B_mismatch | `bì kǒu sǎo guǐ` | `bì mén sǎo jì` |
| 1250 | 敝盖不弃 | 0 | D_bad_tone | `bǐ gài bù qì` | `bì gài bù qì` |
| 1254 | 敝帷不弃 | 0 | D_bad_tone | `bǐ wéi bù qì` | `bì wéi bù qì` |
| 1270 | 弊帚自珍 | 0 | D_bad_tone | `bì zhǒu zì zhén` | `bì zhǒu zì zhēn` |
| 1294 | 避阱入坑 | 0 | D_bad_tone | `bì jǐng rù kéng` | `bì jǐng rù kēng` |
| 1351 | 便宜从事 | 0 | B_mismatch | `bián yú cóng shì` | `biàn yí cóng shì` |
| 1352 | 便宜施行 | 0 | B_mismatch | `bián yú shī xíng` | `biàn yí shī xíng` |
| 1384 | 变贪厉薄 | 0 | D_bad_tone | `biǎn tān lì bó` | `biàn tān lì bó` |
| 1398 | 辩口利舌 | 0 | B_mismatch | `biàn kǒu lì cí` | `biàn kǒu lì shé` |
| 1410 | 飙发电举 | 0 | D_bad_tone | `biāo fā diàn jù` | `biāo fā diàn jǔ` |
| 1511 | 冰天雪窑 | 0 | B_mismatch | `bīng tiān xuě jiào` | `bīng tiān xuě yáo` |
| 1580 | 炳炳焤焤 | 0 | B_mismatch | `bǐng bǐng lǎng lǎng` | `bǐng bǐng fǔ fǔ` |
| 1610 | 病入骨雜 | 0 | B_mismatch | `bìng rù gǔ suǐ` | `bìng rù gǔ zá` |
| 1657 | 伯乐一顾 | 0 | D_bad_tone | `bō lè yī gù` | `bó lè yī gù` |
| 1692 | 博弈犹贤 | 0 | D_bad_tone | `bō yì yóu xián` | `bó yì yóu xián` |
| 1708 | 擘两分星 | 0 | D_bad_tone | `bó liǎng fēn xīng` | `bò liǎng fēn xīng` |
| 1813 | 不分青白 | 0 | B_mismatch | `bù fēn qīng béi` | `bù fēn qīng bái` |
| 1970 | 不可胜举 | 0 | D_bad_tone | `bù kě shèng jù` | `bù kě shèng jǔ` |
| 2012 | 不露锋铓 | 0 | B_mismatch | `bù lù fēng huì` | `bù lù fēng máng` |
| 2137 | 不随以止 | 0 | B_mismatch | `bu shui yi zi` | `bù suí yǐ zhǐ` |
| 2233 | 不越雷池 | 5 | B_mismatch | `bù yuè léi shi` | `bù yuè léi chí` |
| 2351 | 才薄智浅 | 0 | D_bad_tone | `cāi bó zhì qiǎn` | `cái bó zhì qiǎn` |
| 2409 | 财大气粗 | 7 | D_bad_tone | `cái dà qì cù` | `cái dà qì cū` |
| 2451 | 骖风驷霞 | 0 | B_mismatch | `cēn fēng sì xiá` | `cān fēng sì xiá` |
| 2457 | 餐风宿草 | 0 | B_mismatch | `cān fēng sù xuě` | `cān fēng sù cǎo` |
| 2532 | 苍白无力 | 6 | B_mismatch | `āng bái búi lì` | `cāng bái wú lì` |
| 2543 | 苍蝇见血 | 0 | D_bad_tone | `cāng yíng jiàn xuě` | `cāng yíng jiàn xuè` |
| 2603 | 草藄禽猘 | 0 | B_mismatch | `cǎo tì qín xiǎn` | `cǎo qí qín zhì` |
| 2625 | 层见错出 | 0 | A_swapped | `céng chū cuò jiàn` | `céng jiàn cuò chū` |
| 2626 | 层见迭出 | 0 | A_swapped | `céng chū dié jiàn` | `céng jiàn dié chū` |
| 2718 | 昌亭旅食 | 0 | D_bad_tone | `cháng tíng lǚ shí` | `chāng tíng lǚ shí` |
| 2719 | 昌亭之客 | 0 | D_bad_tone | `cháng tíng zhī kè` | `chāng tíng zhī kè` |
| 2798 | 苌弘碧血 | 0 | D_bad_tone | `cháng hóng bì xuě` | `cháng hóng bì xuè` |
| 2876 | 朝成暮徧 | 0 | B_mismatch | `cháo chéng mù shí` | `cháo chéng mù biàn` |
| 2927 | 朝种暮获 | 0 | B_mismatch | `zhāo zhǒng mù hù` | `zhāo zhǒng mù huò` |
| 2933 | 潮鸣电挚 | 0 | B_mismatch | `cháo míng diàn chè` | `cháo míng diàn zhì` |
| 2985 | 沉疴宿疾 | 0 | D_bad_tone | `chén kē sù jì` | `chén kē sù jí` |
| 3120 | 成一家言 | 0 | B_mismatch | `chěng yī jiān yán` | `chéng yī jiā yán` |
| 3395 | 遫俗绝物 | 0 | B_mismatch | `chuò sú jué wù` | `chì sú jué wù` |
| 3463 | 愁红惨绿 | 0 | C_missing_tone | `chóu hóng cǎn lü` | `chóu hóng cǎn lǜ` |
| 3465 | 愁眉不展 | 7 | D_bad_tone | `chóu méi bù zhān` | `chóu méi bù zhǎn` |
| 3684 | 鄐诜丹桂 | 0 | B_mismatch | `xì shēn dān guì` | `chù shēn dān guì` |
| 3685 | 鄐诜高第 | 0 | B_mismatch | `xì shēn gāo dì` | `chù shēn gāo dì` |
| 3821 | 吹竹弹丝 | 0 | D_bad_tone | `chuí zhú dàn sī` | `chuī zhú dàn sī` |
| 3892 | 春秋笔法 | 5 | D_bad_tone | `chūn qiū bǐ fá` | `chūn qiū bǐ fǎ` |
| 3955 | 歠菽饮水 | 0 | B_mismatch | `pá shū yǐn shuǐ` | `chuò shū yǐn shuǐ` |
| 4048 | 从俗就简 | 0 | B_mismatch | `cóng sú jiù jiǎ` | `cóng sú jiù jiǎn` |
| 4220 | 沓来踵至 | 0 | D_bad_tone | `tǎ lái zhǒng zhì` | `tà lái zhǒng zhì` |
| 4268 | 打肿脸充胖子 | 6 | D_bad_tone | `dǎ zhǒng liǎn chōng pàng zī` | `dǎ zhǒng liǎn chōng pàng zi` |
| 4275 | 大步流星 | 6 | D_bad_tone | `dǎ bù liú xīng` | `dà bù liú xīng` |
| 4418 | 大喜若狂 | 0 | D_bad_tone | `dā xǐ ruò kuáng` | `dà xǐ ruò kuáng` |
| 4602 | 旦夕之危 | 0 | D_bad_tone | `dàn xī zhī wěi` | `dàn xī zhī wēi` |
| 4671 | 当务始终 | 0 | C_missing_tone | `dang wu shi zhong` | `dāng wù shǐ zhōng` |
| 4717 | 导以取保 | 0 | C_missing_tone | `dao yi qu bao` | `dǎo yǐ qǔ bǎo` |
| 4920 | 灯蛾扑火 | 0 | B_mismatch | `dé é pū huǒ` | `dēng é pū huǒ` |
| 4937 | 登木求鱼 | 0 | D_bad_tone | `déng mù qiú yú` | `dēng mù qiú yú` |
| 4958 | 低唱浅斟 | 0 | D_bad_tone | `dì chàng qiǎn zhēn` | `dī chàng qiǎn zhēn` |
| 4959 | 低唱浅酌 | 0 | D_bad_tone | `dì chàng qiǎn zhuó` | `dī chàng qiǎn zhuó` |
| 5004 | 涤瑕蹈隙 | 0 | D_bad_tone | `dí xiá dǎo xī` | `dí xiá dǎo xì` |
| 5135 | 刁钻促搯 | 0 | B_mismatch | `diāo zuàn cù chāo` | `diāo zuàn cù tāo` |
| 5192 | 钓名沽誉 | 0 | A_swapped | `diào yù gū míng` | `diào míng gū yù` |
| 5255 | 钉头磷磷 | 0 | C_missing_tone | `ding tou lin lin` | `dīng tóu lín lín` |
| 5284 | 鼎折覆餸 | 0 | B_mismatch | `dǐng shé fù sù` | `dǐng shé fù sòng` |
| 5295 | 丢魂丢魄 | 0 | C_missing_tone | `diu hún diu pò` | `diū hún diū pò` |
| 5298 | 丢盔抛甲 | 0 | C_missing_tone | `diu kuī pāo jiǎ` | `diū kuī pāo jiǎ` |
| 5302 | 丢三拉四 | 0 | C_missing_tone | `diu sān lā sì` | `diū sān lā sì` |
| 5304 | 丢三忘四 | 0 | C_missing_tone | `diu sān wàng sì` | `diū sān wàng sì` |
| 5355 | 东方将白 | 0 | C_missing_tone | `dong fang jiang bai` | `dōng fāng jiāng bái` |
| 5453 | 东挦西撦 | 0 | B_mismatch | `dōng xián xī là` | `dōng xián xī chě` |
| 5655 | 笃近举远 | 0 | B_mismatch | `dǔ jìn jǔ juǎn` | `dǔ jìn jǔ yuǎn` |
| 5687 | 杜鹃啼血 | 4 | D_bad_tone | `dù juān tí xuě` | `dù juān tí xuè` |
| 5739 | 短褐不完 | 0 | D_bad_tone | `duān hè bù wán` | `duǎn hè bù wán` |
| 5767 | 断鹤继凫 | 0 | B_mismatch | `duan he xu fu` | `duàn hè jì fú` |
| 5784 | 断手续玉 | 0 | D_bad_tone | `duān shóu xù yù` | `duàn shǒu xù yù` |
| 5928 | 多嘴多舌 | 2 | D_bad_tone | `duō zuǐ duō shè` | `duō zuǐ duō shé` |
| 6031 | 恩不放债 | 0 | C_missing_tone | `ēn bù fàng zhai` | `ēn bù fàng zhài` |
| 6062 | 耳报神 | 0 | B_mismatch | `ě bào shén` | `ěr bào shén` |
| 6086 | 耳顺之年 | 5 | D_bad_tone | `ér shùn zhī nián` | `ěr shùn zhī nián` |
| 6133 | 发蒙解缚 | 0 | C_missing_tone | `fā méng jiě fu` | `fā méng jiě fù` |
| 6194 | 翻黄倒皁 | 0 | B_mismatch | `fān huáng dǎo yí` | `fān huáng dǎo zào` |
| 6221 | 烦言碎辞 | 0 | B_mismatch | `fán yán suì yǔ` | `fán yán suì cí` |
| 6258 | 反脸无情 | 0 | D_bad_tone | `fān liǎn wú qíng` | `fǎn liǎn wú qíng` |
| 6303 | 犯言直谏 | 0 | D_bad_tone | `fàn yán zhǐ jiǎn` | `fàn yán zhí jiàn` |
| 6319 | 饭囊酒畒 | 0 | B_mismatch | `fàn náng jiǔ wèng` | `fàn náng jiǔ mǔ` |
| 6332 | 贩夫走卒 | 6 | B_mismatch | `fàn fū zǒu fú` | `fàn fū zǒu zú` |
| 6384 | 仿徨失措 | 0 | B_mismatch | `báng huáng shī cuò` | `páng huáng shī cuò` |
| 6389 | 放长线钓大鱼 | 6 | D_bad_tone | `fáng cháng xiàn diào dà yú` | `fàng cháng xiàn diào dà yú` |
| 6440 | 飞遁鸣高 | 0 | B_mismatch | `fēi dùn míng kāo` | `fēi dùn míng gāo` |
| 6530 | 匪匪翼翼 | 0 | D_bad_tone | `féi féi yì yì` | `fěi fěi yì yì` |
| 6690 | 瞓面盎背 | 0 | B_mismatch | `suì miàn àng bèi` | `fèn miàn àng bèi` |
| 6756 | 风尘肮脏 | 0 | C_missing_tone | `feng chen ang zang` | `fēng chén āng zāng` |
| 6847 | 风清月皎 | 0 | D_bad_tone | `fēng qīng yuè jiāo` | `fēng qīng yuè jiǎo` |
| 6873 | 风行一时 | 6 | D_bad_tone | `fēng xíng yī shī` | `fēng xíng yī shí` |
| 6882 | 风影敷衍 | 0 | D_bad_tone | `fēng yǐng fū yān` | `fēng yǐng fū yǎn` |
| 6923 | 风姿绰约 | 6 | D_bad_tone | `fēng zī chuō yué` | `fēng zī chuò yuē` |
| 6940 | 猦穅及米 | 0 | B_mismatch | `shì kǎn jí mǐ` | `fēng kāng jí mǐ` |
| 7047 | 凤臆龙鬵 | 0 | B_mismatch | `fèng yì lóng qí` | `fèng yì lóng qín` |
| 7112 | 肤受之愬 | 0 | B_mismatch | `fū shòu zhī xiāng` | `fū shòu zhī sù` |
| 7169 | 浮光跃金 | 0 | C_missing_tone | `fu guang yue jin` | `fú guāng yuè jīn` |
| 7371 | 附赘悬胾 | 0 | B_mismatch | `fù zhuì xuán shé` | `fù zhuì xuán zì` |
| 7579 | 感戴二天 | 0 | B_mismatch | `gǎ dài èr tiān` | `gǎn dài èr tiān` |
| 7683 | 高情逸态 | 0 | C_missing_tone | `gāo qíng yì tai` | `gāo qíng yì tài` |
| 7771 | 缟纻之交 | 0 | D_bad_tone | `gāo zhù zhī jiāo` | `gǎo zhù zhī jiāo` |
| 7799 | 割须弃袍 | 0 | D_bad_tone | `gē xū qì pào` | `gē xū qì páo` |
| 7882 | 各有所长 | 7 | B_mismatch | `gè yǒu suǒ chéng` | `gè yǒu suǒ cháng` |
| 7924 | 更阑人静 | 0 | D_bad_tone | `gēng lán rén jǐng` | `gēng lán rén jìng` |
| 8139 | 苟合取容 | 0 | B_mismatch | `gǒu hé qǔ ān` | `gǒu hé qǔ róng` |
| 8215 | 古肥今瘠 | 0 | B_mismatch | `gǔ féi jīn shòu` | `gǔ féi jīn jí` |
| 8441 | 官运亨通 | 6 | B_mismatch | `guān yùn hēng gōng` | `guān yùn hēng tōng` |
| 8456 | 鳏寡孤惸 | 0 | B_mismatch | `guān guǎ gū dì` | `guān guǎ gū qióng` |
| 8576 | 轨物范世 | 0 | D_bad_tone | `guī wù fàn shì` | `guǐ wù fàn shì` |
| 8612 | 鬼怕恶人 | 0 | B_mismatch | `guǐ pà èr én` | `guǐ pà è rén` |
| 8851 | 寒耕热耘 | 0 | D_bad_tone | `hán gēng rè yùn` | `hán gēng rè yún` |
| 8852 | 寒耕暑耘 | 0 | D_bad_tone | `hán gēng shǔ yùn` | `hán gēng shǔ yún` |
| 8910 | 蒿目时艰 | 0 | B_mismatch | `hàng mù shí jiān` | `hāo mù shí jiān` |
| 9079 | 河涸海干 | 0 | B_mismatch | `hé hé hǎi qián` | `hé hé hǎi gān` |
| 9084 | 河梁之谊 | 0 | D_bad_tone | `hé liáng zhì yí` | `hé liáng zhì yì` |
| 9534 | 互为因果 | 0 | D_bad_tone | `hù wéi yīn guò` | `hù wéi yīn guǒ` |
| 9582 | 花下晒裻 | 0 | B_mismatch | `huā xià shài kūn` | `huā xià shài dú` |
| 9632 | 划粥割齑 | 0 | B_mismatch | `huà zhōu gē jīu` | `huà zhōu gē jī` |
| 9702 | 怀柔天下 | 0 | C_missing_tone | `huai rou tian xia` | `huái róu tiān xià` |
| 9716 | 槐南一梦 | 0 | D_bad_tone | `huái nán yī mēng` | `huái nán yī mèng` |
| 9725 | 欢呼雀跃 | 6 | D_bad_tone | `huān hū qué yué` | `huān hū què yuè` |
| 9811 | 黄干黑廲 | 0 | B_mismatch | `huáng gān hēi sōu` | `huáng gān hēi lí` |
| 9841 | 黄皮刮廲 | 0 | B_mismatch | `huáng pí guā sōu` | `huáng pí guā lí` |
| 9842 | 黄皮寡廲 | 0 | B_mismatch | `huáng pí guǎ sōu` | `huáng pí guǎ lí` |
| 9950 | 悔过自责 | 0 | D_bad_tone | `huǐ guò zì zè` | `huǐ guò zì zé` |
| 9976 | 诲人不惓 | 0 | B_mismatch | `huì rén bù tiě` | `huì rén bù juàn` |
| 10069 | 魂飞魄飏 | 0 | B_mismatch | `hún fēi pò shān` | `hún fēi pò yáng` |
| 10096 | 混混泇泇 | 0 | B_mismatch | `hùn hùn chā kē` | `hùn hùn jiā jiā` |
| 10160 | 货而不售 | 0 | C_missing_tone | `huo er bu shou` | `huò ér bù shòu` |
| 10424 | 汲汲忙忙 | 0 | C_missing_tone | `ji ji mang mang` | `jí jí máng máng` |
| 10489 | 急脉缓灸 | 0 | D_bad_tone | `jí mài huǎn jiù` | `jí mài huǎn jiǔ` |
| 10558 | 鹡鸰在原 | 0 | B_mismatch | `xià líng zài yuán` | `jí líng zài yuán` |
| 10573 | 掎裳连襼 | 0 | B_mismatch | `jǐ shang lián zhēng` | `jǐ shang lián yì` |
| 10575 | 戟指怒目 | 0 | B_mismatch | `jǐ zhǐ nǔ zhāng` | `jǐ zhǐ nù mù` |
| 10583 | 计出无奈 | 0 | C_missing_tone | `jì chū wú nai` | `jì chū wú nài` |
| 10680 | 继继绳绳 | 0 | B_mismatch | `jì jì mǐn mǐn` | `jì jì shéng shéng` |
| 10694 | 霁风朗月 | 0 | D_bad_tone | `jī fēng lǎng yuè` | `jì fēng lǎng yuè` |
| 10695 | 霁月光风 | 0 | D_bad_tone | `jī yuè guāng fēng` | `jì yuè guāng fēng` |
| 10877 | 间不容瞚 | 0 | B_mismatch | `jiān bù róng xǐ` | `jiān bù róng shùn` |
| 10924 | 监市履猯 | 0 | B_mismatch | `jiān shì lǚ xī` | `jiān shì lǚ tuān` |
| 10979 | 见弹求鸮 | 0 | B_mismatch | `jiàn dàn qiú háo` | `jiàn dàn qiú xiāo` |
| 11060 | 剑首一吷 | 0 | B_mismatch | `jiàn shǒu yī guī` | `jiàn shǒu yī xuè` |
| 11078 | 閒古铸今 | 0 | B_mismatch | `róng gǔ zhù jīn` | `xián gǔ zhù jīn` |
| 11079 | 閒今铸古 | 0 | B_mismatch | `róng jīn zhù gǔ` | `xián jīn zhù gǔ` |
| 11220 | 骄奢淫泆 | 0 | D_bad_tone | `jiāo shē yín yí` | `jiāo shē yín yì` |
| 11223 | 骄泰淫泆 | 0 | B_mismatch | `jiāo tai yín zhuàng` | `jiāo tài yín yì` |
| 11238 | 焦沙烂石 | 0 | A_swapped | `jiāo shā shí làn` | `jiāo shā làn shí` |
| 11252 | 角立杰出 | 0 | C_missing_tone | `jiao li jie chu` | `jiǎo lì jié chū` |
| 11268 | 矫矫不群 | 0 | D_bad_tone | `jiǎo jiǎo bù qùn` | `jiǎo jiǎo bù qún` |
| 11353 | 诘屈磝碻 | 0 | B_mismatch | `jié qū bìng zhòu` | `jié qū áo qiāo` |
| 11390 | 截发剉穢 | 0 | B_mismatch | `jié fā cuò gǎo` | `jié fā cuò huì` |
| 11444 | 戒奢宁俭 | 0 | D_bad_tone | `jiè shē nìng jiān` | `jiè shē nìng jiǎn` |
| 11722 | 进寸退尺 | 0 | D_bad_tone | `jǐn cùn tuì chǐ` | `jìn cùn tuì chǐ` |
| 11736 | 进锐退速 | 0 | D_bad_tone | `jǐn ruì tuì sù` | `jìn ruì tuì sù` |
| 11743 | 进退跋痜 | 0 | B_mismatch | `jìn tuì bá zǔ` | `jìn tuì bá tū` |
| 11745 | 进退触籵 | 0 | B_mismatch | `jìn tuì chù zǔ` | `jìn tuì chù fán` |
| 11753 | 进退两难 | 8 | D_bad_tone | `jǐn tuì liǎng nán` | `jìn tuì liǎng nán` |
| 11789 | 进退迍邅 | 0 | B_mismatch | `jìn tuì chù zǔ` | `jìn tuì zhūn zhān` |
| 11808 | 祲威盛容 | 0 | B_mismatch | `lóng wēi shèng róng` | `jìn wēi shèng róng` |
| 11836 | 经纶济世 | 0 | C_missing_tone | `jing lun ji shi` | `jīng lún jì shì` |
| 11962 | 精义入神 | 0 | C_missing_tone | `jing yi ru shen` | `jīng yì rù shén` |
| 12044 | 静影沉璧 | 0 | C_missing_tone | `jing ying chen bi` | `jìng yǐng chén bì` |
| 12112 | 九蒸三熯 | 0 | B_mismatch | `jiǔ zhēng sān shēng` | `jiǔ zhēng sān hàn` |
| 12136 | 灸艾分痛 | 0 | D_bad_tone | `jiù ài fēn tòng` | `jiǔ ài fēn tòng` |
| 12174 | 旧念复萌 | 0 | B_mismatch | `jiù niàn fù máng` | `jiù niàn fù méng` |
| 12188 | 疚心疾首 | 0 | D_bad_tone | `jiù xīn jí shòu` | `jiù xīn jí shǒu` |
| 12239 | 居下讪上 | 0 | D_bad_tone | `jú xià shàn shàng` | `jū xià shàn shàng` |
| 12260 | 鞠躬尽力，死而后已 | 0 | D_bad_tone | `jú gōng jìn lì，sǐ ér hòu yǐ` | `jū gōng jìn lì，sǐ ér hòu yǐ` |
| 12347 | 距跃三百 | 0 | D_bad_tone | `jū yuè sān bǎi` | `jù yuè sān bǎi` |
| 12401 | 撧耳顿足 | 0 | B_mismatch | `yǎn ěr dùn zú` | `juē ěr dùn zú` |
| 12403 | 撧耳揉腮 | 0 | B_mismatch | `yōng ěr róu sāi` | `juē ěr róu sāi` |
| 12587 | 糠豆不赡 | 0 | C_missing_tone | `kang dou bu shan` | `kāng dòu bù shàn` |
| 12756 | 口快心直 | 0 | D_bad_tone | `kǒu kuài xīn zhǐ` | `kǒu kuài xīn zhí` |
| 12940 | 旷古未闻 | 0 | B_mismatch | `kuàng gǔ wèi wéi` | `kuàng gǔ wèi wén` |
| 12980 | 馈贫之粮 | 0 | B_mismatch | `zuò pín zhī liáng` | `kuì pín zhī liáng` |
| 13088 | 狼顾鸱踤 | 0 | B_mismatch | `láng gù chī yín` | `láng gù chī zú` |
| 13158 | 唠唠叨叨 | 6 | D_bad_tone | `lāo lāo dāo dāo` | `láo láo dāo dāo` |
| 13351 | 离蔬释躥 | 0 | B_mismatch | `lí shū shì zhe` | `lí shū shì cuān` |
| 13352 | 离蔬释屩 | 0 | B_mismatch | `lí shū shì zhe` | `lí shū shì juē` |
| 13366 | 犁庭扫闾 | 0 | D_bad_tone | `lí tíng sǎo lǚ` | `lí tíng sǎo lǘ` |
| 13400 | 里出外进 | 0 | B_mismatch | `lǐ chū wài lián` | `lǐ chū wài jìn` |
| 13493 | 利齿伶牙 | 0 | D_bad_tone | `lì chǐ líng yā` | `lì chǐ líng yá` |
| 13502 | 利令志惛 | 0 | B_mismatch | `lì lìng zhì zào` | `lì lìng zhì hūn` |
| 13614 | 帘窥壁听 | 0 | D_bad_tone | `lián kuī bì tìng` | `lián kuī bì tīng` |
| 13682 | 梁孟相敬 | 0 | B_mismatch | `liáng mèng xiāng jìn` | `liáng mèng xiāng jìng` |
| 13765 | 了不长进 | 0 | D_bad_tone | `liǎo bù zhǎng jǐn` | `liǎo bù zhǎng jìn` |
| 13833 | 临难不惧 | 0 | D_bad_tone | `lín nàn bù jǔ` | `lín nàn bù jù` |
| 13917 | 令人捧腹 | 6 | D_bad_tone | `lìng rén pěng fǔ` | `lìng rén pěng fù` |
| 13960 | 流离颠痜 | 0 | B_mismatch | `liú lí diān shǔ` | `liú lí diān tū` |
| 14008 | 柳骨颜筋 | 0 | B_mismatch | `jiǔ gǔ yán jīn` | `liǔ gǔ yán jīn` |
| 14012 | 柳街花巷 | 0 | B_mismatch | `liǔ jiē huā xiòng` | `liǔ jiē huā xiàng` |
| 14036 | 柳腰莲脸 | 0 | D_bad_tone | `liǔ yāo lián lián` | `liǔ yāo lián liǎn` |
| 14046 | 六尺之讬 | 0 | B_mismatch | `liù chǐ zhī quàn` | `liù chǐ zhī tuō` |
| 14100 | 龙楼凤池 | 0 | B_mismatch | `lóng lóu fèng shi` | `lóng lóu fèng chí` |
| 14157 | 龙骧虎踤 | 0 | B_mismatch | `lóng xiāng hǔ jià` | `lóng xiāng hǔ zú` |
| 14175 | 龙游曲沼 | 0 | C_missing_tone | `long you qu zhao` | `lóng yóu qū zhǎo` |
| 14201 | 楼船箫鼓 | 0 | C_missing_tone | `lou chuan xiao gu` | `lóu chuán xiāo gǔ` |
| 14256 | 鲁殿灵光 | 0 | D_bad_tone | `lú diàn líng guāng` | `lǔ diàn líng guāng` |
| 14317 | 闾阎安堵 | 0 | B_mismatch | `lǔ yán ān dǔ` | `lǘ yán ān dǔ` |
| 14387 | 鸾歌凤吹 | 0 | D_bad_tone | `luán gē fèng chuí` | `luán gē fèng chuī` |
| 14409 | 卵覆鸟飞 | 0 | D_bad_tone | `luán fù niǎo fēi` | `luǎn fù niǎo fēi` |
| 14479 | 罗织构陷 | 0 | D_bad_tone | `luò zhī gòu xiàn` | `luó zhī gòu xiàn` |
| 14507 | 落魄不偶 | 0 | C_missing_tone | `luo tuo bu ou` | `luò tuò bù ǒu` |
| 14647 | 卖文为生 | 2 | B_mismatch | `mài wén wéi shēn` | `mài wén wéi shēng` |
| 14749 | 尨眉皓发 | 0 | B_mismatch | `chóu méi hào fā` | `máng méi hào fā` |
| 14807 | 冒天下之大不韪 | 6 | D_bad_tone | `mào tiān xià zhī dà bù wéi` | `mào tiān xià zhī dà bù wěi` |
| 14855 | 枚速马工 | 0 | A_swapped | `mǎ gōng méi sù` | `méi sù mǎ gōng` |
| 15042 | 俛拾地芥 | 0 | B_mismatch | `bì shí dì jiè` | `fǔ shí dì jiè` |
| 15044 | 俛首帖耳 | 0 | B_mismatch | `mǎ shǒu tiē ěr` | `fǔ shǒu tiē ěr` |
| 15206 | 名韟利鞚 | 0 | B_mismatch | `míng jī lì zhōu` | `míng gāo lì kòng` |
| 15236 | 名我固当 | 0 | C_missing_tone | `ming wo gu dang` | `míng wǒ gù dāng` |
| 15295 | 明效大验 | 0 | B_mismatch | `míng xiào dà yà` | `míng xiào dà yàn` |
| 15487 | 谋无遗谞 | 0 | B_mismatch | `móu wú yí ér` | `móu wú yí xū` |
| 15585 | 目眢心忳 | 0 | B_mismatch | `mù yuān xīn wǎng` | `mù yuān xīn tún` |
| 15661 | 内圣外王 | 5 | B_mismatch | `nèi shèng wài zhǔ` | `nèi shèng wài wáng` |
| 15678 | 乃我困汝 | 0 | B_mismatch | `nai wo kun nu` | `nǎi wǒ kùn rǔ` |
| 15738 | 难进易退 | 0 | C_missing_tone | `nan jin yi tui` | `nán jìn yì tuì` |
| 15761 | 囊萤照读 | 0 | B_mismatch | `náng yíng zhào shū` | `náng yíng zhào dú` |
| 15821 | 儗不于伦 | 0 | B_mismatch | `lǐ bù yú lún` | `nǐ bù yú lún` |
| 15866 | 年高德卲 | 0 | B_mismatch | `nián gāo dé ér` | `nián gāo dé shào` |
| 15895 | 念念有词 | 7 | D_bad_tone | `niàn niàn yǒu cǐ` | `niàn niàn yǒu cí` |
| 15925 | 袅袅娉娉 | 0 | D_bad_tone | `niǎo niǎo píng píng` | `niǎo niǎo pīng pīng` |
| 15980 | 牛骥同皁 | 0 | B_mismatch | `niú jì tóng wěn` | `niú jì tóng zào` |
| 15987 | 牛马襟裾 | 0 | D_bad_tone | `niú mǎ jīn jú` | `niú mǎ jīn jū` |
| 16026 | 弄兵潢池 | 0 | B_mismatch | `nòng bīng huáng shi` | `nòng bīng huáng chí` |
| 16055 | 驽箭离弦 | 0 | D_bad_tone | `nǔ jiàn lí xián` | `nú jiàn lí xián` |
| 16169 | 盘水加剑 | 0 | C_missing_tone | `pan shui jia jian` | `pán shuǐ jiā jiàn` |
| 16182 | 滂沱大雨 | 6 | D_bad_tone | `páng tuó dà yǔ` | `pāng tuó dà yǔ` |
| 16226 | 炰鳖脍鲤 | 0 | B_mismatch | `fèng biē kuài lǐ` | `páo biē kuài lǐ` |
| 16283 | 批鄐导竨 | 0 | B_mismatch | `pī xì dǎo kuǎn` | `pī chù dǎo diào` |
| 16292 | 批隙导竨 | 0 | B_mismatch | `pī xì dǎo yín` | `pī xì dǎo diào` |
| 16293 | 批砉导竨 | 0 | B_mismatch | `pī huā dǎo táo` | `pī huā dǎo diào` |
| 16303 | 披枷带锁 | 0 | B_mismatch | `jīn jiā yù suǒ` | `pī jiā dài suǒ` |
| 16322 | 披毛索靥 | 0 | B_mismatch | `pī máo suǒ yǎn` | `pī máo suǒ yè` |
| 16339 | 磇硄混玉 | 0 | B_mismatch | `zhì fū hùn yù` | `pī kuāng hùn yù` |
| 16419 | 骈首就僯 | 0 | B_mismatch | `pián shǒu jiù guī` | `pián shǒu jiù lìn` |
| 16544 | 帡天极地 | 0 | B_mismatch | `jú tiān jí dì` | `píng tiān jí dì` |
| 16564 | 破璧毁珪 | 0 | B_mismatch | `pò bì huǐ zhǐ` | `pò bì huǐ guī` |
| 16571 | 破斧缺斨 | 0 | B_mismatch | `pò fǔ quē zhōu` | `pò fǔ quē qiāng` |
| 16704 | 七断八续 | 0 | B_mismatch | `qī duàn bā sù` | `qī duàn bā xù` |
| 16914 | 綦溪利跂 | 0 | B_mismatch | `qí xī lì guì` | `qí xī lì qí` |
| 16966 | 气吞虹蝩 | 0 | B_mismatch | `qì tūn hóng yī` | `qì tūn hóng chóng` |
| 17033 | 弃之度外 | 0 | C_missing_tone | `qì zhī dù wai` | `qì zhī dù wài` |
| 17035 | 弃之如敝屐 | 0 | B_mismatch | `qì zhī rú bì xǐ` | `qì zhī rú bì jī` |
| 17037 | 泣不成声 | 8 | D_bad_tone | `qǐ bù chéng shēng` | `qì bù chéng shēng` |
| 17039 | 泣麟悲凤 | 0 | D_bad_tone | `qǐ lín bēi fèng` | `qì lín bēi fèng` |
| 17042 | 泣下如雨 | 0 | D_bad_tone | `qǐ xià rú yǔ` | `qì xià rú yǔ` |
| 17043 | 泣下沾襟 | 0 | D_bad_tone | `qǐ xià zhān jīn` | `qì xià zhān jīn` |
| 17148 | 千里之堤，溃于蚁穴 | 0 | D_bad_tone | `qiān lǐ zhī dī，kuì yú yǐ xuè` | `qiān lǐ zhī dī，kuì yú yǐ xué` |
| 17225 | 千状万态 | 0 | C_missing_tone | `qiān zhuàng wàn tai` | `qiān zhuàng wàn tài` |
| 17227 | 千姿万态 | 3 | C_missing_tone | `qiān zī wàn tai` | `qiān zī wàn tài` |
| 17278 | 前跋后痜 | 0 | B_mismatch | `qián bá hòu máo` | `qián bá hòu tū` |
| 17588 | 琴瑟之好 | 0 | B_mismatch | `qí sè zhī hǎo` | `qín sè zhī hǎo` |
| 17817 | 清莹秀澈 | 0 | B_mismatch | `qing yin xou che` | `qīng yíng xiù chè` |
| 17829 | 情急智生 | 0 | A_swapped | `qíng jí shēng zhì` | `qíng jí zhì shēng` |
| 18025 | 诎要桡膎 | 0 | B_mismatch | `qū yào ráo yù` | `qū yào ráo xié` |
| 18118 | 权倾中外 | 0 | C_missing_tone | `quán qīng zhōng wai` | `quán qīng zhōng wài` |
| 18147 | 犬兔俱毙 | 0 | D_bad_tone | `quān tù jǜ bì` | `quǎn tù jǜ bì` |
| 18223 | 染蓝涅皂 | 0 | D_bad_tone | `rǎn lán niè zǎo` | `rǎn lán niè zào` |
| 18260 | 热熬翻饼 | 0 | D_bad_tone | `rě áo fān bǐng` | `rè áo fān bǐng` |
| 18350 | 人情世态 | 4 | C_missing_tone | `rén qíng shì tai` | `rén qíng shì tài` |
| 18487 | 认奴作鄌 | 0 | B_mismatch | `rèn nú zuò láng` | `rèn nú zuò táng` |
| 18576 | 日升月恒 | 0 | B_mismatch | `rì shēng yuè gèng` | `rì shēng yuè héng` |
| 18587 | 日削月杒 | 0 | B_mismatch | `rì xuē yuè juān` | `rì xuē yuè rèn` |
| 18634 | 日中必湲 | 0 | B_mismatch | `rì zhōng bì tóng` | `rì zhōng bì yuán` |
| 18648 | 戎马劻勷 | 0 | B_mismatch | `róng mǎ dān xiào` | `róng mǎ kuāng ráng` |
| 18680 | 柔情绰态 | 0 | C_missing_tone | `róu qíng chuō tai` | `róu qíng chuò tài` |
| 18836 | 汝成人耶 | 0 | B_mismatch | `nu cheng ren ye` | `rǔ chéng rén yé` |
| 18883 | 软红香土 | 0 | B_mismatch | `ruǎn hóng xiāng yù` | `ruǎn hóng xiāng tǔ` |
| 19126 | 三阳交泰 | 0 | C_missing_tone | `sān yáng jiāo tai` | `sān yáng jiāo tài` |
| 19257 | 杀人如蓺 | 0 | B_mismatch | `shā rén rú tiě` | `shā rén rú yì` |
| 19268 | 杀衣缩食 | 0 | B_mismatch | `shài yī suō shí` | `shā yī suō shí` |
| 19271 | 沙鸥翔集 | 0 | C_missing_tone | `sha ou xiang ji` | `shā ōu xiáng jí` |
| 19295 | 山复整妆 | 0 | C_missing_tone | `shan fu zheng zhuang` | `shān fù zhěng zhuāng` |
| 19308 | 山节藻棁 | 0 | B_mismatch | `shān jié zǎo lì` | `shān jié zǎo zhuō` |
| 19309 | 山砠水厓 | 0 | B_mismatch | `shān jū shuǐ zhì` | `shān jū shuǐ yá` |
| 19335 | 山殽野湋 | 0 | B_mismatch | `shān yāo yě fù` | `shān yáo yě wéi` |
| 19347 | 山峙渊渟 | 0 | B_mismatch | `shān zhì yuān zī` | `shān zhì yuān tíng` |
| 19369 | 扇枕温被 | 0 | B_mismatch | `shān zhěn wēn chuáng` | `shān zhěn wēn bèi` |
| 19588 | 身名俱泰 | 0 | C_missing_tone | `shēn míng jù tai` | `shēn míng jù tài` |
| 19589 | 身名两泰 | 0 | C_missing_tone | `shēn míng liǎng tai` | `shēn míng liǎng tài` |
| 19605 | 身无立锥 | 0 | B_mismatch | `sheng wu li zhui` | `shēn wú lì zhuī` |
| 19742 | 神魂荡飏 | 0 | B_mismatch | `shén hún dàng chén` | `shén hún dàng yáng` |
| 19763 | 神龙失埶 | 0 | B_mismatch | `shén lóng shī zhì` | `shén lóng shī shì` |
| 19784 | 神融气泰 | 0 | C_missing_tone | `shén róng qì tai` | `shén róng qì tài` |
| 19828 | 审曲面埶 | 0 | B_mismatch | `shěn qǔ miàn xīn` | `shěn qǔ miàn shì` |
| 19929 | 鼪鼯之径 | 0 | B_mismatch | `wéi wú zhī jìng` | `shēng wú zhī jìng` |
| 19930 | 鼪鼬之迳 | 0 | B_mismatch | `tiān yòu zhī jìng` | `shēng yòu zhī jìng` |
| 19938 | 绳愆纠缪 | 0 | C_missing_tone | `sheng qian jiu miu` | `shéng qiān jiū miù` |
| 19954 | 盛名之下，其实难符 | 0 | D_bad_tone | `shèng míng zhī xià qí shí nán fù` | `shèng míng zhī xià qí shí nán fú` |
| 20026 | 诗云子曰 | 0 | D_bad_tone | `shī yún zǐ yuè` | `shī yún zǐ yuē` |
| 20153 | 时亨运泰 | 0 | C_missing_tone | `shí hēng yùn tai` | `shí hēng yùn tài` |
| 20206 | 拾掇无遗 | 0 | C_missing_tone | `shi duo wu yi` | `shí duō wú yí` |
| 20535 | 螫手解腕 | 0 | D_bad_tone | `shì shǒu jǐe wǎn` | `shì shǒu jǐe wàn` |
| 20655 | 书声琅琅 | 6 | D_bad_tone | `shū shēng lǎng lǎng` | `shū shēng láng láng` |
| 20822 | 数黄道黑 | 0 | C_missing_tone | `shu huang dao hei` | `shǔ huáng dào hēi` |
| 20828 | 鉥肝刿肾 | 0 | B_mismatch | `diāo gān guì shèn` | `shù gān guì shèn` |
| 20829 | 鉥心刿目 | 0 | B_mismatch | `tóng xīn guì mù` | `shù xīn guì mù` |
| 20830 | 鉥心刿肾 | 0 | B_mismatch | `huì xīn guì shèn` | `shù xīn guì shèn` |
| 20839 | 双柑斗酒 | 0 | B_mismatch | `shuài gān dǒu jiǔ` | `shuāng gān dǒu jiǔ` |
| 20881 | 水火相济，盐梅相成 | 0 | B_mismatch | `shuǐ huǒ xiāng jì，yán méi xiāng ché` | `shuǐ huǒ xiāng jì，yán méi xiāng chéng` |
| 20941 | 水中捉月 | 0 | C_missing_tone | `shui zhong zhuo yue` | `shuǐ zhōng zhuō yuè` |
| 20950 | 顺风吹火 | 0 | D_bad_tone | `shǔn fēng chuī huǒ` | `shùn fēng chuī huǒ` |
| 20951 | 顺风而呼 | 0 | D_bad_tone | `shǔn fēng ér hū` | `shùn fēng ér hū` |
| 20952 | 顺风使船 | 0 | D_bad_tone | `shǔn fēng shǐ chuán` | `shùn fēng shǐ chuán` |
| 20955 | 顺风驶船 | 0 | D_bad_tone | `shǔn fēng shǐ chuán` | `shùn fēng shǐ chuán` |
| 20958 | 顺风转舵 | 0 | D_bad_tone | `shǔn fēng zhuǎn duò` | `shùn fēng zhuǎn duò` |
| 21052 | 思断义绝 | 0 | B_mismatch | `ēn duàn yì jué` | `sī duàn yì jué` |
| 21059 | 思所逐之 | 0 | B_mismatch | `si shuo zhu zi` | `sī suǒ zhú zhī` |
| 21113 | 死有余僯 | 0 | B_mismatch | `sǐ yǒu yú lù` | `sǐ yǒu yú lìn` |
| 21301 | 遬听远闻 | 0 | B_mismatch | `tì tīng yuǎn wén` | `sù tīng yuǎn wén` |
| 21373 | 岁月不居 | 4 | D_bad_tone | `suì yuè bù jú` | `suì yuè bù jū` |
| 21377 | 岁在龙蚮 | 0 | B_mismatch | `suì zài lóng shé` | `suì zài lóng dài` |
| 21381 | 遂迷不竝 | 0 | B_mismatch | `suí méi bù wù` | `suí mí bù bìng` |
| 21466 | 泰来否极 | 0 | C_missing_tone | `tai lái fǒu jí` | `tài lái fǒu jí` |
| 21474 | 泰山盘石 | 0 | C_missing_tone | `tai shān pán shí` | `tài shān pán shí` |
| 21746 | 天宝当年 | 0 | C_missing_tone | `tian bao dang nian` | `tiān bǎo dāng nián` |
| 22096 | 通同一气 | 0 | B_mismatch | `tōng tóng yī yì` | `tōng tóng yī qì` |
| 22207 | 同源异派 | 0 | C_missing_tone | `tóng yuán yì pai` | `tóng yuán yì pài` |
| 22426 | 兔角龟毛 | 0 | C_missing_tone | `tu jiao gui mao` | `tù jiǎo guī máo` |
| 22429 | 兔起凫举 | 0 | D_bad_tone | `tǔ qǐ fú jǔ` | `tù qǐ fú jǔ` |
| 22434 | 兔死凫举 | 0 | D_bad_tone | `tǔ sǐ fú jǔ` | `tù sǐ fú jǔ` |
| 22442 | 团头聚面 | 0 | D_bad_tone | `tuàn tóu jù miàn` | `tuán tóu jù miàn` |
| 22450 | 剸繁决剧 | 0 | B_mismatch | `shí fán jué jù` | `tuán fán jué jù` |
| 22451 | 剸繁治剧 | 0 | B_mismatch | `shí fán zhì jù` | `tuán fán zhì jù` |
| 22486 | 颓垣断堑 | 0 | B_mismatch | `tuí yuán duàn piàn` | `tuí yuán duàn qiàn` |
| 22490 | 退步抽身 | 0 | B_mismatch | `tui bu chou sheng` | `tuì bù chōu shēn` |
| 22524 | 讬孤寄命 | 0 | B_mismatch | `xíng gū jì mìng` | `tuō gū jì mìng` |
| 22616 | 刓方为圆 | 0 | B_mismatch | `shū fāng wéi yuán` | `wán fāng wéi yuán` |
| 22743 | 汪洋自恣 | 0 | D_bad_tone | `wāng yáng zì zī` | `wāng yáng zì zì` |
| 22757 | 亡魂失魄 | 0 | B_mismatch | `wáng hún shī hún` | `wáng hún shī pò` |
| 22915 | 威望素着 | 0 | B_mismatch | `wēi wàng sù zhù` | `wēi wàng sù zhe` |
| 23023 | 惟利是趋 | 0 | D_bad_tone | `wéi lì shì qú` | `wéi lì shì qū` |
| 23058 | 亹亹不倦 | 0 | B_mismatch | `tān wěi bù juàn` | `wěi wěi bù juàn` |
| 23085 | 味同嚼蜡 | 6 | B_mismatch | `wèi tóng jiáo cù` | `wèi tóng jiáo là` |
| 23102 | 餵糟啜漓 | 0 | B_mismatch | `bǔ zāo chuò lí` | `wèi zāo chuò lí` |
| 23103 | 餵糟啜醨 | 0 | B_mismatch | `tān zāo chuò lí` | `wèi zāo chuò lí` |
| 23104 | 餵糟歠漓 | 0 | B_mismatch | `bǔ zāo huài lí` | `wèi zāo chuò lí` |
| 23105 | 餵糟歠醨 | 0 | B_mismatch | `bū zāo chuò lí` | `wèi zāo chuò lí` |
| 23228 | 稳步前进 | 1 | D_bad_tone | `wén bù qián jìn` | `wěn bù qián jìn` |
| 23229 | 稳操胜券 | 7 | D_bad_tone | `wén cāo shèng quàn` | `wěn cāo shèng quàn` |
| 23230 | 稳操胜算 | 2 | D_bad_tone | `wén cāo shèng suàn` | `wěn cāo shèng suàn` |
| 23231 | 稳操左券 | 0 | D_bad_tone | `wén cāo zuǒ quàn` | `wěn cāo zuǒ quàn` |
| 23232 | 稳吃三注 | 0 | D_bad_tone | `wén chī sān zhù` | `wěn chī sān zhù` |
| 23272 | 蜗舍荆扉 | 0 | C_missing_tone | `wo she jing fei` | `wō shě jīng fēi` |
| 23351 | 无病呻吟 | 6 | D_bad_tone | `wú bìng shēn yīn` | `wú bìng shēn yín` |
| 23352 | 无病自炙 | 0 | B_mismatch | `wú bìng zì jiǔ` | `wú bìng zì zhì` |
| 23452 | 无可比拟 | 7 | D_bad_tone | `wú kě bǐ nì` | `wú kě bǐ nǐ` |
| 23473 | 无寇暴死 | 0 | B_mismatch | `wu kou bào shi` | `wú kòu bào sǐ` |
| 23668 | 吾自有处 | 0 | C_missing_tone | `wu zi you chu` | `wú zì yǒu chǔ` |
| 23733 | 五石六鹢 | 0 | D_bad_tone | `wǔ shí liù yī` | `wǔ shí liù yì` |
| 23795 | 物美价廉 | 8 | A_swapped | `jià lián wù měi` | `wù měi jià lián` |
| 23873 | 析律舞文 | 0 | D_bad_tone | `xī lǜ wǔ wēn` | `xī lǜ wǔ wén` |
| 23926 | 习焉不察 | 5 | D_bad_tone | `xī yān bù chá` | `xí yān bù chá` |
| 24009 | 匣里龙吟 | 0 | D_bad_tone | `xiá lǐ lóng yīn` | `xiá lǐ lóng yín` |
| 24012 | 俠多俠少 | 0 | B_mismatch | `jǐn duō jǐn shǎo` | `xiá duō xiá shǎo` |
| 24177 | 咸阳一炬 | 0 | D_bad_tone | `xián yáng yī jǔ` | `xián yáng yī jù` |
| 24181 | 挦毛捣鬓 | 0 | B_mismatch | `tún máo dǎo bìn` | `xián máo dǎo bìn` |
| 24182 | 挦绵扯絮 | 0 | B_mismatch | `chán mián chě xù` | `xián mián chě xù` |
| 24183 | 挦章撦句 | 0 | B_mismatch | `lóng zhāng zōng jù` | `xián zhāng chě jù` |
| 24302 | 香培玉琢 | 0 | C_missing_tone | `xiang pei yu zuo` | `xiāng péi yù zuó` |
| 24327 | 想望风褱 | 0 | B_mismatch | `xiǎng wàng fēng shèng` | `xiǎng wàng fēng huái` |
| 24403 | 鸮鸣鼠暴 | 0 | B_mismatch | `zhāng míng shǔ bào` | `xiāo míng shǔ bào` |
| 24404 | 鸮鸟生翼 | 0 | B_mismatch | `qīng niǎo shēng yì` | `xiāo niǎo shēng yì` |
| 24405 | 鸮啼鬼啸 | 0 | B_mismatch | `niǎo tí guǐ xiào` | `xiāo tí guǐ xiào` |
| 24407 | 鸮心鹂舌 | 0 | B_mismatch | `rén xīn lí shé` | `xiāo xīn lí shé` |
| 24504 | 啸侣命俦 | 0 | D_bad_tone | `xiāo lǚ mìng chóu` | `xiào lǚ mìng chóu` |
| 24507 | 敩学相长 | 0 | B_mismatch | `zuàn xué xiāng cháng` | `xiào xué xiāng cháng` |
| 24686 | 心如刀剉 | 0 | B_mismatch | `xīn rú dāo yíng` | `xīn rú dāo cuò` |
| 24869 | 腥闻在上 | 1 | D_bad_tone | `xíng wén zài shàng` | `xīng wén zài shàng` |
| 24904 | 行色恠恠 | 0 | B_mismatch | `xíng sè cōng cōng` | `xíng sè guài guài` |
| 24983 | 汹涌彭湃 | 0 | C_missing_tone | `xiōng yǒng péng pai` | `xiōng yǒng péng pài` |
| 24985 | 汹涌渒湃 | 0 | B_mismatch | `xiōng yǒng péng pai` | `xiōng yǒng pài pài` |
| 25027 | 熊据虎踤 | 0 | B_mismatch | `xióng jù hǔ shēn` | `xióng jù hǔ zú` |
| 25105 | 虚晃一枪 | 6 | B_mismatch | `xiù huàng yī qiāng` | `xū huàng yī qiāng` |
| 25108 | 虚骄恃气 | 0 | B_mismatch | `xiù jiāo shì qì` | `xū jiāo shì qì` |
| 25128 | 魆风骤雨 | 0 | B_mismatch | `zhuō fēng zhòu yǔ` | `xū fēng zhòu yǔ` |
| 25166 | 諠客夺主 | 0 | B_mismatch | `xī kè duó zhǔ` | `xuān kè duó zhǔ` |
| 25189 | 悬壶问世 | 0 | B_mismatch | `xián hú wèn shì` | `xuán hú wèn shì` |
| 25212 | 悬猙素飡 | 0 | B_mismatch | `xuán huán sù kòu` | `xuán zhēng sù cān` |
| 25241 | 衒玉贾石 | 0 | B_mismatch | `zuì yù jiǎ shí` | `xuàn yù jiǎ shí` |
| 25242 | 衒玉求售 | 0 | B_mismatch | `zuì yù qiú shòu` | `xuàn yù qiú shòu` |
| 25243 | 衒玉自售 | 0 | B_mismatch | `zuì yù zì shòu` | `xuàn yù zì shòu` |
| 25321 | 熏莸不同器 | 0 | D_bad_tone | `xún yóu bù tóng qì` | `xūn yóu bù tóng qì` |
| 25322 | 熏莸同器 | 0 | D_bad_tone | `xún yóu tóng qì` | `xūn yóu tóng qì` |
| 25437 | 烟霞痼疾 | 0 | D_bad_tone | `yān xiá gù jì` | `yān xiá gù jí` |
| 25521 | 言气卑弱 | 0 | C_missing_tone | `yan qi bei ruo` | `yán qì bēi ruò` |
| 25710 | 掞藻飞声 | 0 | D_bad_tone | `shǎn zǎo fēi shēng` | `shàn zǎo fēi shēng` |
| 25805 | 羊羔美酒 | 0 | B_mismatch | `yán gāo měi jiǔ` | `yáng gāo měi jiǔ` |
| 25918 | 尧年舜日 | 0 | B_mismatch | `yáo nián shùn yuè` | `yáo nián shùn rì` |
| 26120 | 一朝权在手，便把令来行 | 0 | B_mismatch | `yī zhāo quán zài shǒu，biàn bǎ lìng lái xí` | `yī zhāo quán zài shǒu，biàn bǎ lìng lái xíng` |
| 26444 | 一丘之貉 | 5 | D_bad_tone | `yī qiū zhī hè` | `yī qiū zhī hé` |
| 26445 | 一邱之貉 | 0 | D_bad_tone | `yī qiū zhī hè` | `yī qiū zhī hé` |
| 26680 | 一针一缐 | 0 | B_mismatch | `yī zhēn yī yú` | `yī zhēn yī xiàn` |
| 26999 | 以德报德 | 5 | B_mismatch | `yǐ dé bào yu` | `yǐ dé bào dé` |
| 27139 | 以微知着 | 0 | B_mismatch | `yǐ wēi zhī zhù` | `yǐ wēi zhī zhuó` |
| 27164 | 以噎废飡 | 0 | B_mismatch | `yǐ yē fèi guāng` | `yǐ yē fèi cān` |
| 27243 | 倚门倚闾 | 0 | D_bad_tone | `yǐ mén yǐ lǚ` | `yǐ mén yǐ lǘ` |
| 27392 | 溢美溢恶 | 0 | B_mismatch | `yì měi yì lè` | `yì měi yì wù` |
| 27431 | 因袭陈规 | 0 | C_missing_tone | `yin xi chen gui` | `yīn xí chén guī` |
| 27492 | 夤缘攀附 | 0 | D_bad_tone | `yín yuán pān fǔ` | `yín yuán pān fù` |
| 27499 | 引狗入寨 | 0 | C_missing_tone | `yǐn gǒu rù zhai` | `yǐn gǒu rù zhài` |
| 27601 | 隐占身体 | 0 | B_mismatch | `yin zhan shen qi` | `yǐn zhàn shēn tǐ` |
| 27652 | 莺吟燕儛 | 0 | B_mismatch | `yīng yín yàn sāi` | `yīng yín yàn wǔ` |
| 27701 | 盈盈秋水 | 0 | A_swapped | `yíng yíng shuǐ qiū` | `yíng yíng qiū shuǐ` |
| 27764 | 庸中皦皦 | 0 | B_mismatch | `yōng zhōng bì tóng` | `yōng zhōng jiǎo jiǎo` |
| 27817 | 用行舍藏 | 0 | A_swapped | `yòng xíng cáng shě` | `yòng xíng shě cáng` |
| 27899 | 游必有方 | 4 | D_bad_tone | `yōu bì yǒu fāng` | `yóu bì yǒu fāng` |
| 28033 | 有隙可乘 | 3 | D_bad_tone | `yǒu xì kě chèng` | `yǒu xì kě chéng` |
| 28171 | 鱼目混珎 | 0 | B_mismatch | `yú mù hùn zhū` | `yú mù hùn zhēn` |
| 28210 | 渔阳鞞鼓 | 0 | D_bad_tone | `yǔ yáng pí gǔ` | `yú yáng pí gǔ` |
| 28211 | 渔阳鼙鼓 | 0 | D_bad_tone | `yǔ yáng pí gǔ` | `yú yáng pí gǔ` |
| 28324 | 语不惊人 | 5 | D_bad_tone | `yǔ bù jīng rèn` | `yǔ bù jīng rén` |
| 28339 | 语笑喧阗 | 0 | D_bad_tone | `yǔ xiào xuān tiān` | `yǔ xiào xuān tián` |
| 28361 | 玉漏犹滴 | 0 | C_missing_tone | `yu lou you di` | `yù lòu yóu dī` |
| 28429 | 欲谁归罪 | 0 | B_mismatch | `yu shui gui zhui` | `yù shuí guī zuì` |
| 28467 | 鬻矛誉榡 | 0 | B_mismatch | `yù máo yù dùn` | `yù máo yù sù` |
| 28483 | 渊涓蠖瀋 | 0 | B_mismatch | `yuān juān huò hù` | `yuān juān huò shěn` |
| 28493 | 渊鱼丛爵 | 0 | B_mismatch | `yuān yú cóng què` | `yuān yú cóng jué` |
| 28535 | 援古证今 | 0 | B_mismatch | `yá gǔ zhèng jīn` | `yuán gǔ zhèng jīn` |
| 28592 | 约定俗成 | 7 | D_bad_tone | `yuè dìng sú chéng` | `yuē dìng sú chéng` |
| 28593 | 约法三章 | 7 | D_bad_tone | `yuè fǎ sān zhāng` | `yuē fǎ sān zhāng` |
| 28921 | 造谋布穽 | 0 | B_mismatch | `zào móu bù yán` | `zào móu bù jǐng` |
| 28968 | 曾不惨然 | 0 | B_mismatch | `zeng bu chan ran` | `zēng bù cǎn rán` |
| 28977 | 甑尘釜鱼 | 0 | D_bad_tone | `zēng chén fǔ yú` | `zèng chén fǔ yú` |
| 28991 | 摘瑕指瑜 | 0 | B_mismatch | `tì xiá zhǐ yú` | `zhāi xiá zhǐ yú` |
| 29055 | 湛恩汪濊 | 0 | B_mismatch | `zhàn ēn wāng hún` | `zhàn ēn wāng huì` |
| 29088 | 章甫荐履 | 0 | B_mismatch | `zhān fǔ jiàn lǚ` | `zhāng fǔ jiàn lǚ` |
| 29173 | 折鼎覆餸 | 0 | B_mismatch | `zhé dǐng fù sù` | `zhé dǐng fù sòng` |
| 29174 | 折而族之 | 0 | B_mismatch | `zhe er zu zi` | `zhé ér zú zhī` |
| 29184 | 折足覆餸 | 0 | B_mismatch | `zhé zú fù sù` | `zhé zú fù sòng` |
| 29425 | 芝草无根 | 0 | B_mismatch | `zhi cao wu geng` | `zhī cǎo wú gēn` |
| 29497 | 知之为知之，不知为不知 | 0 | D_bad_tone | `zhī zhǐ wéi zhī zhī，bù zhī wéi bù zhǐ` | `zhī zhī wéi zhī zhī，bù zhī wéi bù zhī` |
| 29720 | 栉比鳞差 | 0 | D_bad_tone | `zhì bǐ lín cǐ` | `zhì bǐ lín cī` |
| 29731 | 致远任重 | 0 | B_mismatch | `zhì yuǎn rèn zhàng` | `zhì yuǎn rèn zhòng` |
| 29952 | 重气徇命 | 0 | D_bad_tone | `zhòng qì xùn míng` | `zhòng qì xùn mìng` |
| 30078 | 珠沉玉磒 | 0 | B_mismatch | `zhū chén yù zǐ` | `zhū chén yù yǔn` |
| 30110 | 猪卑狗险 | 0 | B_mismatch | `zhū bēi gǒu liǎn` | `zhū bēi gǒu xiǎn` |
| 30182 | 煮豆燃箕 | 0 | B_mismatch | `zhǔ dòu rán qí` | `zhǔ dòu rán jī` |
| 30341 | 椎锋陷陈 | 0 | D_bad_tone | `chuī fēng xiàn chén` | `chuí fēng xiàn chén` |
| 30428 | 着书立说 | 0 | B_mismatch | `zhù shū lì shuō` | `zhuó shū lì shuō` |
| 30443 | 孜孜砽砽 | 0 | B_mismatch | `zī zī kū kū` | `zī zī yòng yòng` |
| 30451 | 孳孳砽砽 | 0 | B_mismatch | `zī zī kū kū` | `zī zī yòng yòng` |
| 30555 | 自相惊忧 | 0 | B_mismatch | `zì xiāng jīng rǎo` | `zì xiāng jīng yōu` |
| 30597 | 踨地籥天 | 0 | B_mismatch | `jú dì yuè tiān` | `zōng dì yuè tiān` |
| 30598 | 踨高蹐厚 | 0 | B_mismatch | `jú gāo jí hòu` | `zōng gāo jí hòu` |
| 30599 | 踨高天，蹐厚地 | 0 | B_mismatch | `jú gāo tiān，jí hòu dì` | `zōng gāo tiān，jí hòu dì` |
| 30600 | 踨蹐不安 | 0 | B_mismatch | `jú jí bù ān` | `zōng jí bù ān` |
| 30601 | 踨天促地 | 0 | B_mismatch | `jú tiān cù dì` | `zōng tiān cù dì` |
| 30602 | 踨天蹐地 | 0 | B_mismatch | `jú tiān jí dì` | `zōng tiān jí dì` |
| 30603 | 騣女痴儿 | 0 | B_mismatch | `ái nǚ chī ér` | `zōng nǚ chī ér` |
| 30604 | 騣女痴男 | 0 | B_mismatch | `ái nǚ chī nán` | `zōng nǚ chī nán` |
| 30605 | 騣童钝夫 | 0 | B_mismatch | `ái tóng dùn fū` | `zōng tóng dùn fū` |
| 30627 | 走花溜水 | 0 | B_mismatch | `zǒu huā liū bīng` | `zǒu huā liū shuǐ` |
| 30766 | 左宜右有 | 0 | B_mismatch | `zuǒ yí yòu fú` | `zuǒ yí yòu yǒu` |
| 30778 | 左支右吾 | 0 | D_bad_tone | `zuǒ zhī yòu wū` | `zuǒ zhī yòu wú` |
| 30779 | 左枝右梧 | 0 | D_bad_tone | `zuǒ zhī yòu wū` | `zuǒ zhī yòu wú` |
