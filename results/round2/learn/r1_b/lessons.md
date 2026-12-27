# Lessons table `r1_b` (generated 2026-12-28T05:40:15; do not edit by hand)

Computed by `ops/r2_learn.py` from the files of the batches r1. Rule: amendment 2026-12-28b. 
Every row is a fact from a file. A lesson is a hypothesis for the next round, not a verdict. "Similar ideas failed" is still no reason to reject an idea (mentor rule 2).

## Mechanisms tried

| mechanism tag | ideas | kept by the cap | built by the mentor | in the lot | cards confirmed / refuted / inconclusive |
|---|---|---|---|---|---|
| wedge self-locking | 11 | 2 | 2 | 2 | 0 / 1 / 1 |
| posterior lip or hook | 1 | 1 | 1 | 1 | 0 / 1 / 0 |
| suction or sealing | 1 | 1 | 1 | 1 | 0 / 0 / 1 |
| curvature interlock | 2 | 2 | 2 | 0 | 0 / 0 / 0 |

Crowded (at least 3 ideas and one third of the tagged ideas of the real batches): wedge self-locking.
Never tried (tags of the taxonomy without an idea): elastic expansion preload, conforming seat, auxetic expansion, directional compliance, load-path steering, friction area increase. Of these, a rewritten specification carries: conforming seat, load-path steering (see "Where the chain lost ideas"); no design with these tags was simulated.

## Card outcomes (design against its ablation twin, required friction at the loosened height)

- r1 B-01 (idea I-01, tag wedge self-locking): **inconclusive**; required friction 0.1477 against twin 0.1477, difference 0.0, floor 0.006. Mechanism: 靠單向自鎖的斜撐楔緊（sprag，像單向離合器）：斜撐腳的腳尖朝後上、後下斜出，支架一想後退，腳根就往腳尖正下方靠，撐腳想變高卻被兩塊骨頭擋住，正向力隨後推力一起增加；只要撐腳與骨面法線的夾角小於摩擦角（tanθ < μ），後推再大也只會夾得更緊而不會滑。
- r1 B-02 (idea I-03, tag wedge self-locking): **refuted**; required friction 0.1752 against twin 0.1417, difference 0.0335, floor 0.006. Mechanism: 硬料只在上下骨面凹窩的「後半坡」承重，那裡的骨間隙往後越來越窄（局部斜度與整體前窄後寬相反），所以骨頭夾得越緊，法向力往前的分量越大，像鳩尾斜面一樣擋住支架往後滑。
- r1 B-03 (idea I-08, tag posterior lip or hook): **refuted**; required friction 0.1721 against twin 0.1462, difference 0.025900000000000006, floor 0.006. Mechanism: 支架後段上下各有一道圓緩的硬凸脊，卡在骨面後緣前方的淺凹裡，要往後滑就得先把兩節骨頭撐開爬過後緣，所以脖子壓得越緊，擋住它的力越大（靠斜面的幾何抵擋，不只靠摩擦）。
- r1 B-04 (idea I-10, tag suction or sealing): **inconclusive**; required friction 0.1335 against twin 0.1337, difference -0.00020000000000000573, floor 0.006. Mechanism: 上下表面各有一條由內外兩圈軟唇圍成的封閉環形淺槽，脖子每次受壓就擠出槽內體液、放鬆時軟唇回彈形成負壓，讓支架在原有的骨頭夾持摩擦之外，多一份不依賴受壓大小的貼附力來抵抗向後滑。

## Where the chain lost ideas

- r1 I-11: the tag changed in the rewrite (curvature interlock -> conforming seat); the design was not a candidate of the lot.
- r1 I-16: the tag changed in the rewrite (curvature interlock -> load-path steering); the design was not a candidate of the lot.

## Grammar requests (what the Design Grammar could not express)

- (1x) mid-height primitive: distance from the mid-surface or height as a fraction of the local column height (I-11 uses six stepped slabs, I-01 fixed neck heights)
- (1x) inclined strut primitive with an angle (I-01 is a one-column step today; finer angles need a finer lattice)
- (1x) surface offset relative to the endplate: protruding or independently curved faces with free height (I-01, I-08, I-10, I-11)
- (1x) automatic printing supports below a recessed frame, reported separately from the design's contact area (I-16)
- (1x) contact between parts of the cage (hard stops, sliding pivots): a limit of the case builder, not of the grammar (I-01, I-11)
- (1x) fluid or negative pressure in a closed groove: a limit of the platform (I-10)

## Rules of the archive (results/principles/features_2026-11-18.json, generated 2026-11-18)

- log_k_face against post_ext: rank correlation at the same height -0.51 (90 % interval [-0.68, -0.31]); by family {'axial_mix': -0.87, 'radial_interleave': -0.1, 'radial_mix': -0.69}
- log_k_axial against post_ext: rank correlation at the same height -0.45 (90 % interval [-0.61, -0.3]); by family {'axial_mix': -0.86, 'radial_interleave': -0.1, 'radial_mix': -0.64}
- defl_100N_over_d against post_ext: rank correlation at the same height 0.45 (90 % interval [0.24, 0.63]); by family {'axial_mix': 0.84, 'radial_interleave': 0.05, 'radial_mix': 0.7}
- log_k_bend against post_ext: rank correlation at the same height -0.45 (90 % interval [-0.59, -0.3]); by family {'axial_mix': -0.86, 'radial_interleave': -0.1, 'radial_mix': -0.64}
- stiff_centre_x_mm against uh_flex: rank correlation at the same height -0.35 (90 % interval [-0.56, -0.06]); by family {'axial_mix': -0.61, 'radial_interleave': -0.26, 'radial_mix': -0.13}
- log_k_face against uh_flex: rank correlation at the same height -0.31 (90 % interval [-0.53, -0.1]); by family {'axial_mix': -0.73, 'radial_interleave': -0.04, 'radial_mix': -0.23}

## Quick estimator

- newest validation file: results/surrogate/validation_2026-12-26.json (date 2026-12-26, 159 rows, 140 design groups; 26 cases left out for want of a gene vector). a design without a gene vector is left out of the estimator: the grammar designs of the idea chain and of the random control do not teach it; their results reach the next round by this table only
- batch r1: 26 of its 36 cases are left out of the estimator.

## Limits

- a card outcome rests on one pair (design against twin) from tied screening at the loosened height
- a provisional score may change: its rows and lines carry the mark
- archive rules are correlations inside a family
- a batch without a score marker gives process facts only
- a card with a window still short of the target after the last retarget pass (a lower bound) is listed with a mark and gives no lesson line
- "never tried" is counted by the tag of the idea; a tag that only a rewritten specification carries is named beside the list
- no language model wrote or judged a row of this table; the mechanism tag of an idea is the label a blind tagger process gave it

---

# 課本表 `r1_b`（2026-12-28T05:40:15 自動產生；不要手改）

由 `ops/r2_learn.py` 從批次 r1 的檔案算出。規則：修訂 2026-12-28b。
每一列都是檔案裡的事實。課本裡的每一條都是下一輪要檢驗的假設，不是判決。「類似的點子失敗過」仍然不是退回點子的理由（指導者規則 2）。

## 試過的機制

| 機制標籤 | 點子數 | 通過同類上限 | 指導者寫成規格 | 進入抽籤名單 | 實驗卡 成立／被推翻／沒有結論 |
|---|---|---|---|---|---|
| wedge self-locking | 11 | 2 | 2 | 2 | 0 / 1 / 1 |
| posterior lip or hook | 1 | 1 | 1 | 1 | 0 / 1 / 0 |
| suction or sealing | 1 | 1 | 1 | 1 | 0 / 0 / 1 |
| curvature interlock | 2 | 2 | 2 | 0 | 0 / 0 / 0 |

太擠的機制（正式批次裡至少 3 個點子、且佔有標籤點子的三分之一以上）：wedge self-locking。
還沒有人提過的機制（分類表裡沒有任何點子的標籤）：elastic expansion preload、conforming seat、auxetic expansion、directional compliance、load-path steering、friction area increase。其中有改寫後的規格帶著這些標籤：conforming seat、load-path steering（見「點子在哪一步被擋下」）；帶這些標籤的設計都沒有模擬過。

## 實驗卡結果（設計對上拿掉機制的對照設計，鬆配合高度下的所需摩擦係數）

- r1 B-01（點子 I-01，標籤 wedge self-locking）：**沒有結論**；所需摩擦係數 0.1477，對照設計 0.1477，差 0.0，門檻 0.006。機制：靠單向自鎖的斜撐楔緊（sprag，像單向離合器）：斜撐腳的腳尖朝後上、後下斜出，支架一想後退，腳根就往腳尖正下方靠，撐腳想變高卻被兩塊骨頭擋住，正向力隨後推力一起增加；只要撐腳與骨面法線的夾角小於摩擦角（tanθ < μ），後推再大也只會夾得更緊而不會滑。
- r1 B-02（點子 I-03，標籤 wedge self-locking）：**被推翻**；所需摩擦係數 0.1752，對照設計 0.1417，差 0.0335，門檻 0.006。機制：硬料只在上下骨面凹窩的「後半坡」承重，那裡的骨間隙往後越來越窄（局部斜度與整體前窄後寬相反），所以骨頭夾得越緊，法向力往前的分量越大，像鳩尾斜面一樣擋住支架往後滑。
- r1 B-03（點子 I-08，標籤 posterior lip or hook）：**被推翻**；所需摩擦係數 0.1721，對照設計 0.1462，差 0.025900000000000006，門檻 0.006。機制：支架後段上下各有一道圓緩的硬凸脊，卡在骨面後緣前方的淺凹裡，要往後滑就得先把兩節骨頭撐開爬過後緣，所以脖子壓得越緊，擋住它的力越大（靠斜面的幾何抵擋，不只靠摩擦）。
- r1 B-04（點子 I-10，標籤 suction or sealing）：**沒有結論**；所需摩擦係數 0.1335，對照設計 0.1337，差 -0.00020000000000000573，門檻 0.006。機制：上下表面各有一條由內外兩圈軟唇圍成的封閉環形淺槽，脖子每次受壓就擠出槽內體液、放鬆時軟唇回彈形成負壓，讓支架在原有的骨頭夾持摩擦之外，多一份不依賴受壓大小的貼附力來抵抗向後滑。

## 點子在哪一步被擋下

- r1 I-11：改寫後標籤變了（curvature interlock -> conforming seat），沒有進入抽籤名單。
- r1 I-16：改寫後標籤變了（curvature interlock -> load-path steering），沒有進入抽籤名單。

## 設計文法的擴充要求（文法還表達不了的東西）

- （1 次）mid-height primitive: distance from the mid-surface or height as a fraction of the local column height (I-11 uses six stepped slabs, I-01 fixed neck heights)
- （1 次）inclined strut primitive with an angle (I-01 is a one-column step today; finer angles need a finer lattice)
- （1 次）surface offset relative to the endplate: protruding or independently curved faces with free height (I-01, I-08, I-10, I-11)
- （1 次）automatic printing supports below a recessed frame, reported separately from the design's contact area (I-16)
- （1 次）contact between parts of the cage (hard stops, sliding pivots): a limit of the case builder, not of the grammar (I-01, I-11)
- （1 次）fluid or negative pressure in a closed groove: a limit of the platform (I-10)

## 舊設計的規律（results/principles/features_2026-11-18.json，2026-11-18 產生）

- 同一撐高量下，接觸面附近剛度越大，後伸的後方位移越小（等級相關 -0.51，90 % 區間 [-0.68, -0.31]；各家族 {'axial_mix': -0.87, 'radial_interleave': -0.1, 'radial_mix': -0.69}）
- 同一撐高量下，整體軸向剛度越大，後伸的後方位移越小（等級相關 -0.45，90 % 區間 [-0.61, -0.3]；各家族 {'axial_mix': -0.86, 'radial_interleave': -0.1, 'radial_mix': -0.64}）
- 同一撐高量下，100 牛頓下高度損失佔撐高量的比例越大，後伸的後方位移越大（等級相關 0.45，90 % 區間 [0.24, 0.63]；各家族 {'axial_mix': 0.84, 'radial_interleave': 0.05, 'radial_mix': 0.7}）
- 同一撐高量下，抗彎剛度越大，後伸的後方位移越小（等級相關 -0.45，90 % 區間 [-0.59, -0.3]；各家族 {'axial_mix': -0.86, 'radial_interleave': -0.1, 'radial_mix': -0.64}）
- 同一撐高量下，剛度中心的前後位置越大，屈曲的位移越小（等級相關 -0.35，90 % 區間 [-0.56, -0.06]；各家族 {'axial_mix': -0.61, 'radial_interleave': -0.26, 'radial_mix': -0.13}）
- 同一撐高量下，接觸面附近剛度越大，屈曲的位移越小（等級相關 -0.31，90 % 區間 [-0.53, -0.1]；各家族 {'axial_mix': -0.73, 'radial_interleave': -0.04, 'radial_mix': -0.23}）

## 快速估計器

- 最新的驗證檔：results/surrogate/validation_2026-12-26.json（2026-12-26，159 筆、140 組設計；26 個案例因為沒有基因向量而沒有放進去）。沒有基因向量的設計不在估計器裡：點子鏈與隨機對照的文法設計教不到它，它們的結果只經由這張表傳到下一輪。
- 批次 r1：36 個案例裡有 26 個不在估計器裡。

## 限制

- 一張實驗卡的結果只來自一組對照（設計對上對照設計），而且是鬆配合高度下的黏合篩選。
- 暫定計分可能更正：相關的列與句子都有標記。
- 舊設計的規律是同一家族內的相關，不是因果。
- 沒有計分標記的批次只提供流程事實。
- 最後一輪補跑之後視窗仍然沒有跑到目標的實驗卡（下限值）會標出來，而且不產生線索。
- 「還沒有人提過」是照點子的標籤算的；只出現在改寫後規格上的標籤列在名單旁邊。
- 這張表沒有任何一列是語言模型寫的或判的；點子的機制標籤是一個看不到作者的標籤程序給的。
