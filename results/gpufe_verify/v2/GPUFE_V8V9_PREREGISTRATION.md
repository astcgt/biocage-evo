# GPUFE_V8V9 的預先註冊

寫成時間：2026-12-14 17:29 (+0800)。**本檔在跑任何會產生結論的運算之前寫完並 commit。**

## 問題與為什麼要問
計畫的 V8（均勻壓力傳遞，接觸 patch test）與 V9（曲面接觸，Hertz）。問題是：gpufe 的接觸算法對著「有精確解的題目」準不準。
V2b 只比了 gpufe 和 FEBio 的合力（同一個狀態）。那一題不知道誰對。這一題的答案是解析解，不靠 FEBio。
負責人的待決第 61 題（用哪一種接觸算法）需要這兩項的數字。

與計畫不同的地方（偏離，要負責人知道）：
- 計畫寫「用 Zimmerman & Ateshian 2018 的公開模型」。那篇論文與模型今天抓不到（網站擋自動讀取）。
- FEBio 公開測試集（github febiosoftware/TestSuite 的 `Verify/co32.feb`、`co34.feb` 等）抓到了，但格式是 4.0，gpufe 的讀檔器只收 2.5（本專案的格式）。
- 所以用自己寫的算例（同一類題目：不對齊網格的受限壓縮；剛性圓柱壓彈性塊）。程式 `gpufe/verify/v0809_contact_bench.py`（commit 51c826c）。
- 算例是靜態步。正式流程的窗口是動態步。兩者的接觸圓角寬度預設不同（靜態 0.005 mm、動態 1e-5 mm），所以分成五個支線量（見下）。

## 資料與構築（事先寫死）
程式 `gpufe/verify/v0809_contact_bench.py`，門檻寫在程式裡（`TOL_PATCH=0.01, TOL_CTL=1e-3, TOL_PEAK=0.05, TOL_WIDTH=1.0, P_MIN=0.02`），註冊之後不改。
每個算例 FEBio 4 與 gpufe（NewtonSolver）各算一次，同一份輸入檔。材料 neo-Hookean，E 400 MPa；無摩擦；一次 pass；細的面當從面；自動懲罰係數。

V8 的算例（兩塊 4 × 4 × 2 mm 的方塊上下疊，全部節點鎖住 x、y，底面鎖 z，頂面往下壓 d；精確解是均勻的 szz）：
- `reg_patch_h1`：`nl=3 nu=5 d=0.03 pen=10 master=hex`（計入判定）
- `reg_patch_h2`：`nl=5 nu=8 d=0.015 v=0.2 pen=10 master=hex`（計入判定）
- `reg_patch_t1`：`nl=3 nu=5 d=0.03 pen=10 master=tet`（只描述，不計入判定；理由見閘門）
- 每個算例同時算一個「網格對齊」的對照（上塊改成和下塊一樣的格數）。
- 懲罰倍數 10 取自正式算例（籠面接觸 `cage_C3`、`cage_C4` 的設定）；`master=tet` 仿正式算例的組合（籠面是四邊形、骨面是三角形）。

V9 的算例（剛性圓柱半徑 R 壓在 20 × 10 mm 的彈性塊上，平面應變，往下壓 d；細區元素寬 h）：
- `reg_hertz_1`：`R=30 d=0.012 h=0.05`
- `reg_hertz_2`：`R=80 d=0.01 h=0.0625`

gpufe 的五個支線（沒寫的都是出廠預設）：
- `shipped`：全部出廠預設（節點算法；靜態圓角 0.005 mm；絕對殘差下限 0.05 N）。
- `nodes_wide`：`res_abs='deck'`（改用 FEBio 的殘差下限；0.05 N 那個下限是計畫 V6 的事，這裡不考）。
- `nodes`：再加 `contact_delta=1e-5`（正式流程動態步用的圓角寬度）。
- `gauss_master`：再加 `contact_points='gauss'`。
- `gauss_slave`：再加 `contact_normal='slave'`。
- 從面是平的、法線沿 z，所以懲罰係數規則 `exact`（預設）與 `febio` 給同一個值。

選算例時只看過 FEBio 自己的結果（`febio_only=1`，gpufe 沒有算）：`results/gpufe_verify/v2/v0809_facts_*.json`。
開發時 gpufe 算過的是另外三組尺寸（`v0809_dev_patch_a_*`、`v0809_dev_patch_b_*`、`v0809_dev_hertz_a`）。

執行（每個名字只跑一次，`gpufe/verify/regrun.sh`，GPU 0，`OMP_NUM_THREADS=2`）：
`v0809_patch_h1`、`v0809_patch_h2`、`v0809_patch_t1`、`v0809_hertz_1`、`v0809_hertz_2`，最後 `v0809_read`
（`v0809_contact_bench.py read reg reg_patch_h1 reg_patch_h2 reg_hertz_1 reg_hertz_2 desc=reg_patch_t1`）。

## 讀數（事先寫死）
V8：`dev` = 所有元素裡 |szz_e − 平均| ÷ |平均| 的最大值。平均 = 頂面反力 ÷ 16 mm²。元素的 szz 是元素平均的 Cauchy 應力。
V9（最後一個載重步；每個解算器用自己的載重 P′ 算 Hertz 解）：
- `peak` = 取樣到的最大壓力 ÷ p0 − 1，p0 = 2P′ ÷ (π a)，a = sqrt(4 P′ R ÷ (π E*))，E* = E ÷ (1 − v²)。
- `width_in_h` =（受壓長度 ÷ 2 − a）÷ h。受壓 = 壓力大於 0.02 p0。
- 取樣：FEBio 用輸出檔每個從面小面的 'contact pressure'；gpufe 用表面節點的接觸力 ÷ 節點分攤面積。P′ 取圓柱節點的反力。
每個支線的判定（程式的 `verdict`）：
- V8：`max(dev 測試, dev 對照) ≤ 0.01` 為過（對齊的網格也要過）。
- V9：`|peak| ≤ 0.05` 且 `|width_in_h| ≤ 1` 為過。
- 一個項目的支線判定 = 它計入的兩個算例都過才是過；有一個算不出就是算不出。
整份註冊的判定（稽核紀錄的那一行）= `shipped` 支線：V8、V9 都過才是「通過」；有一個不過就是「不通過」；有一個算不出、其餘沒有不過，就是「算不出」。
其他四個支線各自列出判定，寫明是「打開哪些選項」，不記成項目通過。

## 尺規驗證（七關）
**V1 量綱**：V8 是應力對應力（無因次比）。V9 是壓力對壓力、長度對元素寬。和問題問的是同一種量。
**V2 虛無非退化**：沒有虛無分布。對照是「網格對齊的算例」：FEBio 在兩個計入的算例上 dev 是 2e-16 與 9e-13（事實表），所以這個讀數對均勻解會回 0，不是永遠有值。
**V3 虛無形狀**：不適用（沒有分布）。分母：V8 的平均應力 1.6 到 3.9 MPa，V9 的 p0 約 2 到 3 MPa，都不接近零。
**V4 可達性**：可達。V8：FEBio 在 `reg_patch_h1` 是 0.27 %（過），在 `reg_patch_h2` 是 1.2 %（不過）；所以 1 % 對這一類算法是邊緣可達。V9：FEBio 的 peak 是 +2.6 % 與 +3.2 %，width 是 0.34 與 −0.01。門檻是計畫寫的（1 %；5 % 與 1 個元素），不是看了 gpufe 的結果才定的。
**V5 可比性**：兩個解算器用同一份輸入檔。V9 的取樣位置不同（小面中心對節點），各自對解析解比，不互比。
**V6 複合分數**：不適用。
**V7 尺度對比**：已知可偵測的效應：開發算例上節點算法的 dev 是 12 % 到 13 %（門檻的 12 倍）；三角形主面的算例上 FEBio 自己是 30 % 到 41 %。V9：寬圓角支線的 width 是 1.3 個元素。差距小於門檻的十分之一（0.1 %；0.5 %；0.1 個元素）不解讀。

## 閘門與判準（對照不過就作廢，提前結束、不看主結果）
- 五個運算都要結束碼 0；每個算例 FEBio 要正常結束、gpufe 的支線要收斂到 t = 1。沒收斂的支線記「算不出」。
- V8：FEBio 在「網格對齊」對照上的 dev 要 ≤ 1e-3（算例與讀數有效）。不過就整個算例「算不出」。
  - 已知 `reg_patch_t1`（三角形主面）過不了這一關：FEBio 的對照是 37 %。所以它事先列為「只描述」。原因是四邊形的力分到三角形網格上本來就不一致，不是算例壞掉。
- V9：FEBio 自己要過（peak 與 width 都在門檻內）。不過就整個算例「算不出」（算例沒有被證明能重現 Hertz 解）。
- 讀檔之後核對：`v0809_reg_readout.json` 的 `reports` 正好是上面四個計入的名字，參數與本檔相同。

## 背景一致性（這個預測要對得上誰）
- docs/GPUFE_VERIFICATION_PLAN.md：相容。V10 寫「公式差異由 V2b、V8、V9 定量」；這一次補上 V8、V9。
- results/gpufe_verify/v2/GPUFE_V2B2_CONCLUSION_AUDIT.md：相容。那裡量到節點算法的合力與 FEBio 不同；這裡預測它在不對齊的網格上傳不了均勻壓力。
- results/gpufe_verify/gate1c/gate1c_report.json：相容。方塊壓方塊的法向力與 FEBio 有 3.06 % 的固定差，被記為兩種離散方式的差。
- results/gpufe_verify/v2/v0809_dev_patch_b_tet.json：相容。三角形主面時積分點算法與 FEBio 的 dev 相同到 5 位數（0.32486）；預測 `reg_patch_t1` 也一樣。
- Zimmerman & Ateshian 2018（J Biomech Eng 140:081013）：待定。論文沒有讀到，這裡不引用它的數字。

## 事先預測（對錯都記）
這些預測來自開發算例（同一類題目、不同尺寸），不是獨立的；註冊多出來的只有「固定的算例、固定的程式狀態」。
1. 整份判定：不通過。
2. V8：五個支線在兩個計入的算例上都不過。節點三支線的 dev 在 8 % 到 16 %；積分點兩支線在 3 % 到 9 %，而且在「網格對齊」的對照上也不過（4 % 到 9 %）。節點支線的對照 ≤ 1e-3。
3. `reg_patch_t1`：積分點兩支線的 dev 與 FEBio 相同到 1e-3 以內（FEBio 是 0.406）；節點支線 0.4 到 0.55。
4. V9：`nodes`、`gauss_master`、`gauss_slave` 過，|peak| ≤ 2 %，|width_in_h| ≤ 0.5。`shipped` 與 `nodes_wide` 不過（width > 1），載重比 FEBio 高 10 % 到 30 %。
5. 積分點兩支線的 P′ 與 FEBio 相同到 0.1 % 以內。

## 不可以用來說的話
- 不能說「gpufe 的接觸在正式算例上錯了 X %」：這是兩層元素厚的小方塊，讀數是單一元素的最大偏差。
- 不能把其他支線的「過」記成項目通過：項目判定只看 `shipped`。打開選項才過，算不算數是負責人的決定（待決第 61 題）。
- 不能說「FEBio 過不了 patch test」當成平台的結論：這裡只有這幾個小算例上的數字，照實列出，交給負責人。
- 不能說這是獨立驗證：算例是自己寫的，開發時看過同類算例。
- 不能改求解器預設，不能動門檻。限制 R04 與能力標籤不變。

## 輸出
- `results/gpufe_verify/v2/v0809_reg_patch_h1.json`、`v0809_reg_patch_h2.json`、`v0809_reg_patch_t1.json`、`v0809_reg_hertz_1.json`、`v0809_reg_hertz_2.json`
- `results/gpufe_verify/v2/v0809_reg_readout.json`
- 紀錄檔 `results/gpufe_verify/v2/logs/v0809_*`
- 結論稽核 `results/gpufe_verify/v2/GPUFE_V8V9_CONCLUSION_AUDIT.md`
