# GPUFE_V12 的預先註冊

寫成時間：2026-12-14 18:35 (+0800)。**本檔在跑任何會產生結論的運算之前寫完並 commit。**

## 問題與為什麼要問
計畫的 V12：方塊受一個固定的切向力（低於摩擦極限）時，應該黏住不動；保持得再久、切成幾步算，都不該漂移。
這一項直接關係「會不會滑出」：如果求解器自己會一步一步往前爬，籠體的滑移量就會被算大。
計畫的現況欄寫「未過：0.9 μN 下 0.03–0.06 mm」，並寫了修法（回映錨點，Wriggers 2006）。今天把修法做成選項 `friction_anchor='return_map'`（預設不動），要正式考一次：預設過不過、選項過不過。

## 資料與構築（事先寫死）
程式 `gpufe/verify/v12_stick_hold.py`（commit 52a9fa4；門檻 `TOL=0.01` mm、增量數 `NS=(10, 20, 40)` 寫在程式裡）。
算例取自驗證者角色的方塊算例（`work/agents/verifier/v07_stick_creep.py` 的 `write`）：上塊（E_up）壓在固定的下塊上，μ 0.3，自動懲罰係數；頂上一片剛性板用力控制，正向力 Fn、切向力 T = ratio × μ × Fn；靜態步。
兩種載重歷程：`hold`（t 0.5 起切向力固定到 t 1）與 `cycle`（切向力開、關三次，最後保持）。每種各用 10、20、40 個增量算。
四份報告（Fn 6 N；開發與驗證者以前用的是 4 N，gpufe 沒有算過 6 N）：
- `reg_E10_r05`：`E=10 ratio=0.5 Fn=6`
- `reg_E10_r09`：`E=10 ratio=0.9 Fn=6`
- `reg_E650_r05`：`E=650 ratio=0.5 Fn=6`
- `reg_E650_r09`：`E=650 ratio=0.9 Fn=6`
gpufe 的四個支線：`shipped`（全部出廠預設）；`narrow`（`res_abs='deck'`、`contact_delta=1e-5`）；`rmap`（出廠預設加 `friction_anchor='return_map'`）；`rmap_narrow`（`narrow` 加同一個選項）。
執行：`gpufe/verify/regrun.sh`，GPU 0，`OMP_NUM_THREADS=2`；名字 `v12_reg_E10_r05`、`v12_reg_E10_r09`、`v12_reg_E650_r05`、`v12_reg_E650_r09`（各跑一次），最後 `v12_read`
（`v12_stick_hold.py read reg reg_E10_r05 reg_E10_r09 reg_E650_r05 reg_E650_r09`）。

## 讀數（事先寫死）
x = 剛性板沿切向力方向的位置。
- `drift` = x(1.0) − x(0.5)（hold 歷程的保持段）。
- `ratchet` = x(0.9) − x(0.5)（cycle 歷程第三次加到滿載對第一次）；`hold` = x(1.0) − x(0.9)。
- `spread_over_n` = hold 歷程的 x(1.0) 在三種增量數之間的最大差。
一個支線在一份報告上「過」= 六個運算都收斂到 t = 1，所有 |drift|、|ratchet|、|hold| ≤ 0.01 mm，且 spread_over_n ≤ 0.01 mm。有運算沒收斂記「算不出」。
支線判定 = 四份報告都過才是過；有一份算不出就是算不出。
整份註冊的判定 = `shipped` 支線。其他三支各自列出，寫明設定。
「與增量數無關」的數字門檻（spread ≤ 0.01 mm）是我定的：計畫只寫「與增量數無關」，沒有給數字；取和漂移門檻同一個值。

## 尺規驗證（七關）
**V1 量綱**：位移差（mm）對位移門檻（mm）。同一種量。彈性位移不算在內（drift 是保持段的差）。
**V2 虛無非退化**：沒有虛無分布。讀數不是恆為 0：FEBio 4 在同樣的算例上 drift 是 0.002 到 0.46 mm（事實表）。
**V3 虛無形狀**：不適用（差值對固定門檻，沒有分母）。
**V4 可達性**：可達。開發算例（E 10、0.9、Fn 4）上打開選項的 drift 是 0.0005 mm 以下。門檻 0.01 mm 是平台既有的（NUM-13）。
**V5 可比性**：比較對象是「黏著不動」這個精確答案，不是 FEBio。FEBio 的數字只列出。
**V6 複合分數**：不適用。
**V7 尺度對比**：已知可偵測的效應：開發算例上預設算法的 drift 0.026 到 0.077 mm（門檻的 2.6 到 7.7 倍）。差距小於 0.001 mm（門檻的十分之一）不解讀。

## 閘門與判準（對照不過就作廢，提前結束、不看主結果）
- 五個名字都要結束碼 0。
- 對照（這支程式看得出漂移嗎）：FEBio 4 在 `reg_E10_r05` 的 hold 歷程 drift 要重現事實表（0.114、0.228、0.456 mm，差 0.001 以內）。不重現就整份作廢。
- 為什麼不拿 FEBio 當閘門：FEBio 4 沒開 stick-memory 時每個增量重新取錨點，本來就會漂（`results/gpufe_verify/v2/v17h_block_slip_onset.json`）；`E=10 ratio=0.9 Fn=6` 這一組它自己算不完（事實表）。真值是「不動」。
- 預設路徑沒有被這個選項改到：五個 gate 全過；兩個可逐位元重現的算例與註冊的 `v07_T_a`、`v07_F_a` 逐位元相同（`results/gpufe_verify/v2/v07_repeat_dev_v12_T.json`、`v07_repeat_dev_v12_F.json`）。

## 背景一致性（這個預測要對得上誰）
- docs/GPUFE_VERIFICATION_PLAN.md：相容。計畫寫現行算法在 0.9 μN 下漂 0.03 到 0.06 mm，並指定回映錨點為修法。
- results/gpufe_verify/v2/v12_dev_E10_r09b.json：相容。開發算例（Fn 4）預設漂 0.026 到 0.077 mm，選項 0.0005 mm 以下。
- results/gpufe_verify/v2/GPUFE_V11_CONCLUSION_AUDIT.md：相容。V11 考的是「一直滑」，V12 考的是「黏住」；選項打開後滑動比值仍在 1 % 內（`results/gpufe_verify/v2/v11_dev_rmap_f.json`，開發）。
- results/gpufe_verify/v2/v17h_block_slip_onset.json：相容。FEBio 每個增量重取錨點的行為已經記錄過。

## 事先預測（對錯都記）
這些預測來自開發算例（Fn 4、E 10、0.9），不是獨立的。
1. 整份判定：不通過（`shipped` 在 `reg_E10_r09` 不過，drift 0.02 到 0.10 mm，隨增量數變大）。
2. `shipped` 在 E 650 的兩份報告上過（硬的方塊幾乎不局部滑動），在 `reg_E10_r05` 也過。
3. `narrow` 與 `shipped` 同方向（E10、0.9 不過）。
4. `rmap` 與 `rmap_narrow` 四份報告都過：|drift|、|ratchet|、|hold| ≤ 0.001 mm，spread ≤ 0.001 mm。
5. 所有運算都收斂到 t = 1。

## 不可以用來說的話
- 不能把 `rmap` 支線的「過」記成項目通過：項目判定只看出廠預設。要不要把選項改成預設是負責人的決定；改預設等於 V11 與 gate 要用新預設重新確認。
- 不能說「正式算例的滑移量被高估了 X」：這是小方塊、靜態步、力控制。正式算例是動態步；現行算法在正式算例上漂多少，沒有量。
- 不能說「FEBio 會漂所以平台的判定錯」：正式的 FEBio 算例有開 stick-memory；這裡的 FEBio 沒開。
- 不能說這是獨立驗證：算例與開發算例同一類，只換了正向力與硬度。
- 不能改預設、不能動門檻。限制 R04 與能力標籤不變。

## 輸出
- `results/gpufe_verify/v2/v12_reg_E10_r05.json`、`v12_reg_E10_r09.json`、`v12_reg_E650_r05.json`、`v12_reg_E650_r09.json`、`v12_reg_readout.json`
- 紀錄檔 `results/gpufe_verify/v2/logs/v12_*`
- 結論稽核 `results/gpufe_verify/v2/GPUFE_V12_CONCLUSION_AUDIT.md`
