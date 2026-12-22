# R2IO 的預先註冊

寫成時間：2026-12-23 03:40 (+0800)。**本檔在跑任何會產生結論的運算之前寫完並 commit。**

## 問題與為什麼要問
第二輪設計演化（docs/ROUND2_ARCHITECTURE.md）的程式今天全部接起來了。PI 2026-12-23 要確認的只有一件事：
**一個設計，從「設計描述」到「讀數紀錄」，能不能只靠程式指令走完兩種求解器（FEBio + cuDSS、gpufe），而且求解以外的輸入輸出步驟很快？**
這是平台的接線測試，不是任何設計的結論。不問哪個設計比較好，也不問 gpufe 準不準（那是 gpufe 驗證計畫的事）。

## 資料與構築（事先寫死）
- **第一段 L1（不新增 FEBio 運算）**：2026-12-11 已跑完的煙霧測試窗口輸入檔，平台 `human_study/al_v2/pilot_smokeGrN/p901/w_extension/case.feb`（設計 smoke_A，design-A 家族，撐高 0.8 mm，伸展窗口）。
  - FEBio 那一邊：不重跑。它的讀數紀錄 `results/round2/eval/io_check_1223/p901_extension_febio_cudss.json` 已在今天 03:2x 開發 `ops/r2_eval.py` 時讀出（讀出 4.3 秒），所以它是開發用，不是保留資料。
  - gpufe 那一邊：只啟動一次。`ops/r2_start.sh r2g_io_p901 2 gpufe bash ops/r2_gpufe_lane.sh <卡> io_check_1223 human_study/al_v2/pilot_smokeGrN/p901:extension`，標籤 `r2_io_check_1223_p901_extension`，時間上限 3600 秒，2 執行緒。gpufe 從沒算過這份輸入檔。
- **第二段 L2（新設計）**：設計 io_R01 = 格網文法的隨機抽樣（`ops/grammar_random.py`，種子 7，第一個），由幾何編譯器 `ops/geom_compile.py` 產生；設計檔 `work/round2/io_check_1223/io_R01.design.json`，材料 E_hard 600 MPa、E_soft 6 MPa、theta 0.3，測試編號 p911（0.8 mm）。
  - 集合：已登記的測試類別 `pilot_smokeG`（置入）與 `pilot_smokeGrN`（窗口）。p9NN 是測試編號，不進第二輪的集合，也不進判定鏈。
  - FEBio + cuDSS：`h63_new_design_runner.py build`（編譯、h14、R17、h24）→ `h63 launch --go`（`ops/r2_lane.sh fric`：置入 6 執行緒，從 t 3.5 存檔建窗口，只跑伸展窗口 `R2_WINDOWS=extension`）→ `ops/r2_eval.py read --backend febio_cudss`。每一步只啟動一次。
  - gpufe：FEBio 置入結束後，同一份 `pilot_smokeGrN/p911/w_extension/case.feb` 交給 `ops/r2_gpufe_lane.sh`（只啟動一次，上限 3600 秒），再 `ops/r2_eval.py gpufe-case` 與 `read --backend gpufe`。
  - p912（0.5 mm）只建檔、過關卡，不跑。黏死篩選檔（`build-tied`）只建檔、過關卡，不跑。
- gpufe 的程式版本：`gpufe/solver.py`、`gpufe/contact.py` 目前帶有 gpufe 線未 commit 的修改。跑道在啟動紀錄裡寫下每個 gpufe 檔的 sha256；這次的 gpufe 結果**不對應任何一個 commit**。gpufe 若在求解程式裡停掉，只記錄、不除錯。
- 讀數程式兩邊相同：`methods/e04_dislocation.py` 加上 `ops/fric_compare.py` 的 `at_intact_rom()`（由 `ops/r2_eval.py` 取用）。

## 讀數（事先寫死）
- **R1 走完與否**（每段、每個求解器）：規定的指令鏈有沒有產生一份讀數紀錄（格式 `r2-eval-1`），中間有沒有任何手動步驟（手改輸入檔、手搬輸出檔、手改程式後重跑）。
- **R2 格式一致**：同一個窗口，gpufe 紀錄與 FEBio 紀錄的最上層欄位集合相同，`readout` 裡的欄位集合相同。
- **R3 輸入輸出耗時**（秒；不含求解、不含等核心或等卡）：
  - 設計 → 可發射輸入檔（`h63 build`，每個案例）：目標 ≤ 60 秒。
  - 存檔 → 窗口輸入檔（`h47 build`）：目標 ≤ 120 秒。
  - 輸出 → 讀數紀錄（`r2_eval.py read`，每個窗口、每個求解器）：目標 ≤ 30 秒。
  - gpufe 輸出 → 案例資料夾（`gpufe-case`）：目標 ≤ 10 秒。
- **只報告、不判定**：兩個求解器的求解時間；兩邊讀數（後向位移 post_mm、水平位移 u_h_mm）的差。

## 尺規驗證（七關）
（逐關回答如下）

**V1 量綱**：R1、R2 是「有沒有、一不一樣」，R3 是秒。問題問的是「能不能走完、輸入輸出快不快」，同一種量。
**V2 虛無非退化**：對照是一個必須判否的輸入：`r2_eval.py read` 讀一個沒有輸出檔的資料夾，狀態必須不是 `read`。若它也回報 `read`，R1 就沒有鑑別力。
**V3 虛無形狀**：不適用。沒有分布，也沒有比值；每一項是單一次量測。
**V4 可達性**：開發時量到的值：`h63 build` 每案例 28–30 秒；`read` 4.3 秒。所以門檻可達。門檻的來由：求解本身至少數分鐘（gpufe 窗口 6–17 分、FEBio 置入約 37 分），輸入輸出每步 ≤ 2 分鐘就不是瓶頸；門檻不是由這次結果反推。
**V5 可比性**：兩個求解器讀同一份 `case.feb`。但 FEBio 的窗口是從存檔接續（約 2 分鐘），gpufe 是從 t 0 算到 t 4.0。兩個求解時間不是同一件事，**不相除、不報速度比**。能相比的 FEBio 時間是「置入 + 窗口」。
**V6 複合分數**：不適用（沒有加權和）。
**V7 尺度對比**：耗時量測的雜訊約數秒（NAS 讀檔、Python 啟動）。兩個耗時相差小於 5 秒不解讀。

## 閘門與判準（對照不過就作廢，提前結束、不看主結果）
- 閘門 1：`ops/r2_score.py selftest`、`ops/r2_ideation.py selftest`、`ops/r2_round.py selftest` 與平台 `tests/property/test_x10_compiled_mesh_gate.py`、`test_x7_case_ids.py`、`test_x8_tied_stage.py` 全過。
- 閘門 2：V2 的對照判否。
- 閘門 3：p911 在登記過的測試集合裡 R17 通過、h24 通過。不過就不發射 FEBio；L2 判「未接通」並寫明卡在哪一關。
- 逐格判定（段 × 求解器）：
  - **走完**：R1 產生紀錄、狀態為 `read`、零手動步驟。
  - **求解未完成**：指令鏈都執行了，但求解器沒有算到窗口終點（紀錄的狀態會寫明）。這是求解器的事，不是接線的事，單獨列出。
  - **卡住**：某個輸入輸出步驟失敗或需要手動。
- 總判定：
  - **接通**：四格（L1 gpufe、L1 FEBio 既有、L2 FEBio、L2 gpufe）都「走完」，R2 相同，R3 每項達標。
  - **部分接通**：沒有任何一格「卡住」，但有一格「求解未完成」或有一項 R3 超標；逐項列出。
  - **未接通**：有任何一格「卡住」。
- 每個啟動只做一次。跑完之後若為了讓它過而改程式，那一格要寫成「修改後重跑」，不能當成第一次的結果。

## 背景一致性（這個預測要對得上誰）
逐項一行：出處（或檔案路徑）寫在前面，接一個冒號，再寫判定「相容」「矛盾」「待定」之一，然後說明。
- `docs/ROUND2_ARCHITECTURE.md`：相容。本次測的就是該文件的「設計 → 編譯 → 求解 → 程式讀數」這條線，只測接線。
- `results/gpufe_verify/v2/GPUFE_V19_CONCLUSION_AUDIT.md`：相容。V19 已顯示判定程式讀得懂 gpufe 的輸出資料夾；本次的 gpufe 讀出依賴同一個輸出格式。
- `results/gpufe_verify/v2/GPUFE_V21A_CONCLUSION_AUDIT.md`：相容。那一步比的是滑動量差；本次不比準確度，兩邊讀數的差只列出。
- `docs/GPUFE_VERIFICATION_PLAN.md`：相容。限制 R04（gpufe 不用於排名或判定）維持；本次結果不解除它。
- `ops/r2_gpufe_lane.sh`：待定。已知新設計的黏死輸入檔在 gpufe 會發散（驗證項目 V5／V6），所以本次只用摩擦窗口輸入檔；編譯網格的摩擦窗口 gpufe 從沒算過，能不能算完是未知。
- `ops/geom_compile.py`：矛盾。平台待決第 43 題 (b) 記載「編譯網格過不了 h24 發射關卡」。處理：今天 h24 加了編譯網格的重建比對（平台 `tests/property/test_x10_compiled_mesh_gate.py`）；本次 L2 是編譯網格第一次經過關卡後真的交給 FEBio。

## 事先預測（對錯都記）
- L1 gpufe 走完：80 %（家族設計的摩擦伸展窗口，之前三份保留輸入都算完）。
- L2 FEBio 走完：70 %（隨機抽樣的編譯網格從沒進過 FEBio；置入可能不收斂）。
- L2 gpufe 走完（前提是 L2 FEBio 產生了窗口輸入檔）：55 %。
- R3 每項達標：85 %。最可能超標的是 `h47 build`（要讀 NAS 上的存檔時較慢；本次在 /raid 上）。
- 總判定最可能是「部分接通」（約 50 %），其次「接通」（約 40 %）。

## 不可以用來說的話
- 不能說 gpufe 比 FEBio 快幾倍：FEBio 的窗口時間是從存檔接續，gpufe 是從頭算。不報速度比。
- 不能把 gpufe 的讀數拿來排名或判定任何設計（R04）。兩邊讀數的差不解讀成哪一邊準。
- 不能說 io_R01 是好設計或壞設計：它是隨機抽樣，用的是測試編號，讀數紀錄裡的篩選標籤不是判定。
- 不能說「第二輪已開始」：本次沒有啟動第一輪的任何案例。
- 不能說角色鏈（naive、tagger、senior、mentor）的品質已驗證：自我測試用的是替身程式，真實的角色程式只做最小樣本。
- 黏死篩選這條線只測到「建檔 + 過關卡」，沒有跑；不能說黏死篩選的輸入輸出已走完。

## 輸出
`results/round2/eval/io_check_1223/`（讀數紀錄）、`work/round2/io_check_1223/`（設計檔、gpufe 跑道紀錄與時間標記）、`results/gpufe_verify/v2/v20_window_r2_io_check_1223_*.json`、`results/round2/R2IO_timing.json`、`results/round2/R2IO_CONCLUSION_AUDIT.md`。
