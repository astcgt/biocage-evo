# GPUFE_V5D 的預先註冊

寫成時間：2026-12-22 05:40 (+0800)。**本檔在跑任何會產生結論的運算之前寫完並 commit。**

## 問題與為什麼要問
GPUFE_V5 的註冊（Taylor 餘項）判定是「無法判定」：A 組 8 個狀態裡 7 個過，正式摩擦模型的負載窗口（`v05c_reg_p079win`）3 個種子有 2 個「未解析」：階還在往 2 爬（1.81、1.89、1.93），就碰到捨入底噪。原因是結構性的：黏著範圍只有奈米，Taylor 測試能用的步長範圍太窄。再調步長規則只是把規則配到那個狀態上，所以不調。
這次換一個不需要步長的量法，問同一個問題：**切線 K 是不是殘差的導數**。
直覺圖像：Taylor 測試是「照地圖走一小步，看落差」；這次是直接拿另一把獨立的尺（自動微分）量同一個坡度，兩把尺逐項相減。不用走步，就沒有「步太大看到彎路、步太小看到雜訊」的問題。
兩把尺是兩條程式路徑：K 的接觸部分來自 `contact.pair_forces*`（`newton._entries`），元素部分來自元素切線程式；自動微分走的是解算器算殘差的路徑（`solver.residual`：元素內力、彈簧、壓力、`contact.sliding_fn`／`tied_fn`、動態步的慣性）。

## 資料與構築（事先寫死）
程式 `gpufe/verify/v05d_tangent_ad.py`（常數 `TOL=1e-8`、`CTL=1e-6`、`CTL_BAND=0.1`、`MIN_COVER=10` 寫在程式裡）。
每個狀態、每個種子（方向 v 隨機，最大節點步長 1）算：
- `all, frozen`：d = |K v + J v| ÷ |K v|，J v 是殘差對 x 沿 v 的前向自動微分，頂點法向固定在 x 的值（拿掉近似 1）。**這是判定用的數。**
- `all, exact`：同上但法向照出廠算（近似 1 的大小，分母是全模型的 |K v|）。
- `contact, frozen／exact`：只看接觸部分，分母是接觸部分的 |K_c v|。
- `control`：把 K 乘 (1 + 1e-6) 再比，讀數要是 1e-6（±10 %）。
全部節點都在裡面，不排除任何接觸對（導數取在狀態 x 所在的那一支上）。
種子：21、22、23。開發只用過 0 與 5。
註冊的狀態：
| 名字 | 輸入 | 探測 t／迭代 | 選項 | 組 |
|---|---|---|---|---|
| `v05d_reg_slip035` | `results/gpufe_verify/v2/runs/v15_reg_s035/case.feb` | 0.9／2 | 預設 | A |
| `v05d_reg_stick650` | `runs/v15_reg_E650_r05/theta0/case.feb` | 0.75／1 | 預設 | A |
| `v05d_reg_rot650` | `runs/v15_reg_E650_r09/theta10/case.feb` | 0.75／1 | 預設 | A |
| `v05d_reg_fl` | `runs/v05c_reg_fl/case.feb`（μ = 0） | 0.9／1 | `matrix="general"` | A |
| `v05d_reg_flsym` | 同上 | 0.9／1 | 預設（對稱化） | S |
| `v05d_reg_p093rel` | 平台 `human_study/al_v2/pilot_mu03rN/p093/w_extension/case.feb`（釋放步） | 2.6／3 | 預設 | A |
| `v05d_reg_p079win` | 平台 `pilot_mu03rN/p079/w_extension/case.feb`（後伸窗口，動態；就是 Taylor 沒解析的那個狀態） | 3.8／2 | 預設 | A |
| `v05d_reg_p026win` | 平台 `pilot_mu03rN/p026/w_extension/case.feb`（後伸窗口，動態） | 3.8／2 | 預設 | A |
| `v05d_reg_p086win` | 平台 `pilot_mu03rN/p086/w_flexion/case.feb`（前屈窗口，動態） | 3.9／2 | 預設 | A |
| `v05d_reg_p007tied` | 平台 `tied_cov_split/p007_gpu5/w_extension/case.feb`（綁定模型，後伸窗口） | 3.8／2 | `matrix="general"` | A |
| `v05d_reg_p007sym` | 同上 | 3.8／2 | 預設（對稱化） | S |
這個程式開發時只跑過 `v15_dev_s03`、`v15_dev_E10_r05`、`v15_dev_E10_r09`、μ = 0 的開發小算例、p014（t 2.35）、p121（t 3.75）：frozen 最大 5.7e-16，exact 與 Taylor 量到的大小相符（滑動小算例 1.09e-3 對 1.1e-3；p014 3.5e-5 對 3.3e-5）。上表的正式模型 p093、p026、p086、p007 兩種量法都沒探測過；p079 的 t 3.8 Taylor 量過（未解析），這個程式沒量過。
執行：`gpufe/verify/regrun.sh`，GPU 0，`OMP_NUM_THREADS=2`，每個名字各跑一次；最後 `v05d_reg_read`（`read v05d_reg` 加 A 組 9 個標籤）與 `v05d_reg_readsym`（`read v05d_regsym reg_flsym reg_p007sym`）。

## 讀數（事先寫死）
A 組一個狀態 pass = 每個種子的 `all, frozen` ≤ 1e-8，而且對照讀數是 1e-6（±10 %）。`all, frozen` > 1e-8 → fail。對照讀不到 1e-6（而 `all, frozen` ≤ 1e-8）或探測點沒到 → not computable。
涵蓋：黏、滑、無摩擦三種接觸狀態，各要在某個 pass 的狀態裡有至少 10 個從面節點；另外至少要有一個「動態步而且有摩擦接觸」的狀態 pass（這是上一次註冊缺的）。
**整份註冊的判定（`v05d_reg_readout.json`）**：`pass` → 「通過」；有 `fail` → 「不通過」；`not computable` → 「算不出」；`not covered` → 「無法判定」。
只報告、不判定：`all, exact`、`contact, exact`（近似 1 的大小，兩種分母都寫）；S 組的 `all, frozen`、`contact, frozen`（近似 2 的大小）。
門檻 1e-8 是我定的，不是計畫的：計畫的門檻是 Taylor 階 1.9–2.1，這個量法沒有「階」。1e-8 落在捨入（開發最大 5e-14）與量到過的最小真實項（2e-6）之間。這是對計畫的偏離，另列待決題。
**計畫項目 V5 狀態的對應（現在就寫死）**：
- 本註冊「通過」→ V5 記「部分通過」（`FAILED_PART`）：除了兩個明說的近似，切線就是殘差的導數（到 1e-8）；出廠原樣的 Taylor 階是 1，計畫字面門檻沒達到；第一次註冊（Taylor）的判定「無法判定」照寫在說明裡。「明說的近似算不算過」「用不需步長的量法代替 Taylor 階」兩件事交給負責人；回答之前不計入通過的項數。
- 本註冊「不通過」→ V5 記 `FAILED`。其餘 → 維持 `DEV`。

## 尺規驗證（七關）
**V1 量綱**：d 是力 ÷ 力，無因次。問題問「K 是不是殘差的導數」，d 就是兩者之差的相對大小。同一種量。
**V2 虛無非退化**：讀數不會恆為 0：`exact` 在開發讀到 3.5e-5 到 1.1e-3，對稱化的小算例 frozen 讀到 1.1e-3，對照讀到 1e-6。
**V3 虛無形狀**：不適用（不是統計檢定；分母 |K v| 是全模型切線乘方向的範數，開發值 1.7e3 到 7.5e5，不會接近 0）。
**V4 可達性**：達得到。開發的 6 個 A 組狀態 frozen 最大 5.7e-16，離門檻 7 個數量級。門檻是我定的（見上）。
**V5 可比性**：K v 與 J v 用同一個 x、同一個 v；frozen 與 exact 只差法向是否固定；A 組與 S 組只差 `matrix` 選項。拿掉接觸算 K 時沿用全模型的對稱／非對稱形式。
**V6 複合分數**：不適用。
**V7 尺度對比**：已知可偵測的效應：植入 1e-6 要讀到 1e-6（±10 %）；真實的近似項 2e-6 以上。比 1e-8 小的差不解讀（捨入在 1e-13 以下）。

## 閘門與判準（對照不過就作廢，提前結束、不看主結果）
- 13 個名字（11 個狀態、2 個讀出）都要結束碼 0。
- 小算例上要重現已知的三個數（量法本身的檢查，不重現就整份作廢）：`v05d_reg_slip035` 的 `all, frozen` < 1e-12；對照讀數 1e-6（±10 %）；`v05d_reg_flsym` 的 `contact, frozen` 在 1e-3 到 1e-2 之間（Taylor 在同一算例量到 3.3e-3，分母不同）。
- 來源紀錄的 `dirty_gpufe` 會是 true：`gpufe/verify/v17g_hold_restart.py` 有別條工作線未 commit 的修改，本程式不讀它。
- 註冊運算期間不改 gpufe/ 任何檔案，GPU 0 上不放我自己的其他工作。

## 背景一致性（這個預測要對得上誰）
- docs/GPUFE_VERIFICATION_PLAN.md：待定。計畫寫 Taylor 階 1.9–2.1；本註冊用不需步長的量法問同一件事，門檻是我定的，屬於偏離，交給負責人。
- results/gpufe_verify/v2/v05c_reg_readout.json：相容。Taylor 在 7 個狀態 frozen 階 2.00（上界 3e-5 以內），負載窗口未解析但沒有看到一次項平台（上界 4.3e-5）；本量法預期在同一狀態讀到 1e-13 以下。
- results/gpufe_verify/v2/v05c_regsym_readout.json：相容。對稱化的切線 Taylor 讀到階 1.0、大小 3.3e-3（小算例）與 1.4e-3（正式綁定模型）；本量法預期 S 組 frozen 是同一量級。
- results/gpufe_verify/v2/v05d_dev_readout.json：相容。預測直接來自它。
- results/gpufe_verify/v2/v05_tangent_w_extension.json：相容。元素切線對自動微分 5e-15。

## 事先預測（對錯都記）
1. 整份判定：通過。A 組 9 個狀態 `all, frozen` 都在 1e-12 以下；三個負載窗口狀態都過。
2. `all, exact`：小算例 5e-5 到 2e-3；正式模型 1e-6 到 1e-4。`contact, exact`：1e-3 到 1e-2。
3. S 組：`v05d_reg_flsym` 的 `all, frozen` 5e-4 到 3e-3；`v05d_reg_p007sym` 如果該模型有無摩擦接觸在作用，`all, frozen` 1e-4 到 5e-3，否則與 `v05d_reg_p007tied` 一樣在 1e-12 以下（p007 有沒有，我事先不知道；p005 有 296 個）。
4. 對照全部讀到 1.0e-6。
5. 涵蓋：黏、滑、無摩擦都有；動態且有摩擦的狀態至少 3 個過。

## 不可以用來說的話
- 不能說「V5 通過」：出廠原樣的 Taylor 階是 1；第一次註冊判定是「無法判定」；V5 最多記部分通過，等負責人決定。
- 不能說這個量法獨立於自動微分：K 的接觸部分本身就是用自動微分從 `pair_forces*` 做出來的；這裡比的是兩條程式路徑（`pair_forces*` 對 `sliding_fn`），不是兩種數學方法。不靠自動微分的證據是第一次註冊的 Taylor 測試（7 個狀態）。
- 不能推到沒考的東西：縮減到剛體與關節自由度的那一步（`_assemble`）、積分點接觸（預設關）、剛體自身的慣性項不在本量法裡。
- 不能從近似的大小推論收斂速度或答案的準確度。
- 不能說 gpufe 已驗證或可用於排名與判定；不能改預設、不能動門檻。限制 R04 與能力標籤不變。

## 輸出
- `results/gpufe_verify/v2/v05d_reg_*.json`（11 個狀態）、`v05d_reg_readout.json`、`v05d_regsym_readout.json`
- 紀錄檔 `results/gpufe_verify/v2/logs/v05d_reg_*`
- 結論稽核 `results/gpufe_verify/v2/GPUFE_V5D_CONCLUSION_AUDIT.md`
