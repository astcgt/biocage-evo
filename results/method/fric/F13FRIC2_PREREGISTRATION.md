# F13FRIC2 的預先註冊

寫成時間：2026-12-23 10:38 (+0800)。**本檔在跑任何會產生結論的運算之前寫完並 commit。**

## 問題與為什麼要問
- 問題：F13FRIC 的四個設計（p048、p115、p003、p027）已經跑完的製程 G、摩擦係數 0.3 的運算，照現有的判定鏈讀進來之後，各自是什麼類別？讀法有沒有動到別的設計？
- 為什麼要再問一次：F13FRIC 的第一次讀數（2026-12-23 10:08 到 10:24）照它註冊的閘門 2 判「作廢」（results/method/fric/F13FRIC_CONCLUSION_AUDIT.md）。原因是閘門的參考檔過期：掃描時留存的 compare.json 寫於 12-18，而它抄欄位的黏死合併檔在 12-23 03:06 改過 p131 後伸（負責人第 72 題的規則）。那個閘門在沒有任何 F13FRIC 輸入時也會不過，所以它沒有回答「讀法有沒有動到別的設計」。
- **已經看過的東西（照實寫）**：作廢那次讀數印出的四行我看過：p048、p115 →[觀測]/cycles-not-run（摩擦通過、壓縮守住）；p003 → DESIGN/compression-under-friction；p027 類別不變；離開開放名單 1 個。所以這不是盲的讀數；本檔只把閘門 2 的參考基準換成有效的，其餘規則一個字不改。這也是為什麼「正式重讀」那一步要等負責人回覆待決第 88 題。
- 不跑 FEBio。四個設計的置入與窗口運算沿用 F13FRIC 的，不重跑。

## 資料與構築（事先寫死）
- 設計：p048、p115、p003、p027（與 F13FRIC 相同）。運算資料夾：平台 human_study/al_v2/pilot_mu03G、pilot_mu03GrN、pilot_mu03Grdt 裡這四個設計的資料夾（F13FRIC 跑道 12-23 01:52 到 09:59 寫出，之後沒有再動）。
- 起點狀態：判定鏈這次改寫的 16 個結果檔已還原成提交時的內容；compare.json、verdicts.json、comp_by_design_merged.json 與 results/method/fric/f13fric_before/ 的副本逐位元相同（程式啟動時核對 sha256，不同就拒絕）。
- 參考基準（新的）：用同一支 ops/fric_compare.py、同一批今天的輸入，把這四個設計在 pilot_mu03GrN、pilot_mu03Grdt 的窗口資料夾扣住（環境變數 FRIC_COMPARE_WITHHOLD），而且不給它 f13fric.json，在一個鏡像資料夾裡重算一份 compare.json 與 verdicts.json。這就是「沒有 F13FRIC 輸入時，今天的比較檔應該長什麼樣」。鏡像：平台 human_study/al_v2/gap_1208/f13fric2_mirror/（程式資料夾與黏死合併資料夾是連結，摩擦結果資料夾是逐檔複製、保留檔案時間）。
- 程式改動（都在本檔同一次提交，讀任何結果之前）：ops/fric_compare.py 加 7 行（FRIC_COMPARE_WITHHOLD；沒設時行為不變；設了而輸出資料夾是正式資料夾就拒絕執行）；新程式 ops/f13fric2_read.py（三步：reference、live、final，各只做一次）；平台 tests/property/test_x13_f13reread.py。
- 順序：(1) reference（不讀四個設計的任何 F13FRIC 窗口，不改任何正式結果檔；本檔提交後就做）；(2) 負責人回覆第 88 題之後才做 live（程式要求一個寫明回覆與日期的檔 results/method/fric/F13FRIC2_GO）；(3) ops/e07_batch.py 2、ops/replicate_agreement.py physio_fric5r physio_relGr pilot_mu03r pilot_mu03Gr、bash ops/verdict_chain.sh 2；(4) final。
- 沒有做的事：不改 F13FRIC 的任何紀錄（f13fric.json 的「作廢」照留）；不改窗口取用規則、評估點、門檻、類別規則。

## 讀數（事先寫死）
- 讀數程式不改：ops/fric_compare.py（評估點、後方與任意方向平移）、ops/fric_compression.py（真實摩擦下的壓縮：持續 ≤ 15 %、峰值 ≤ 25 %）、ops/collect_split.py（類別）。窗口取用規則與 F13FRIC 相同：全牛頓窗口有評估點就用它；沒有才用小窗口步窗口（清單來自 f13fric.json 的 small_step_windows，那是掃描步驟只看運算紀錄寫出的，與作廢無關）。
- 每個設計的結果 = 判定鏈跑完後它的類別；可能的結果與 F13FRIC 預先註冊所列相同（p048、p115：不合格／灰區／壓縮超限不合格／摩擦通過且壓縮守住 → [觀測]/cycles-not-run 仍開放／算不出類別不變；p003、p027：真實摩擦窗口可用且壓縮超限 → DESIGN/compression-under-friction，否則類別不變）。
- 研究層判定（與 F13FRIC 相同）：「通過」= 4 個設計裡至少 2 個離開開放名單（得到不合格、灰區或通過的類別）；「不通過」= 0 或 1 個；「作廢」= 閘門 2R 不過。個數與每個設計的類別直接報。
- 輸出：results/method/fric/f13fric2.json（三步各一段）、results/method/fric/f13fric2_ref/（參考檔）、results/method/fric/f13fric2_before/（live 之前的三個檔）。

## 尺規驗證（七關）
閘門是「逐欄完全相同」的規則，判定是計數規則，都不是統計檢定。

**V1 量綱**：讀數量的是什麼？跟問題問的是同一種量嗎？閘門 2R 比的是同一支程式、同一批輸入算出的兩份 compare.json 裡「四個設計以外」的每一列每一欄，以及 verdicts.json 的其他設計；兩邊是同一種東西，只差有沒有 F13FRIC 的窗口。這正是問題問的「讀法有沒有動到別的設計」。
**V2 虛無非退化**：虛無／對照的分布是否不是常數？不適用（不是統計檢定）。對照是參考檔本身；它對舊檔的差異會逐列列出（閘門 R）。
**V3 虛無形狀**：虛無分布的形狀（多峰？最大相鄰間隔 vs sd）；分母會不會被膨脹？不適用（沒有虛無分布）。分母事先寫死：其他設計的列全部都比（第一次讀數時是 705 列），不抽樣、不排除任何欄位。
**V4 可達性**：最壞情況下門檻有可能達到嗎？門檻由誰界定（不可循環）？差異 0 可以達到：參考檔與正式檔用同一支程式、同一份黏死合併檔（live 步驟核對合併檔的 sha256 與 reference 步驟時相同，不同就拒絕）。第一次讀數時其他設計的摩擦讀值欄 0 列不同，所以預期可達；這個預期來自作廢那次的事後檢查，照實寫在預測裡。門檻（差異 0）沿用 F13FRIC 註冊的文字，不是新訂的。
**V5 可比性**：被比較的各格條件相同嗎？相同：同一支 fric_compare.py（同一個 commit）、同樣的工作數、同一批讀值快取（逐檔複製、保留時間）；差別只有扣住的 8 個窗口資料夾與 f13fric.json。參考檔若在黏死合併檔之前寫成，程式拒絕（「參考檔比輸入舊」的檢查）。
**V6 複合分數**：若是加權和，各成分的變異是否被某一項主導？（不適用就寫不適用）不適用。
**V7 尺度對比**：已知可偵測的效應有多大？本次差距若小於它的多少比例就判為幅度不足？閘門沒有容許值：任何一欄差 1e-9 都不過（屬性測試用 1e-9 的改動確認抓得到）。摩擦讀值的不確定度 U = 0.031 毫米只用來描述四個設計的讀值，不用在閘門。

## 閘門與判準（對照不過就作廢，提前結束、不看主結果）
- 閘門 R（參考檔有效，reference 步驟）：參考檔與現在的正式 compare.json 相比，(a) 列的鍵完全相同（沒有多、沒有少）；(b) 有差的列只能差在 4 個黏死對照欄（tied_mu_squeeze、tied_slip_bound_mm、tied_translation_mm、tied_source），而且參考檔的值必須等於黏死合併檔算出的值；(c) 參考檔裡沒有任何一列來自這四個設計的 F13FRIC 窗口；(d) verdicts.json 與正式檔完全相同；(e) 參考檔比黏死合併檔新。任何一項不過 → 參考檔無效，不做 live，判「無法判定」，回報原因。
- 閘門 2R（讀法，live 步驟）：正式重跑 fric_compare.py 之後，四個設計以外的每一列與參考檔的同一列每一欄完全相同（差異 0），其他設計的判定完全相同。不過 →「作廢」：把改寫的結果檔還原，四個設計維持原狀，不再有第三次讀數（要再讀必須負責人另外決定）。
- live 之前的保護（任何一項不符就拒絕執行）：黏死合併檔的 sha256 與 reference 時相同；正式 compare.json 的 sha256 與 reference 時相同；F13FRIC2_GO 存在。
- 反向對照（事先寫死，已在自我測試與屬性測試裡）：其他設計的一列改 1e-9、少一列、多一列、判定改一個 → 閘門 2R 必須不過；拿第一次讀數那種過期的參考檔來比 → 閘門 2R 必須不過（不靠「不看黏死欄」過關）。
- 判定鏈跑完後另查一項（報告用，不是閘門）：其他設計的合併類別（comp_by_design_merged.json）有沒有任何一個改變；有就列出來並在結論稽核說明。

## 背景一致性（這個預測要對得上誰）
results/method/fric/F13FRIC_CONCLUSION_AUDIT.md：相容：第一次讀數作廢，原因是參考檔過期；本檔只換參考基準，並寫明已看過作廢那次的輸出。
results/method/fric/G56_CONCLUSION_AUDIT.md：相容：同一套窗口取用規則與判定鏈；G56 的 45 個設計不在這四個之內，閘門 2R 要求它們的列不變。
results/method/e10/CYC8G_CONCLUSION_AUDIT.md：相容：p131 黏死後伸來源的更換（evo 9f11b57）是閘門 R 預期會看到的唯一差異來源；p048、p115 若成為 cycles-not-run，是否做 8 圈要另寫預先註冊。
results/method/fric/MU03_DT_STEP_CONCLUSION_AUDIT.md：相容：小窗口步窗口可以當判定來源的依據（通過）沿用，不重新判定。

## 事先預測（對錯都記）
- P1（閘門 R）：參考檔對正式檔只有 6 列不同，全部是 p131 後伸的 4 個黏死欄；verdicts.json 相同。把握高（這就是作廢那次查到的原因）。若出現別的列，表示還有別的輸入在 12-18 之後變過，要先查清楚。
- P2（閘門 2R）：通過，其他設計 0 列不同。把握高；依據是作廢那次事後檢查「摩擦讀值欄 0 列不同」，不是獨立的預測。
- P3（類別）：與作廢那次印出的相同：p048、p115 →[觀測]/cycles-not-run；p003 → DESIGN/compression-under-friction；p027 不變。這不是預測，是已經看過的輸出；寫在這裡是為了事後核對有沒有不同（不同就表示兩次讀數之間有東西變了，要查）。
- P4（研究層）：離開開放名單 1 個（p003）→「不通過」。同上，已看過。
- P5：其他設計的合併類別 0 個改變。把握中高（作廢那次是 0 個）。

## 不可以用來說的話
- 不能說這是盲的讀數或獨立的重現：規則沒有改，但輸出在註冊前已經看過。
- 不能說 p048、p115「通過」：最多是「摩擦單次動作通過、8 圈沒跑」，仍在開放名單。
- 不能說 p003 的不合格來自滑出：它是真實摩擦下壓縮超過限值（負責人 2026-12-14 的規則），後方平移讀值只記錄。
- 不能說 p027 的設計合格或不合格：類別不變時它仍是窗口不穩定。
- 不能把 p003 小窗口步前屈窗口寫成求解器不收斂：它是被看門狗以停滯 45 分鐘停掉的。
- 不能說閘門 2R 通過證明讀數程式沒有任何錯：它只證明 F13FRIC 的輸入沒有改到其他設計的列與判定。
- 研究層「不通過」不是設計不通過：它說的是這批補算沒有讓至少 2 個設計離開開放名單。
- 摩擦係數 0.3 是採用值，沒有實驗數據。

## 輸出
- results/method/fric/f13fric2.json、results/method/fric/f13fric2_ref/、results/method/fric/f13fric2_before/（ops/f13fric2_read.py）。
- results/method/fric/F13FRIC2_CONCLUSION_AUDIT.md（postflight，通過檢查才說結論）。
- live 通過後判定鏈改寫的結果檔（verdicts.json、compare.json、合併類別、滑出總表等）才提交成正式結果。

## 補記 1（2026-12-23 11:36，live 步驟之前；負責人還沒有回覆待決第 88 題）
不改閘門 R、閘門 2R、判定規則、順序、預測。只補兩件本文沒有寫到的事。
- **live 步驟重新讀取窗口，不沿用作廢那次留下的中間檔。** 作廢的那次讀數（2026-12-23 10:09–10:24）在正式資料夾留下 47 個沒有進版本控制的逐窗口讀數檔（results/method/fric/ 的 *.e04.json 11 個、fric/e07/ 8 個、fric/compression_under_friction_cache/ 7 個、results/method/obs01/ 21 個），全部屬於 pilot_mu03GrN、pilot_mu03Grdt 兩個集合裡 p048、p115、p003、p027 的窗口。ops/fric_compare.py（第 66 行）與 ops/e07_batch.py（第 28 行）遇到已存在的檔會直接沿用。這 47 個檔在 2026-12-23 11:36 之前已經照原路徑移到 results/method/fric/f13fric_void_1223/results/method/…，清單在 f13fric_void_1223/byproduct_read_files_moved.txt。live 步驟因此會從 FEBio 的輸出檔重新讀這 11 個窗口。理由：作廢讀數的產物不當成重讀的輸入。移動之後，live 步驟守的兩個 sha256（黏死合併檔、正式 compare.json）與 reference 步驟的紀錄相同（已核對）。
- **「置入到 t 3.5 檔點」的依據。** F13FRIC 的讀數程式原本用「case.dmp 存在」判斷（稽核項目 D-20261223-71：分段案例每個分析步結束都會寫 case.dmp，檔案存在不能證明置入算完）。四個置入的求解紀錄 case.log 都以正常結束行收尾、最後一個收斂時間是 3.5（ops/f13fric_read.py 的 reached 指令，2026-12-23 11:36 之前核對，四個都成立）。本研究沿用這四個置入的依據是這項核對，不是 f13fric.json 裡的 checkpoint 欄；f13fric.json 的 insertion.normal 欄寫的是 false，是平台 h18 讀錯紀錄檔造成的（D-20261223-69），不採用。
- 這份補記寫在 live 步驟之前、結果未知的時候。先後由 commit 時間證明。
