# Lessons table `reh_loop_1228d` (generated 2026-12-28T06:14:41; do not edit by hand)

Computed by `ops/r2_learn.py` from the files of the batches r1, learn_reh_1228. Rule: amendment 2026-12-28d. **TEST table: it holds a test batch and must not be taken by a real batch.** 
Every row is a fact from a file. A lesson is a hypothesis for the next round, not a verdict. "Similar ideas failed" is still no reason to reject an idea (mentor rule 2).

## Mechanisms tried

| mechanism tag | ideas | kept by the cap | built by the mentor | in the lot | cards confirmed / refuted / inconclusive |
|---|---|---|---|---|---|
| wedge self-locking | 16 | 4 | 4 | 3 | 0 / 1 / 1 |
| posterior lip or hook | 2 | 2 | 2 | 1 | 0 / 1 / 0 |
| suction or sealing | 1 | 1 | 1 | 1 | 0 / 0 / 1 |
| curvature interlock | 3 | 3 | 3 | 0 | 0 / 0 / 0 |
| directional compliance | 2 | 2 | 2 | 1 | 0 / 0 / 0 |
| load-path steering | 1 | 1 | 1 | 0 | 0 / 0 / 0 |

Crowded (at least 3 ideas and one third of the tagged ideas of the real batches): wedge self-locking.
Never tried (tags of the taxonomy without an idea): elastic expansion preload, conforming seat, auxetic expansion, friction area increase. Of these, a rewritten specification carries: conforming seat (see "Where the chain lost ideas"); no design with these tags was simulated.

## Card outcomes (design against its ablation twin, required friction at the loosened height)

- r1 B-01 (idea I-01, tag wedge self-locking): **inconclusive**; required friction 0.1477 against twin 0.1477, difference 0.0, floor 0.006. Mechanism: 靠單向自鎖的斜撐楔緊（sprag，像單向離合器）：斜撐腳的腳尖朝後上、後下斜出，支架一想後退，腳根就往腳尖正下方靠，撐腳想變高卻被兩塊骨頭擋住，正向力隨後推力一起增加；只要撐腳與骨面法線的夾角小於摩擦角（tanθ < μ），後推再大也只會夾得更緊而不會滑。
- r1 B-02 (idea I-03, tag wedge self-locking): **refuted**; required friction 0.1752 against twin 0.1417, difference 0.0335, floor 0.006. Lower bound: design yes, twin no. Mechanism: 硬料只在上下骨面凹窩的「後半坡」承重，那裡的骨間隙往後越來越窄（局部斜度與整體前窄後寬相反），所以骨頭夾得越緊，法向力往前的分量越大，像鳩尾斜面一樣擋住支架往後滑。
- r1 B-03 (idea I-08, tag posterior lip or hook): **refuted**; required friction 0.1721 against twin 0.1462, difference 0.025900000000000006, floor 0.006. Lower bound: design yes, twin yes. NOT DECIDED (the comparison rests on a lower bound): no lesson line. Mechanism: 支架後段上下各有一道圓緩的硬凸脊，卡在骨面後緣前方的淺凹裡，要往後滑就得先把兩節骨頭撐開爬過後緣，所以脖子壓得越緊，擋住它的力越大（靠斜面的幾何抵擋，不只靠摩擦）。
- r1 B-04 (idea I-10, tag suction or sealing): **inconclusive**; required friction 0.1335 against twin 0.1337, difference -0.00020000000000000573, floor 0.006. Lower bound: design yes, twin no. Mechanism: 上下表面各有一條由內外兩圈軟唇圍成的封閉環形淺槽，脖子每次受壓就擠出槽內體液、放鬆時軟唇回彈形成負壓，讓支架在原有的骨頭夾持摩擦之外，多一份不依賴受壓大小的貼附力來抵抗向後滑。

Of the 2 cards the score calls confirmed or refuted, 1 are not decided when lower bounds are respected (r1 B-03).

## Where the chain lost ideas

- r1 I-11: the tag changed in the rewrite (curvature interlock -> conforming seat); the design was not a candidate of the lot.
- r1 I-16: the tag changed in the rewrite (curvature interlock -> load-path steering); the design was not a candidate of the lot.
- learn_reh_1228 I-10: the tag changed in the rewrite (posterior lip or hook -> load-path steering); the design was not a candidate of the lot.

## Grammar requests (what the Design Grammar could not express)

- (asked 2x, in 2 batch(es): r1, learn_reh_1228) mid-height primitive. Last wording: mid-height primitive: distance from the mid-surface or height as a fraction of the local column height (I-02, I-06)
- (asked 2x, in 2 batch(es): r1, learn_reh_1228) surface offset relative to the endplate. Last wording: surface offset relative to the endplate: protruding or independently curved faces with free height (I-01, I-02, I-06)
- (asked 2x, in 2 batch(es): r1, learn_reh_1228) automatic printing supports below a recessed frame, reported separately from the design's contact area. Last wording: automatic printing supports below a recessed frame, reported separately from the design's contact area (I-09, I-10)
- (asked 2x, in 2 batch(es): r1, learn_reh_1228) contact between parts of the cage. Last wording: contact between parts of the cage (overload stops, sliding pivots): a limit of the case builder, not of the grammar (I-10)
- (asked 1x, in 1 batch(es): r1) inclined strut primitive with an angle. Last wording: inclined strut primitive with an angle (I-01 is a one-column step today; finer angles need a finer lattice)
- (asked 1x, in 1 batch(es): r1) fluid or negative pressure in a closed groove. Last wording: fluid or negative pressure in a closed groove: a limit of the platform (I-10)
- (asked 1x, in 1 batch(es): learn_reh_1228) contact surface on a recessed hard face that takes over after a given squeeze. Last wording: contact surface on a recessed hard face that takes over after a given squeeze (I-01, I-03, I-09, I-10): today a recessed face never touches the bone
- (asked 1x, in 1 batch(es): learn_reh_1228) leaning fin or strut primitive with an angle. Last wording: leaning fin or strut primitive with an angle (I-02, I-03, I-09 are column steps today; finer angles need a finer lattice)
- (asked 1x, in 1 batch(es): learn_reh_1228) build direction as an option of check s5. Last wording: build direction as an option of check S5 (I-01, I-09 and I-10 are meant to be printed on edge or on their side; the compiler builds along Z only)

## Rules of the archive (results/principles/features_2026-12-28.json, generated 2026-12-28)

- hard_frac against uh_flex: rank correlation at the same height 0.57 (90 % interval [0.24, 0.74]); by family {'axial_mix': nan, 'radial_interleave': 0.65, 'radial_mix': nan}
- post_hard_frac against uh_flex: rank correlation at the same height 0.57 (90 % interval [0.28, 0.75]); by family {'axial_mix': nan, 'radial_interleave': 0.65, 'radial_mix': nan}
- ant_hard_frac against uh_flex: rank correlation at the same height 0.57 (90 % interval [0.24, 0.74]); by family {'axial_mix': nan, 'radial_interleave': 0.65, 'radial_mix': nan}
- inner_hard_frac against uh_flex: rank correlation at the same height 0.57 (90 % interval [0.25, 0.73]); by family {'axial_mix': nan, 'radial_interleave': 0.65, 'radial_mix': nan}
- soft_volume_frac against uh_flex: rank correlation at the same height -0.51 (90 % interval [-0.71, -0.12]); by family {'axial_mix': 0.61, 'radial_interleave': -0.65, 'radial_mix': nan}
- defl_100N_over_d against post_ext: rank correlation at the same height 0.45 (90 % interval [0.17, 0.65]); by family {'axial_mix': 0.78, 'radial_interleave': 0.42, 'radial_mix': 0.66}
- face_hard_frac against uh_flex: rank correlation at the same height 0.45 (90 % interval [0.19, 0.63]); by family {'axial_mix': nan, 'radial_interleave': 0.51, 'radial_mix': nan}
- log_k_face against post_ext: rank correlation at the same height -0.42 (90 % interval [-0.61, -0.16]); by family {'axial_mix': -0.83, 'radial_interleave': -0.46, 'radial_mix': -0.61}
- stiff_centre_x_mm against uh_flex: rank correlation at the same height -0.4 (90 % interval [-0.66, -0.15]); by family {'axial_mix': -0.6, 'radial_interleave': -0.43, 'radial_mix': 0.03}
- core_hard_frac against uh_flex: rank correlation at the same height 0.37 (90 % interval [0.03, 0.58]); by family {'axial_mix': nan, 'radial_interleave': 0.56, 'radial_mix': nan}
- hp_E_hard against post_ext: rank correlation at the same height -0.35 (90 % interval [-0.53, -0.04]); by family {'axial_mix': 0.34, 'radial_interleave': -0.44, 'radial_mix': -0.6}
- log_k_axial against post_ext: rank correlation at the same height -0.33 (90 % interval [-0.52, -0.12]); by family {'axial_mix': -0.8, 'radial_interleave': -0.34, 'radial_mix': -0.6}
- log_k_bend against post_ext: rank correlation at the same height -0.33 (90 % interval [-0.48, -0.11]); by family {'axial_mix': -0.8, 'radial_interleave': -0.34, 'radial_mix': -0.6}
- log_post_ant_stiffness against mu_req: rank correlation at the same height 0.33 (90 % interval [0.06, 0.6]); by family {'axial_mix': 0.73, 'radial_interleave': 0.22, 'radial_mix': 0.44}

## Quick estimator

- newest validation file: results/surrogate/validation_2026-12-26.json (date 2026-12-26, 159 rows, 140 design groups; 26 cases left out for want of a gene vector). a design without a gene vector is left out of the estimator: the grammar designs of the idea chain and of the random control do not teach it; their results reach the next round by this table only
- batch r1: 26 of its 36 cases are left out of the estimator.

## Limits

- a card outcome rests on one pair (design against twin) from tied screening at the loosened height
- a provisional score may change: its rows and lines carry the mark
- archive rules are correlations inside a family
- a batch without a score marker gives process facts only
- a card whose difference is not decided because a value is a lower bound (a window of the case did not reach its evaluation moment) is listed with a mark and gives no lesson line; the mark is computed here from the table the score read, the stored score is not changed
- "never tried" is counted by the tag of the idea; a tag that only a rewritten specification carries is named beside the list
- no language model wrote or judged a row of this table; the mechanism tag of an idea is the label a blind tagger process gave it

---

# 課本表 `reh_loop_1228d`（2026-12-28T06:14:41 自動產生；不要手改）

由 `ops/r2_learn.py` 從批次 r1、learn_reh_1228 的檔案算出。規則：修訂 2026-12-28d。**測試用的表：裡面有測試批次，正式批次不可以取用。**
每一列都是檔案裡的事實。課本裡的每一條都是下一輪要檢驗的假設，不是判決。「類似的點子失敗過」仍然不是退回點子的理由（指導者規則 2）。

## 試過的機制

| 機制標籤 | 點子數 | 通過同類上限 | 指導者寫成規格 | 進入抽籤名單 | 實驗卡 成立／被推翻／沒有結論 |
|---|---|---|---|---|---|
| wedge self-locking | 16 | 4 | 4 | 3 | 0 / 1 / 1 |
| posterior lip or hook | 2 | 2 | 2 | 1 | 0 / 1 / 0 |
| suction or sealing | 1 | 1 | 1 | 1 | 0 / 0 / 1 |
| curvature interlock | 3 | 3 | 3 | 0 | 0 / 0 / 0 |
| directional compliance | 2 | 2 | 2 | 1 | 0 / 0 / 0 |
| load-path steering | 1 | 1 | 1 | 0 | 0 / 0 / 0 |

太擠的機制（正式批次裡至少 3 個點子、且佔有標籤點子的三分之一以上）：wedge self-locking。
還沒有人提過的機制（分類表裡沒有任何點子的標籤）：elastic expansion preload、conforming seat、auxetic expansion、friction area increase。其中有改寫後的規格帶著這些標籤：conforming seat（見「點子在哪一步被擋下」）；帶這些標籤的設計都沒有模擬過。

## 實驗卡結果（設計對上拿掉機制的對照設計，鬆配合高度下的所需摩擦係數）

- r1 B-01（點子 I-01，標籤 wedge self-locking）：**沒有結論**；所需摩擦係數 0.1477，對照設計 0.1477，差 0.0，門檻 0.006。機制：靠單向自鎖的斜撐楔緊（sprag，像單向離合器）：斜撐腳的腳尖朝後上、後下斜出，支架一想後退，腳根就往腳尖正下方靠，撐腳想變高卻被兩塊骨頭擋住，正向力隨後推力一起增加；只要撐腳與骨面法線的夾角小於摩擦角（tanθ < μ），後推再大也只會夾得更緊而不會滑。
- r1 B-02（點子 I-03，標籤 wedge self-locking）：**被推翻**；所需摩擦係數 0.1752，對照設計 0.1417，差 0.0335，門檻 0.006。下限值：設計是、對照設計否。機制：硬料只在上下骨面凹窩的「後半坡」承重，那裡的骨間隙往後越來越窄（局部斜度與整體前窄後寬相反），所以骨頭夾得越緊，法向力往前的分量越大，像鳩尾斜面一樣擋住支架往後滑。
- r1 B-03（點子 I-08，標籤 posterior lip or hook）：**被推翻**；所需摩擦係數 0.1721，對照設計 0.1462，差 0.025900000000000006，門檻 0.006。下限值：設計是、對照設計是。沒有定論（比較建立在下限值上）：不產生線索。機制：支架後段上下各有一道圓緩的硬凸脊，卡在骨面後緣前方的淺凹裡，要往後滑就得先把兩節骨頭撐開爬過後緣，所以脖子壓得越緊，擋住它的力越大（靠斜面的幾何抵擋，不只靠摩擦）。
- r1 B-04（點子 I-10，標籤 suction or sealing）：**沒有結論**；所需摩擦係數 0.1335，對照設計 0.1337，差 -0.00020000000000000573，門檻 0.006。下限值：設計是、對照設計否。機制：上下表面各有一條由內外兩圈軟唇圍成的封閉環形淺槽，脖子每次受壓就擠出槽內體液、放鬆時軟唇回彈形成負壓，讓支架在原有的骨頭夾持摩擦之外，多一份不依賴受壓大小的貼附力來抵抗向後滑。

計分程式判為成立或被推翻的 2 張實驗卡裡，把下限值算進去之後有 1 張沒有定論（r1 B-03）。

## 點子在哪一步被擋下

- r1 I-11：改寫後標籤變了（curvature interlock -> conforming seat），沒有進入抽籤名單。
- r1 I-16：改寫後標籤變了（curvature interlock -> load-path steering），沒有進入抽籤名單。
- learn_reh_1228 I-10：改寫後標籤變了（posterior lip or hook -> load-path steering），沒有進入抽籤名單。

## 設計文法的擴充要求（文法還表達不了的東西）

- （提出 2 次，2 個批次：r1、learn_reh_1228）mid-height primitive。最近一次的寫法：mid-height primitive: distance from the mid-surface or height as a fraction of the local column height (I-02, I-06)
- （提出 2 次，2 個批次：r1、learn_reh_1228）surface offset relative to the endplate。最近一次的寫法：surface offset relative to the endplate: protruding or independently curved faces with free height (I-01, I-02, I-06)
- （提出 2 次，2 個批次：r1、learn_reh_1228）automatic printing supports below a recessed frame, reported separately from the design's contact area。最近一次的寫法：automatic printing supports below a recessed frame, reported separately from the design's contact area (I-09, I-10)
- （提出 2 次，2 個批次：r1、learn_reh_1228）contact between parts of the cage。最近一次的寫法：contact between parts of the cage (overload stops, sliding pivots): a limit of the case builder, not of the grammar (I-10)
- （提出 1 次，1 個批次：r1）inclined strut primitive with an angle。最近一次的寫法：inclined strut primitive with an angle (I-01 is a one-column step today; finer angles need a finer lattice)
- （提出 1 次，1 個批次：r1）fluid or negative pressure in a closed groove。最近一次的寫法：fluid or negative pressure in a closed groove: a limit of the platform (I-10)
- （提出 1 次，1 個批次：learn_reh_1228）contact surface on a recessed hard face that takes over after a given squeeze。最近一次的寫法：contact surface on a recessed hard face that takes over after a given squeeze (I-01, I-03, I-09, I-10): today a recessed face never touches the bone
- （提出 1 次，1 個批次：learn_reh_1228）leaning fin or strut primitive with an angle。最近一次的寫法：leaning fin or strut primitive with an angle (I-02, I-03, I-09 are column steps today; finer angles need a finer lattice)
- （提出 1 次，1 個批次：learn_reh_1228）build direction as an option of check s5。最近一次的寫法：build direction as an option of check S5 (I-01, I-09 and I-10 are meant to be printed on edge or on their side; the compiler builds along Z only)

## 舊設計的規律（results/principles/features_2026-12-28.json，2026-12-28 產生）

- 同一撐高量下，硬料比例越大，屈曲的位移越大（等級相關 0.57，90 % 區間 [0.24, 0.74]；各家族 {'axial_mix': nan, 'radial_interleave': 0.65, 'radial_mix': nan}）
- 同一撐高量下，後方硬料比例越大，屈曲的位移越大（等級相關 0.57，90 % 區間 [0.28, 0.75]；各家族 {'axial_mix': nan, 'radial_interleave': 0.65, 'radial_mix': nan}）
- 同一撐高量下，前方硬料比例越大，屈曲的位移越大（等級相關 0.57，90 % 區間 [0.24, 0.74]；各家族 {'axial_mix': nan, 'radial_interleave': 0.65, 'radial_mix': nan}）
- 同一撐高量下，靠窗側硬料比例越大，屈曲的位移越大（等級相關 0.57，90 % 區間 [0.25, 0.73]；各家族 {'axial_mix': nan, 'radial_interleave': 0.65, 'radial_mix': nan}）
- 同一撐高量下，軟料體積比例越大，屈曲的位移越小（等級相關 -0.51，90 % 區間 [-0.71, -0.12]；各家族 {'axial_mix': 0.61, 'radial_interleave': -0.65, 'radial_mix': nan}）
- 同一撐高量下，100 牛頓下高度損失佔撐高量的比例越大，後伸的後方位移越大（等級相關 0.45，90 % 區間 [0.17, 0.65]；各家族 {'axial_mix': 0.78, 'radial_interleave': 0.42, 'radial_mix': 0.66}）
- 同一撐高量下，接觸面硬料比例越大，屈曲的位移越大（等級相關 0.45，90 % 區間 [0.19, 0.63]；各家族 {'axial_mix': nan, 'radial_interleave': 0.51, 'radial_mix': nan}）
- 同一撐高量下，接觸面附近剛度越大，後伸的後方位移越小（等級相關 -0.42，90 % 區間 [-0.61, -0.16]；各家族 {'axial_mix': -0.83, 'radial_interleave': -0.46, 'radial_mix': -0.61}）
- 同一撐高量下，剛度中心的前後位置越大，屈曲的位移越小（等級相關 -0.4，90 % 區間 [-0.66, -0.15]；各家族 {'axial_mix': -0.6, 'radial_interleave': -0.43, 'radial_mix': 0.03}）
- 同一撐高量下，核心硬料比例越大，屈曲的位移越大（等級相關 0.37，90 % 區間 [0.03, 0.58]；各家族 {'axial_mix': nan, 'radial_interleave': 0.56, 'radial_mix': nan}）
- 同一撐高量下，硬料模數越大，後伸的後方位移越小（等級相關 -0.35，90 % 區間 [-0.53, -0.04]；各家族 {'axial_mix': 0.34, 'radial_interleave': -0.44, 'radial_mix': -0.6}）
- 同一撐高量下，整體軸向剛度越大，後伸的後方位移越小（等級相關 -0.33，90 % 區間 [-0.52, -0.12]；各家族 {'axial_mix': -0.8, 'radial_interleave': -0.34, 'radial_mix': -0.6}）
- 同一撐高量下，抗彎剛度越大，後伸的後方位移越小（等級相關 -0.33，90 % 區間 [-0.48, -0.11]；各家族 {'axial_mix': -0.8, 'radial_interleave': -0.34, 'radial_mix': -0.6}）
- 同一撐高量下，後方對前方剛度比越大，所需摩擦係數越大（等級相關 0.33，90 % 區間 [0.06, 0.6]；各家族 {'axial_mix': 0.73, 'radial_interleave': 0.22, 'radial_mix': 0.44}）

## 快速估計器

- 最新的驗證檔：results/surrogate/validation_2026-12-26.json（2026-12-26，159 筆、140 組設計；26 個案例因為沒有基因向量而沒有放進去）。沒有基因向量的設計不在估計器裡：點子鏈與隨機對照的文法設計教不到它，它們的結果只經由這張表傳到下一輪。
- 批次 r1：36 個案例裡有 26 個不在估計器裡。

## 限制

- 一張實驗卡的結果只來自一組對照（設計對上對照設計），而且是鬆配合高度下的黏合篩選。
- 暫定計分可能更正：相關的列與句子都有標記。
- 舊設計的規律是同一家族內的相關，不是因果。
- 沒有計分標記的批次只提供流程事實。
- 有一個值是下限值（該案例有視窗沒有到達評估點）而使差值方向沒有定論的實驗卡會標出來，而且不產生線索；這個標記是本程式從計分所讀的表算出來的，已存的計分不改。
- 「還沒有人提過」是照點子的標籤算的；只出現在改寫後規格上的標籤列在名單旁邊。
- 這張表沒有任何一列是語言模型寫的或判的；點子的機制標籤是一個看不到作者的標籤程序給的。
