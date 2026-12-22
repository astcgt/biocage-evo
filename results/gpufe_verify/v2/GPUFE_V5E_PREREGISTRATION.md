# GPUFE_V5E 的預先註冊

寫成時間：2026-12-22 23:25 (+0800)。**本檔在跑任何會產生結論的運算之前寫完並 commit。**

## 問題與為什麼要問
問題與 GPUFE_V5D 相同：**切線 K 是不是殘差的導數**（計畫項目 V5）。GPUFE_V5（Taylor 餘項）判「無法判定」；GPUFE_V5D（自動微分，不需步長）**作廢**：量法本身的第三個檢查，我寫了一個猜出來的範圍（1e-3 到 1e-2），最壞的種子超出上緣 3.4 %；而且我是先看到主結果、後核對檢查。
負責人 2026-12-22 對平台待決第 73 題的回答（總括回答「全都依照建議」）：(a) 另開新註冊，新名字、新種子、沒探測過的設計，第三個檢查改成不用猜範圍；(b) 新註冊通過後 V5 記「通過，附但書」；(c) 不需步長的量法可以和 Taylor 階並列當判準；(d) 預設不改。
直覺圖像：上次是「先看了成績，才發現尺的校正單有一格沒過」。這次把校正做成程式裡的一道門：門沒過，量主結果的程式不會啟動，所以不可能先看到成績。

## 資料與構築（事先寫死）
程式 `gpufe/verify/v05e_tangent_gate.py`（量法與判定函式沿用 `v05d_tangent_ad.py`，常數 `TOL=1e-8`、`CTL=1e-6`、`CTL_BAND=0.1`、`MIN_COVER=10` 不變；新常數 `G1=1e-12`、`G3=1e-8`、`G3_MIN=1e-6`）。
每個狀態、每個種子（方向 v 隨機，最大節點步長 1）：`all, frozen` = |K v + J v| ÷ |K v|（頂點法向固定在 x，**判定用**）；`all, exact`、`contact, frozen／exact`、`control` 同 GPUFE_V5D。
種子：31、32、33（V5D 用 21–23，開發用 0、5）。
**量法的門（名字 `v05e_reg_gate`，最先跑）**：
- 檢查 1：滑動小算例 `results/gpufe_verify/v2/runs/v15_reg_s035/case.feb`（t 0.9／迭代 2）每個種子 `all, frozen` < 1e-12。
- 檢查 2：同一狀態，植入 1e-6 的相對誤差，讀數是 1e-6（±10 %）。
- 檢查 3：無摩擦小算例 `runs/v05c_reg_fl/case.feb`（t 0.9／迭代 1），同一個狀態、同一個方向，算出廠的對稱化切線 K_s 與完整切線 K_g。讀數 d_s = |K_s v + J v| ÷ |K_s v| 要等於由兩個切線直接算出的差 p = |K_s v − K_g v| ÷ |K_s v|，|d_s − p| ≤ 1e-8；p < 1e-6 視為沒有東西可讀，門不過。這條式子對任何方向都成立，所以不用猜範圍。
- 門的結果寫在 `v05e_reg_gate.json`（`pass`）。程式的 `run` 與 `read` 模式在這個檔不存在或 `pass` 不是 true 時直接拒絕（結束碼 4），不產生任何主結果。
註冊的狀態（門過了才跑）：
| 名字 | 輸入 | 探測 t／迭代 | 選項 | 組 |
|---|---|---|---|---|
| `v05e_reg_slip02` | `runs/v15_reg_s02/case.feb` | 0.9／2 | 預設 | A |
| `v05e_reg_stick10` | `runs/v15_reg_E10_r05/theta0/case.feb` | 0.75／1 | 預設 | A |
| `v05e_reg_rot10` | `runs/v15_reg_E10_r09/theta10/case.feb` | 0.75／1 | 預設 | A |
| `v05e_reg_fl` | `runs/v05c_reg_fl/case.feb`（μ = 0） | 0.9／1 | `matrix="general"` | A |
| `v05e_reg_p117rel` | 平台 `human_study/al_v2/pilot_mu03rN/p117/w_extension/case.feb`（釋放步，靜態） | 2.6／3 | 預設 | A |
| `v05e_reg_p105win` | 平台 `pilot_mu03rN/p105/w_flexion/case.feb`（前屈窗口，動態） | 3.8／2 | 預設 | A |
| `v05e_reg_p125win` | 平台 `pilot_mu03rN/p125/w_extension/case.feb`（後伸窗口，動態） | 3.8／2 | 預設 | A |
| `v05e_reg_p110win` | 平台 `pilot_mu03rN/p110/w_extension/case.feb`（後伸窗口，動態） | 3.9／2 | 預設 | A |
| `v05e_reg_p011tied` | 平台 `tied_cov_split/p011_gpu5/w_extension/case.feb`（綁定模型，後伸窗口） | 3.8／2 | `matrix="general"` | A |
| `v05e_reg_p011sym` | 同上 | 3.8／2 | 預設（對稱化） | S |
設計的來歷：p105、p110、p117、p125（摩擦）與 p011（綁定）gpufe 從來沒有求解過、兩種量法也都沒探測過（它們只出現在讀檔稽核與階段切換測試的清單裡，那些測試不求解）。小算例與 V5D 部分相同（s035、fl 當量法的門），A 組的小算例換成沒用過的 s02、E10 兩個。
**對 V6 的影響（先講明）**：p105、p110、p117、p125 也在 V6 保留設計的名單裡。本註冊用出廠的停止條件把它們算到探測時間，只讀切線，不讀滑移、不比容差。V6 之後的註冊要寫明這四個設計被本註冊用出廠設定算過。
這個程式開發時只跑過：門（`v15_dev_s03`、`v05c_dev5_fl`，種子 0、5：檢查 1 讀 3.4e-16，檢查 2 讀 1.000e-6，檢查 3 的 |d_s − p| 在 1e-16 以下、p = 1.1e-3）；以及「沒有門的報告就拒絕」一次。註冊的狀態一個都沒跑過。
執行：`gpufe/verify/regrun.sh`，GPU 0，`OMP_NUM_THREADS=2`，每個名字各跑一次，順序：`v05e_reg_gate`、十個狀態、`v05e_reg_read`（`read reg v05e_reg` 加 A 組 9 個標籤）、`v05e_reg_readsym`（`read reg v05e_regsym reg_p011sym`）。門的結束碼不是 0 就整條停下。

## 讀數（事先寫死）
A 組一個狀態 pass = 每個種子 `all, frozen` ≤ 1e-8，而且對照讀數是 1e-6（±10 %）。`all, frozen` > 1e-8 → fail。對照讀不到（而 `all, frozen` ≤ 1e-8）或探測點沒到 → not computable。
涵蓋：黏、滑、無摩擦三種接觸狀態，各要在某個 pass 的狀態裡有至少 10 個從面節點；另外至少一個「動態步而且有摩擦接觸」的狀態 pass。
**整份註冊的判定（`v05e_reg_readout.json`）**：`pass` → 「通過」；有 `fail` → 「不通過」；`not computable` → 「算不出」；`not covered` → 「無法判定」。門不過 → 整份作廢，沒有判定，寫「算不出」並說明是量法的門。
只報告、不判定：`all, exact`、`contact, exact`（簡化 1：接觸面法向當常數的大小）；S 組的 `all, frozen`、`contact, frozen` 與門裡的 p（簡化 2：對稱化的大小）。
門檻 1e-8 是我定的，不是計畫的；負責人已同意它可以和 Taylor 階並列（第 73 題 (c)）。
**計畫項目 V5 狀態的對應（現在就寫死；依負責人第 73 題 (b)）**：
- 「通過」→ V5 記 `PASSED`，但書寫明：出廠原樣有兩個明說的簡化（大小照本註冊與 GPUFE_V5 量到的寫）；出廠原樣的 Taylor 階是 1；第一次註冊（Taylor）判「無法判定」、第二次作廢；門檻 1e-8 是我定的。
- 「不通過」→ V5 記 `FAILED`。其餘 → 維持 `DEV`。

## 尺規驗證（七關）
**V1 量綱**：d 是力 ÷ 力，無因次；問題問「K 是不是殘差的導數」，d 就是兩者之差的相對大小。同一種量。
**V2 虛無非退化**：讀數不會恆為 0：`exact` 開發讀到 1e-3，檢查 3 的 d_s 讀到 1.1e-3，對照讀到 1e-6。
**V3 虛無形狀**：不適用（不是統計檢定；分母 |K v| 開發值 1.7e3 以上，不會接近 0）。
**V4 可達性**：達得到。開發與 V5D（作廢，只當觀察）裡 frozen 最大 5.8e-16，離門檻 7 個數量級。
**V5 可比性**：K v 與 J v 用同一個 x、同一個 v；frozen 與 exact 只差法向是否固定；A 組與 S 組只差 `matrix` 選項；檢查 3 的 K_s、K_g 只差 `matrix` 選項。
**V6 複合分數**：不適用。
**V7 尺度對比**：已知可偵測的效應：植入 1e-6 要讀到 1e-6（±10 %）；對稱化的真實項 1e-3 要讀到與直接相減相同（1e-8 以內）。比 1e-8 小的差不解讀。

## 閘門與判準（對照不過就作廢，提前結束、不看主結果）
- 量法的門（三個檢查）由程式執行；不過就不會有主結果。這一條由程式保證，不靠我自己的順序。
- 13 個名字（1 個門、10 個狀態、2 個讀出）都要結束碼 0。
- 來源紀錄的 `dirty_gpufe` 會是 true：`gpufe/verify/v17g_hold_restart.py` 有別條工作線未 commit 的修改，本程式不讀它。
- 註冊運算期間不改 gpufe/ 任何檔案，GPU 0 上不放我自己的其他工作。

## 背景一致性（這個預測要對得上誰）
- docs/GPUFE_VERIFICATION_PLAN.md：待定。計畫寫 Taylor 階 1.9–2.1；本註冊用不需步長的量法，門檻是我定的；負責人第 73 題 (c) 已同意並列。
- results/gpufe_verify/v2/v05c_reg_readout.json：相容。Taylor 在 7 個狀態 frozen 階 2.00；本量法預期同類狀態讀到 1e-12 以下。
- results/gpufe_verify/v2/v05d_reg_readout.json：相容（那份註冊作廢，只當觀察）。9 個狀態 frozen 最大 5.8e-16；本註冊預期同量級。
- results/gpufe_verify/v2/v05c_regsym_readout.json：相容。對稱化的切線 Taylor 讀到 3.3e-3（小算例，接觸部分的分母）與 1.4e-3（綁定模型）；本註冊 S 組與門裡的 p 預期同量級或更小（全模型分母）。

## 事先預測（對錯都記）
1. 門：三個檢查都過；檢查 3 的 p 在 3e-4 到 5e-3 之間，|d_s − p| 在 1e-12 以下。
2. 整份判定：通過。A 組 9 個狀態 `all, frozen` 都在 1e-12 以下；三個窗口狀態都過。
3. `all, exact`：小算例 5e-5 到 2e-3；正式模型 1e-6 到 1e-4。`contact, exact`：1e-3 到 1e-2。
4. S 組 `v05e_reg_p011sym`：如果模型有無摩擦接觸在作用，`all, frozen` 1e-7 到 5e-3；否則與 `v05e_reg_p011tied` 一樣在 1e-12 以下（p011 有沒有，我事先不知道）。
5. 對照全部讀到 1.0e-6。涵蓋：黏、滑、無摩擦都有；動態且有摩擦的狀態 3 個過。

## 不可以用來說的話
- 不能說切線「沒有簡化」：出廠原樣有兩個明說的簡化，Taylor 階是 1；通過的意思是「除了這兩個簡化，K 是殘差的導數（到 1e-8）」。
- 不能說這個量法獨立於自動微分：K 的接觸部分本身就是用自動微分從 `pair_forces*` 做出來的；這裡比的是兩條程式路徑。不靠自動微分的證據是第一次註冊的 Taylor 測試（7 個狀態）。
- 不能推到沒考的東西：縮減到剛體與關節自由度的那一步（`_assemble`）、積分點接觸（預設關）、剛體自身的慣性項。
- 不能從簡化的大小推論收斂速度或答案的準確度（那是 V6）。
- 不能說 gpufe 已驗證或可用於排名與判定；不能改預設、不能動門檻。限制 R04 與能力標籤不變。

## 輸出
- `results/gpufe_verify/v2/v05e_reg_gate.json`、`v05e_reg_gateslide.json`、`v05e_reg_*.json`（10 個狀態）、`v05e_reg_readout.json`、`v05e_regsym_readout.json`
- 紀錄檔 `results/gpufe_verify/v2/logs/v05e_reg_*`
- 結論稽核 `results/gpufe_verify/v2/GPUFE_V5E_CONCLUSION_AUDIT.md`
