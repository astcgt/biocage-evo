# R2IO 結論稽核

**稽核時間**：2026-12-23 05:52 (+0800)
**對應預先註冊**：results/round2/R2IO_PREREGISTRATION.md
**判定**：不通過

（本專案的判定詞彙沒有「接通／部分接通／未接通」。對應：預先註冊的「未接通」寫成「不通過」，「部分接通」是「灰區」，「接通」是「通過」。
本檔的判定依**第一次嘗試**。修正後重讀的狀態另外寫，標成「修改後重跑」。）

## 結論句

R2IO 依事先寫死的規則，第一次嘗試判「未接通」：五格裡有一格卡住。卡住的是 L2b 的 FEBio 讀數步驟；讀數指令拿到案例資料夾 `p913`，它要的是窗口資料夾 `p913/w_extension`。回合驅動程式 `ops/r2_round.py` 的讀數步驟有同一個錯，已修正並加上自我測試。
修改後重跑的狀態是「部分接通」：家族設計 p901 與編譯網格設計 p913 都從設計檔走到兩種求解器（FEBio + cuDSS、gpufe）的讀數紀錄，兩邊紀錄的欄位相同，輸入輸出每一步 3.7 到 32.2 秒、都在目標內。
隨機抽樣的編譯網格設計 p911 在 FEBio 的置入沒有算完（26 分鐘只到 t 2.406，目標 3.5）；這一格是「求解未完成」，所以最好也只到「部分接通」。

## 一、方法

- 器材量的物理量：(1) 規定的指令鏈有沒有產生一份格式 `r2-eval-1`、狀態 `read` 的讀數紀錄（有／沒有）；(2) 兩個求解器的紀錄欄位集合是否相同（相同／不同）；(3) 每個輸入輸出步驟的耗時（秒）。
- 真值／比較對象的物理量：(1)(2) 的比較對象是預先註冊寫死的「走完」定義與欄位相同的要求；(3) 的比較對象是預先註冊寫死的目標秒數（60、120、30、10 秒）。
- 同一種物理量嗎：是
- 若否，合法的統計量是：不適用

## 二、資料

**非統計結論**：每一項是單一次量測（有沒有紀錄、欄位同不同、幾秒），直接對照事先寫死的定義與目標；沒有比值，也沒有分母可以退化。

- 樣本數：n = 3 個設計（p901 家族設計、p911 隨機抽樣的編譯網格、p913 手寫規格的編譯網格），各一個撐高（0.8 mm）、一個窗口（伸展）。五格：L1 gpufe、L1 FEBio（既有的運算，開發時已讀出）、L2 FEBio、L2b FEBio、L2b gpufe。
- 覆蓋度：只有伸展窗口、只有摩擦流程。黏死篩選流程只建檔過關卡、沒有跑。0.5 mm 案例（p912）只建檔過關卡、沒有跑。編譯網格設計走到兩邊讀數的只有一個（p913）。

## 三、背景

- 這個結論必須與下列先前結果／文獻相容：
  - `docs/ROUND2_ARCHITECTURE.md`：相容。本次測的是該文件「設計 → 編譯 → 求解 → 程式讀數」這條線的接線；沒有動架構。
  - `results/gpufe_verify/v2/GPUFE_V19_CONCLUSION_AUDIT.md`：相容。V19 顯示判定程式讀得懂 gpufe 的輸出資料夾；本次兩個 gpufe 窗口都由同一支讀數程式讀出。
  - `results/gpufe_verify/v2/GPUFE_V21A_CONCLUSION_AUDIT.md`：相容。本次兩邊後向位移的差是 0.026 mm（p901）與 0.0075 mm（p913），與 V21A 的終點差（0.013 到 0.036 mm）同一個量級；本次只列出、不判定。
  - `docs/GPUFE_VERIFICATION_PLAN.md`：相容。限制 R04（gpufe 不用於排名或判定）維持；本次沒有任何一項解除它。
  - `ops/r2_gpufe_lane.sh`：相容。註冊時這一項是「待定」（gpufe 沒算過編譯網格的摩擦窗口）；p913 的伸展窗口 gpufe 算到終點（一個例子）。
  - `ops/geom_compile.py`：矛盾。平台待決第 43 題 (b) 記載「編譯網格過不了 h24 發射關卡」。處理：h24 在 2026-12-23 加了編譯網格的重建比對（平台 commit 65e392e5，測試 `tests/property/test_x10_compiled_mesh_gate.py`）；p911、p912、p913 都通過關卡，p913 交給 FEBio 算完。第 43 題 (b) 的文字要等負責人看過這個改動再改（列在新的待決題）。
  - `ops/r2_round.py`：矛盾。自我測試通過，但它的讀數步驟把案例資料夾交給讀數程式，真的窗口會讀不出來；自我測試沒有蓋到這一步。處理：本次發現後修正，加上檢查 `read_step_gives_the_window_folder`，並用真的 p913 窗口跑過修正後的步驟（讀數與手動指令的讀數相同）。

## 四、邏輯

1. 閘門 1：三支自我測試與平台三個測試檔全過 → 可以開始（證據：results/round2/score_selftest.json、results/round2/ideation_selftest.json、results/round2/round_selftest.json；其中 round_selftest.json 是 05:52 修正讀數步驟之後重跑的版本，啟動前的版本在 commit 822e02d）
2. 閘門 2：讀數程式讀一個沒有結果檔的資料夾，狀態是 `not_finished`，不是 `read` → 「走完」有鑑別力（證據：results/round2/round_selftest.json 的 read_step_gives_the_window_folder；啟動前的同一個對照只留在暫存區，沒有留檔）
3. 閘門 3：p911、p912、p913 在登記過的測試集合 `pilot_smokeG` 裡 R17 通過、h24 通過 → 可以發射（證據：results/round2/R2IO_timing.json 的 io_steps 第一項所指的兩份執行器報告）
4. L1 gpufe：p901 伸展窗口只啟動一次，gpufe 算到終點（327 秒），紀錄狀態 `read`，沒有手動步驟 → 走完（證據：results/round2/eval/io_check_1223/p901_extension_gpufe.json、work/round2/io_check_1223/gpufe_lane_log.txt）
5. L1 FEBio：既有運算的紀錄狀態 `read`（開發時讀出，不是保留資料）→ 走完（證據：results/round2/eval/io_check_1223/p901_extension_febio_cudss.json）
6. L2 FEBio：p911 的置入 04:05 啟動，04:31 停在 t 約 2.406（每個增量 1e-4 到 6e-4），沒有到 t 3.5 → 求解未完成；沒有窗口輸入檔，所以 L2 gpufe 沒有啟動（證據：results/round2/R2IO_PREREGISTRATION_AMENDMENT_1.md、results/round2/R2IO_timing.json）
7. L2b FEBio 的求解：p913 置入正常結束（3188.8 秒），窗口輸入檔建好並通過關卡（30.6 秒），伸展窗口正常結束（261.3 秒，有效）→ 求解與建檔都完成（證據：results/round2/R2IO_timing.json、results/round2/eval/io_check_1223/p913_extension_febio_cudss.json 的 provenance）
8. L2b FEBio 的讀數：第一次讀出的狀態是 `read_error`，因為指令給的是案例資料夾 → 依註冊「某個輸入輸出步驟失敗」，這一格第一次是卡住 → 總判定「未接通」（證據：results/round2/eval/io_check_1223/p913_extension_febio_cudss.first_attempt_wrong_folder.json）
9. 修改後重跑：同一支讀數程式（兩份紀錄裡 `ops/r2_eval.py` 的 sha256 相同）、改給窗口資料夾，狀態 `read` → 讀數程式本身沒有改；錯在給它的資料夾（證據：results/round2/eval/io_check_1223/p913_extension_febio_cudss.json）
10. 同一個錯在回合驅動程式裡：`ops/r2_round.py` 的讀數步驟也給案例資料夾 → 這是接線的缺陷，不只是打錯指令；修正後的步驟用真的 p913 窗口跑過，讀數與第 9 步相同（證據：results/round2/eval/io_check_1223/p913_extension_febio_cudss.driver_read_after_fix.json、results/round2/round_selftest.json）
11. L2b gpufe：同一份窗口輸入檔只啟動一次，gpufe 算到終點（544 秒），紀錄狀態 `read`，沒有手動步驟 → 走完（證據：results/round2/eval/io_check_1223/p913_extension_gpufe.json、results/gpufe_verify/v2/v20_window_r2_io_check_1223_p913_extension.json）
12. R2：p901 與 p913 兩個窗口，兩邊紀錄的最上層欄位集合相同、`readout` 欄位集合相同 → 格式一致（證據：results/round2/R2IO_timing.json 的 format_check）
13. R3：建檔 29.5、31.5、32.2 秒（目標 60）；窗口建檔 30.6 秒（目標 120）；讀數 FEBio 3.7 到 4.3 秒、gpufe 11.1 與 13.1 秒（目標 30）；gpufe 輸出整理不超過約 1 秒（目標 10）→ 每項達標（證據：results/round2/R2IO_timing.json 的 io_steps）
14. 修改後重跑的狀態：沒有一格卡住；L2 FEBio 是求解未完成 → 「部分接通」。L2b 兩格（重跑後）都走完 → 依修訂 1 可以多說「一個編譯網格的設計已從設計檔走到兩種求解器的讀數紀錄」，但要帶「讀數是第二次」這個註記（證據：results/round2/R2IO_PREREGISTRATION_AMENDMENT_1.md）

與註冊不同的地方（都照實列）：
- p911 用 4 執行緒，不是 6（別的跑道已佔 28，4 才放得進 32 核上限）。第一次用執行器的 `--go` 啟動，在等核心時我自己停掉，改用印出的指令啟動（修訂 1 已記）。
- p911 的時限先寫 05:35，後來依量到的速度在 04:31 提前停（修訂 1 已記）。兩種停法的判定相同。
- p913 的置入用 6 執行緒；它的窗口用 4 執行緒、換到 6 號卡。
- p913 的跑道在置入開始時比平台主線的 C 跑道（04:18 起等核心）先拿到核心，而我在共用排程器的保留當時只是排隊中。之後我在「窗口建好、窗口還沒啟動」之間停掉自己的跑道，讓 C 跑道先拿核心，再用同一支跑道程式接著跑。這是排程上的手動介入，不是輸入輸出步驟；沒有手改任何輸入檔或輸出檔。
- 4 號卡在 p913 置入期間與別的運算共用，帳號在 32 執行緒上限；置入的 3188.8 秒不是乾淨的牆鐘時間。
- 啟動前的閘門 2 對照與完整測試的輸出只留在暫存區。

事先預測的對錯：L1 gpufe 走完（80 %）→ 對。L2 FEBio 走完（70 %）→ 錯，置入沒有算完。L2 gpufe（55 %，有條件）→ 沒有測到。R3 每項達標（85 %）→ 對。L2b FEBio 走完（80 %）→ 求解算完，但讀數第一次失敗。L2b gpufe 走完（65 %）→ 對。總判定預測「部分接通」（50 %）→ 第一次嘗試是「未接通」，比預測差；重跑後是「部分接通」。

## 五、尺度

- 本效應：輸入輸出步驟的耗時 3.7 到 32.2 秒；離目標最近的一項是 `h63 build` 32.2 秒對 60 秒，差 27.8 秒。
- 同批資料裡已知可偵測的效應：5 秒（預先註冊 V7：耗時量測的雜訊，NAS 讀檔與 Python 啟動）。
- 比值：5.6（27.8 秒 ÷ 5 秒）。最小的餘裕也是雜訊的 5 倍以上，所以「R3 每項達標」不是雜訊造成的。相對地，求解時間是 261 到 3189 秒，輸入輸出加起來約 70 到 80 秒（建檔 32、窗口建檔 31、讀數 4 到 13），不是瓶頸。

**參照已驗證**：這個參照是耗時量測的雜訊，不是一個效應。同一步驟重複量的差在本次資料裡看得到，而且小於 5 秒：三個案例的 `h63 build` 是 29.5、31.5、32.2 秒（全距 2.7 秒）；同一個 p913 窗口讀兩次是 4.0 與 3.7 秒（差 0.3 秒）。所以 5 秒是偏保守的雜訊上限；餘裕比它大是這一項想看到的結果，不是參照退化。

## 六、不能宣稱

- 不能說「第一次就接通」：讀數步驟第一次失敗，驅動程式有同一個錯。修正後的驅動程式讀數步驟只在一個真的窗口上跑過一次。
- 不能說整個回合驅動程式（`init` 到 `score`）已在真的運算上走完：只有建檔、跑道、讀數各自跑過；`pump`、`gpufe`、`score` 這幾步串起來只有自我測試（替身資料）。
- 不能說 gpufe 比 FEBio 快幾倍：FEBio 的窗口從存檔接續，gpufe 從頭算；p913 的 FEBio 置入時間又不乾淨。不報速度比。
- 不能把 gpufe 的讀數拿來排名或判定任何設計（R04）。兩邊讀數的差（0.026、0.0075 mm）不解讀成哪一邊準。
- 不能說 io_R01、io_C02 是好設計或壞設計：兩個都用測試編號，紀錄裡的篩選標籤（grey、within_limits）不是判定。
- 不能從 io_R01 一個例子說「格網文法的設計多半算不動」，也不能從 io_C02 一個例子說「算得動」。
- 不能說「第二輪已開始」：沒有啟動第一輪的任何案例。
- 不能說角色鏈（naive、tagger、senior、mentor）的品質已驗證：自我測試用替身程式；真實的角色程式只跑過 naive 與 tagger 各一次。
- 黏死篩選這條線只測到「建檔 + 過關卡」，沒有跑；不能說它的輸入輸出已走完。
- 本次的 gpufe 結果不對應任何一個 commit（`gpufe/solver.py`、`gpufe/contact.py` 有別的工作線未 commit 的修改；啟動紀錄裡有每個檔的 sha256）。

## 補記（2026-12-23 06:1x，判定不變）

- 修正後的驅動程式讀數步驟又多跑了兩個真的窗口：2026-12-11 煙霧測試案例 p901 的伸展與屈曲窗口（開發性質的讀出，不是保留資料）。兩個都讀得出來；伸展的讀數與 03:2x 的紀錄相同。所以「只在一個真的窗口上跑過」改成「三個窗口（p913 伸展、p901 伸展與屈曲）」。紀錄：results/round2/eval/io_check_1223/p901_extension_febio_cudss.driver_read_dev.json、results/round2/eval/io_check_1223/p901_flexion_febio_cudss.driver_read_dev.json。
- FEBio 跑道的紀錄（p911 的停止、讓 C 跑道先跑、各個啟動時間）原本只在平台的一個不進版控的紀錄檔。現在複製一份在 work/round2/io_check_1223/febio_lane_log.txt，另一份放在歸檔的集合資料夾裡。
- 全專案盤點把修訂 1 當成一份獨立的預先註冊，所以另寫了 results/round2/R2IO_CONCLUSION_AUDIT_AMENDMENT_1.md（只管 L2b 那一段，內容以本檔為準）。
- 第五段「參照已驗證」那一行是我自己的宣告；檢查工具把它標成「人工覆核」，沒有替我確認。
- 本檔開頭的稽核時間 05:52 是建立範本的時刻；內容是在 05:5x 讀完紀錄之後填的。

## 補記二（2026-12-23 07:2x，判定不變；更正第六段最後一條）

- 第六段寫「本次的 gpufe 結果不對應任何一個 commit」。這句只對 p901 那一次成立。我把兩份啟動紀錄裡的檔案 sha256 逐一和 commit 比過：
  - p901（03:52 啟動）：`gpufe/contact.py` 與 commit 4295325（04:01）不同，`gpufe/solver.py`、`gpufe/contact.py` 與更早的 859ad6d 不同 → 不對應任何一個 commit。
  - p913（05:38 啟動）：16 個 gpufe 檔全部與 commit add0f3c（05:20）相同 → **對應 add0f3c**。05:41 的 commit 9b2a8bc 改了 `gpufe/newton.py` 與 `gpufe/verify/v20_window.py`，那時 p913 的行程已經載入完畢（啟動紀錄的雜湊是載入前算的）。
- 證據：work/round2/io_check_1223/markers/gpufe_p901_extension.started、work/round2/io_check_1223/markers/gpufe_p913_extension.started。
- 這一項不影響任何一格的判定；它只改「gpufe 用的是哪一版程式」的說法。


## 補記三（2026-12-23 10:48，判定不變；更正「置入時間」的說法，稽核發現 D-20261223-41）
- 錯在哪裡：第四段第 7 點與第四段末的「p913 置入 3188.8 秒」，寫的是**整個啟動步驟**的時間，不是置入的時間。這一步在置入結束後，還在置入資料夾裡多跑了兩個窗口（平台 `scripts/5_compute/h31_split_run.py`；環境變數與摩擦版執行檔都符合時它不會跳過）。
- 正確的數字（取自置入紀錄檔的「Total elapsed time」一行）：p913 置入 660.3 秒（約 11 分鐘），其後資料夾內兩個窗口 2528.5 秒，整步 3188.8 秒。p901（2026-12-11 的運算）置入 580.0 秒，整步 2236.2 秒。預先註冊 V4 寫的「FEBio 置入約 37 分」同樣是整步；註冊檔已凍結，不改，在這裡更正。
- 對判定的影響：沒有。L2b 判的是「置入正常結束、窗口輸入檔建好、伸展窗口正常結束」，三件事都不靠這個秒數；R3 的四個時間（建檔、建窗口檔、讀出、gpufe 轉檔）都不含置入。V4 的理由（求解至少要數分鐘，所以每步 2 分鐘以內的輸入輸出不是瓶頸）在置入 10 到 11 分鐘時仍成立。
- 這個錯是獨立稽核查到的（平台 `human_study/qa/audits/QA_AUDIT_2026-12-23b.md`），不是我自己查到的。它連帶讓「置入上限 120 分鐘」的依據寫錯；更正在 `results/round2/prereg_amendment_2026-12-23b.json`。
- 證據：results/round2/R2IO_timing.json（鍵 insertion_step_s 與 insertion_s）、results/round2/prereg_amendment_2026-12-23b.json、results/round2/r2_lane_selftest_2026-12-23.json。
