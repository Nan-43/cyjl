# Step 2 核心源码与计时边界证据包（`step2_code_evidence.md`）

> 本文件由 `experiments/build_evidence.py` 直接从仓库只读提取，供审稿模型核验 `react_ms` / `wait_ms` / `round_delay` 计时边界、`scoreStudy` 衰减下限 `Math.max(0.2, 1 + fit)`、`220 ms botTimer` 及基线构建逻辑。

#### `tools/auto_player.py` L915–L1070

```text
915:                     stuck_syl = ""
916:                     stuck_tone = 0
917:                     bot_seen_at: Optional[float] = None
918: 
919:                     while not self._stopped():
920:                         if self.max_steps and turn_no >= self.max_steps:
921:                             outcome = "max_steps"
922:                             break
923: 
924:                         t_turn_start = bot_seen_at or time.perf_counter()
925:                         bot_seen_at = None
926: 
927:                         st = page.evaluate(_STATE_JS)
928:                         if st["over"]:
929:                             outcome = "bot_stuck" if st["lastWho"] == "user" else "user_vocab_empty"
930:                             break
931: 
932:                         # 如果当前最后一行是玩家出的（例如通过 CDP 中途接入），等机器人先回应
933:                         if st["rowsCount"] > 0 and st["lastWho"] == "user":
934:                             res = page.evaluate(_WAIT_AFTER_SUBMIT_JS, st["rowsCount"])
935:                             if res["event"] == "over":
936:                                 outcome = "bot_stuck"
937:                                 break
938:                             if res["event"] == "timeout":
939:                                 raise TimeoutError("等待网页机器回应超时")
940:                             t_turn_start = time.perf_counter()
941:                             st = page.evaluate(_STATE_JS)
942: 
943:                         used = {clean_word(w) for w in st["used"]}
944: 
945:                         if st["rowsCount"] == 0:
946:                             entry, cand_cnt = self.matcher.pick_opening(used, rejected)
947:                             req_word, req_syl, req_tone = "", "(开局)", 0
948:                         else:
949:                             req_syl, req_tone = _parse_bot_requirement(
950:                                 st["lastWord"], st["lastMeta"], self._page_ref_dict
951:                             )
952:                             entry, cand_cnt = self.matcher.pick_next(
953:                                 req_syl, req_tone, st["allowTone"], used, rejected
954:                             )
955:                             req_word = st["lastWord"]
956: 
957:                         if entry is None:
958:                             outcome = "user_vocab_empty"
959:                             stuck_syl = req_syl
960:                             stuck_tone = req_tone
961:                             self.on_log(
962:                                 f"[第 {round_no} 局] 词库已无可接成语（要求 {req_syl or '开局'}"
963:                                 f"{'' if st['allowTone'] or not req_tone else f' 第{req_tone}声'}），共答 {turn_no} 手"
964:                             )
965:                             if self.on_stuck == "giveup" and st["rowsCount"] > 0:
966:                                 page.locator("#btn-giveup").click()
967:                                 page.wait_for_function(
968:                                     "() => !!document.getElementById('inp')?.disabled",
969:                                     timeout=5000,
970:                                 )
971:                             elif self.on_stuck == "new" and st["rowsCount"] > 0:
972:                                 page.locator("#btn-new").click()
973:                                 page.wait_for_function(
974:                                     "() => document.querySelectorAll('#chain .row').length === 0",
975:                                     timeout=5000,
976:                                 )
977:                             break
978: 
979:                         compute_ms = (time.perf_counter() - t_turn_start) * 1000.0
980: 
981:                         delay = self._pick_delay()
982:                         t_w0 = time.perf_counter()
983:                         if delay > 0 and _interruptible_sleep(delay, self.stop_event):
984:                             outcome = "stopped"
985:                             break
986:                         actual_wait_ms = (time.perf_counter() - t_w0) * 1000.0
987: 
988:                         prev_rows = st["rowsCount"]
989:                         t_sub0 = time.perf_counter()
990:                         inp_loc.fill(entry.word)
991:                         send_loc.click()
992:                         t_sub1 = time.perf_counter()
993: 
994:                         submit_ms = (t_sub1 - t_sub0) * 1000.0
995:                         react_ms = compute_ms + submit_ms
996:                         total_ms = (t_sub1 - t_turn_start) * 1000.0
997: 
998:                         # 等待网页回应：机器人落子 / 对局结束 / 输入被网页拒绝
999:                         ev = page.evaluate(_WAIT_AFTER_SUBMIT_JS, prev_rows)
1000:                         if ev["event"] == "bot":
1001:                             bot_seen_at = time.perf_counter()
1002:                         elif ev["event"] == "timeout":
1003:                             raise TimeoutError("提交后等待网页回应超时")
1004: 
1005:                         if ev["event"] == "err":
1006:                             rejected.add(entry.word)
1007:                             self.on_log(
1008:                                 f"[跳过] 网页拒绝「{entry.word}」：{ev.get('msg', '')}，立即重选候选"
1009:                             )
1010:                             continue
1011: 
1012:                         turn_no += 1
1013:                         react_times.append(react_ms)
1014:                         rec = MoveRecord(
1015:                             round_no=round_no,
1016:                             turn_no=turn_no,
1017:                             req_word=req_word,
1018:                             req_syl=req_syl,
1019:                             req_tone=req_tone,
1020:                             chosen_word=entry.word,
1021:                             cand_count=cand_cnt,
1022:                             react_ms=round(react_ms, 2),
1023:                             wait_ms=round(actual_wait_ms, 2),
1024:                             total_ms=round(total_ms, 2),
1025:                         )
1026:                         round_moves.append(rec)
1027:                         if self.on_move:
1028:                             self.on_move(rec)
1029:                         self.on_log(
1030:                             f"[第 {round_no} 局 · 第 {turn_no} 手] "
1031:                             f"{req_word or '开局'} → {entry.word} "
1032:                             f"(候选 {cand_cnt} 条 | 反应 {react_ms:.1f} ms"
1033:                             + (f" | 间隔 {actual_wait_ms:.0f} ms" if actual_wait_ms >= 5 else "")
1034:                             + ")"
1035:                         )
1036: 
1037:                         if ev["event"] == "over":
1038:                             st_end = page.evaluate(_STATE_JS)
1039:                             outcome = "bot_stuck" if st_end["lastWho"] == "user" else "user_vocab_empty"
1040:                             self.on_log(
1041:                                 f"[第 {round_no} 局结束] {'机器接不上了' if outcome == 'bot_stuck' else '己方无词可接'} | "
1042:                                 f"双方总手数 {st_end['rowsCount']}"
1043:                             )
1044:                             break
1045: 
1046:                     if self._stopped() and outcome == "stopped":
1047:                         stopped_early = True
1048: 
1049:                     st_final = page.evaluate(_STATE_JS)
1050:                     all_rounds.append(
1051:                         RoundResult(
1052:                             round_no=round_no,
1053:                             player_moves=turn_no,
1054:                             total_chain_rows=st_final["rowsCount"],
1055:                             outcome=outcome,
1056:                             stuck_syl=stuck_syl,
1057:                             stuck_tone=stuck_tone,
1058:                             moves=round_moves,
1059:                         )
1060:                     )
1061: 
1062:                     if stopped_early or (self.rounds != 0 and round_no >= self.rounds):
1063:                         break
1064: 
1065:                     if self.round_delay > 0 and _interruptible_sleep(self.round_delay, self.stop_event):
1066:                         stopped_early = True
1067:                         break
1068: 
1069:                 # 若最后一局已提交云端请求，稍等其落盘避免连接被取消
1070:                 try:
```

#### `src/template.html` L799–L826

```text
799: function scoreStudy(id, head, prevTone) {
800:   var tail = DB.ends[id] >> 3, r = G.rem[tail];
801:   var sb = skillBias();                        // -1 新手 … +1 老手
802:   var ramp = 1 / (1 + G.rounds / 40);          // 帮助权重：第 0 轮 1.0，第 40 轮 0.5
803:   var onset = 25 + 20 * (sb + 1);
804:   var press = Math.min(0.5, Math.max(0, (G.rounds - onset) / 50));
805:   var endTone = toneOf(DB.ends[id]);
806:   var reqTone = (G.allowTone || endTone === 5) ? 0 : endTone;
807:   var easy = easyOut(tail), knows = pfKnows(tail, reqTone), seen = pfSeen(tail, reqTone);
808:   var fit = playerFit(tail);
809:   var cw = commonness(id), ctail = commonOut(tail);
810:   var relax = 1 / (1 + 0.7 * press);            // 施压时放宽「只挑常用词」的偏好
811:   var v = 1.0 * Math.log(1 + r) / LOG_MAX
812:         + (1.6 - 0.45 * sb) * ramp * easy     // 新手更看重「出口里有常见词」
813:         + 2.2 * ramp * ctail * relax          // 出口本身有多少常用成语可接
814:         + (1.1 - 0.25 * sb) * Math.max(ramp, 0.45) * fit
815:         + (1.1 + 0.6 * ramp) * knows          // 不被 press 反转：个人储备始终提供正反馈
816:         + 0.75 * Math.max(0.2, 1 + fit) * seen // 见过但未亲手打出的出口：受历史成功率调节，防连错死循环
817:         - press * (1.4 * easy + 0.6 * ctail)  // 后期只对通用静态难度施压，不压掉个人已学词汇
818:         + (2.6 - 0.9 * sb) * cw * relax       // 出词本身要多常用（这一项权重最大）
819:         + 0.4 * (natural(id, head) + 1);
820:   if ((DB.starts[id] & 7) === prevTone) v += 0.15;
821:   if (tail === head) v -= 1.2;
822:   if (G.recent.indexOf(tail) >= 0) v -= 0.5;
823:   v -= 0.35 * Math.log(1 + (G.sylUsed[tail] || 0));
824:   return v;
825: }
826: 
```

#### `src/template.html` L1161–L1168

```text
1161: var botTimer = 0;
1162: function cancelBot() {
1163:   if (botTimer) { clearTimeout(botTimer); botTimer = 0; }
1164: }
1165: function scheduleBot() {
1166:   cancelBot();
1167:   botTimer = setTimeout(function () { botTimer = 0; botTurn(); }, 220);
1168: }
```

#### `experiments/build_baselines.py` L96–L199

```text
96: def freeze_profile_functions(script: str, label: str) -> str:
97:     """将 PF 画像的所有读写与评分挂钩彻底冻结为空。"""
98:     replacements = [
99:         ("loadProfile", "function loadProfile(name) {\n  PF = newProfile();\n  return PF;\n}"),
100:         ("saveProfile", "function saveProfile(force) { /* baseline: PF frozen */ }"),
101:         ("noteKnown", "function noteKnown(id) { /* baseline: PF frozen */ }"),
102:         ("noteSeen", "function noteSeen(id, w) { /* baseline: PF frozen */ }"),
103:         ("pfSeen", "function pfSeen(tail, reqTone) { return 0; }"),
104:         ("noteAnswer", "function noteAnswer(tail, w) { /* baseline: PF frozen */ }"),
105:         ("playerFit", "function playerFit(tail) { return 0; }"),
106:         ("pfKnows", "function pfKnows(tail, reqTone) { return 0; }"),
107:         ("skillBias", "function skillBias() { return 0; }"),
108:         ("pfFinish", "function pfFinish(rounds) { /* baseline: PF frozen */ }"),
109:     ]
110:     out = script
111:     for fn, body in replacements:
112:         out = replace_js_func(out, fn, body, label)
113:     return out
114: 
115: 
116: def build_variant(orig_html: str, variant: str) -> str:
117:     m = MAIN_SCRIPT_RE.search(orig_html)
118:     if not m:
119:         raise RuntimeError("未在 dist/index.html 中找到主 <script> 块")
120:     script = m.group(2)
121: 
122:     if variant == "prob_weighted":
123:         script = freeze_profile_functions(script, variant)
124:         new_choose = """function choose(head, prevTone) {
125:   var pool = cands(head, G.allowTone ? 0 : prevTone);
126:   if (!pool.length) return -1;
127:   var total = 0, weights = new Array(pool.length), lastPos = -1;
128:   for (var i = 0; i < pool.length; i++) {
129:     var w = G.rem[DB.ends[pool[i]] >> 3];
130:     if (!(w > 0)) w = 0;
131:     else lastPos = pool[i];
132:     weights[i] = w;
133:     total += w;
134:   }
135:   if (total <= 0) {
136:     return pool[Math.floor(Math.random() * pool.length)];
137:   }
138:   var r = Math.random() * total;
139:   for (var j = 0; j < pool.length; j++) {
140:     if (weights[j] > 0) {
141:       if (r < weights[j]) return pool[j];
142:       r -= weights[j];
143:     }
144:   }
145:   return lastPos >= 0 ? lastPos : pool[pool.length - 1];
146: }"""
147:         script = replace_js_func(script, "choose", new_choose, variant)
148: 
149:     elif variant == "prob_greedy":
150:         script = freeze_profile_functions(script, variant)
151:         new_choose = """function choose(head, prevTone) {
152:   var pool = cands(head, G.allowTone ? 0 : prevTone);
153:   if (!pool.length) return -1;
154:   var maxW = -1, best = [];
155:   for (var i = 0; i < pool.length; i++) {
156:     var id = pool[i];
157:     var w = G.rem[DB.ends[id] >> 3];
158:     if (!(w > 0)) w = 0;
159:     if (w > maxW) {
160:       maxW = w;
161:       best = [id];
162:     } else if (w === maxW) {
163:       best.push(id);
164:     }
165:   }
166:   return best[Math.floor(Math.random() * best.length)];
167: }"""
168:         script = replace_js_func(script, "choose", new_choose, variant)
169: 
170:     elif variant == "static_freq":
171:         script = freeze_profile_functions(script, variant)
172:         # 保留 scoreStudy 与 choose（含常用度分级、commonOut、easyOut、natural、多样性惩罚、ramp/press/relax 及 3 槽 RP 防复读），
173:         # 但 PF 永久保持 newProfile() 空对象，skillBias/playerFit/pfKnows/pfSeen 恒为 0。
174: 
175:     else:
176:         raise ValueError(f"未知变体: {variant}")
177: 
178:     return orig_html[:m.start(2)] + script + orig_html[m.end(2):]
179: 
180: 
181: def verify_invariants(orig_html: str, variants: dict[str, Path]) -> None:
182:     orig_bundle = BUNDLE_RE.search(orig_html)
183:     orig_script = MAIN_SCRIPT_RE.search(orig_html)
184:     assert orig_bundle and orig_script
185:     orig_prefix = orig_html[:orig_script.start(2)]
186:     orig_suffix = orig_html[orig_script.end(2):]
187:     assert "setTimeout(function () { botTimer = 0; botTurn(); }, 220);" in orig_script.group(2)
188: 
189:     for name, path in variants.items():
190:         txt = path.read_text(encoding="utf-8")
191:         bm = BUNDLE_RE.search(txt)
192:         sm = MAIN_SCRIPT_RE.search(txt)
193:         assert bm and sm, f"{name}: 缺少 bundle 或主 script"
194:         assert bm.group(2) == orig_bundle.group(2), f"{name}: bundle 与 dist/index.html 不一致"
195:         assert txt[:sm.start(2)] == orig_prefix, f"{name}: DOM/CSS/bundle 前缀与 dist/index.html 不一致"
196:         assert txt[sm.end(2):] == orig_suffix, f"{name}: 后缀与 dist/index.html 不一致"
197:         assert "setTimeout(function () { botTimer = 0; botTurn(); }, 220);" in sm.group(2), f"{name}: botTimer 被改动"
198: 
199: 
```
