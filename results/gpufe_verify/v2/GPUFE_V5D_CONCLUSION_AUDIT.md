# GPUFE_V5D 結論稽核

**稽核時間**：2026-12-22 06:22 (+0800)
**對應預先註冊**：results/gpufe_verify/v2/GPUFE_V5D_PREREGISTRATION.md
**判定**：無法判定

## 結論句

GPUFE_V5D（不需步長的切線檢查）這一份註冊**作廢**：事先寫死的三個「量法本身的檢查」裡，第三個沒有過。對稱化小算例 `v05d_reg_flsym` 的 `contact, frozen` 三個種子讀到 6.00e-3、5.00e-3、1.034e-2，我寫的帶是 1e-3 到 1e-2，最壞的種子超出上緣 3.4 %。註冊寫「不重現就整份作廢」，所以這份註冊沒有判定（判定欄照本專案作廢註冊的慣例寫「無法判定」），V5 維持 DEV。
量到的數（只是觀察，不是註冊的「通過」）：A 組 9 個狀態、每個 3 個種子，`all, frozen`（分母是全模型的 |K v|）最大 5.8e-16；`contact, frozen`（分母是接觸部分的 |K_c v|）在摩擦模型最大 5.8e-14、綁定模型 3.7e-12；植入 1e-6 的對照 27 組都讀到 1.00e-6。

## 一、方法

- 器材量的物理量：d = |K v + J v| ÷ |K v|：切線乘方向的力（N）與殘差沿同一方向的導數（N）之差，除以前者的大小（無因次）。
- 真值／比較對象的物理量：切線若是殘差的導數，d 的理論值是 0（無因次）；我定的門檻 1e-8（不是計畫的門檻）。
- 同一種物理量嗎：是
- 若否，合法的統計量是：不適用

## 二、資料

**非統計結論**：每個狀態每個種子是一組確定的計算，對事先寫死的門檻與帶；沒有抽樣分布；分母 |K v| 是 1.8e3 到 8.5e5，|K_c v| 是 94 到 1.9e4，都不接近 0。

- 樣本數：n = 11 個模型狀態（A 組 9 個、S 組 2 個）× 3 個種子（21、22、23）；13 個註冊名稱各跑一次，結束碼都是 0。
- 覆蓋度：11 個狀態的探測點都到了。A 組的從面節點：黏著最多 819（`v05d_reg_p086win`）、滑動最多 1091（`v05d_reg_p093rel`）、無摩擦最多 94（`v05d_reg_p086win`）；動態而且有摩擦接觸的狀態 3 個（p079、p026、p086 的負載窗口）。綁定模型 p007 在探測點只有 1 到 2 個無摩擦節點在接觸。
- 分母／虛無的分布形狀：不適用（見上面的非統計結論；results/gpufe_verify/v2/v05d_reg_readout.json）。

## 三、背景

- 這個結論必須與下列先前結果／文獻相容：
  - docs/GPUFE_VERIFICATION_PLAN.md：待定。計畫寫 Taylor 階 1.9–2.1；本量法沒有「階」，門檻 1e-8 是我定的，屬於對計畫的偏離；而且這份註冊作廢，所以對計畫項目 V5 沒有新的判定。
  - results/gpufe_verify/v2/GPUFE_V5_CONCLUSION_AUDIT.md：相容。第一次註冊（Taylor）判「無法判定」，V5 維持 DEV；本份作廢，狀態不變。
  - results/gpufe_verify/v2/v05c_reg_readout.json：相容。Taylor 沒解析的那個狀態（p079 後伸窗口）這次 `all, frozen` 讀到 5.6e-16 到 5.8e-16；這是觀察到的數，本份作廢所以不是註冊的結論。
  - results/gpufe_verify/v2/v05c_regsym_readout.json：相容。Taylor 在對稱化小算例量到一次項 1.5e-3（全部項）到 3.3e-3（只留無摩擦接觸）；本量法 `all, frozen` 1.0e-3 到 2.5e-3、`contact, frozen` 5.0e-3 到 1.03e-2。量級相同；分母與方向 v 不同，不能逐一對數字。
  - results/gpufe_verify/v2/v05d_dev_readout.json：相容。開發（種子 0、5）`contact, frozen` 是 3.0e-3 與 3.5e-3，帶就是從這兩個數定的；註冊的三個種子散得比這兩個開。
  - results/gpufe_verify/v2/v05d_devsym_readout.json：相容。同上。

## 四、邏輯

1. 13 個註冊名稱各跑一次、結束碼 0（05:41 到 06:20）；程式 commit 1e37a55，註冊 commit 7f4d221，報告 commit 832abde，先後由 commit 順序證明；來源紀錄的 `dirty_gpufe` 是 true，原因是別條工作線的 `gpufe/verify/v17g_hold_restart.py`（證據：results/gpufe_verify/v2/GPUFE_V5D_PREREGISTRATION.md、results/gpufe_verify/v2/v05d_reg_readout.json）
2. 閘門一、二過：`v05d_reg_slip035` 的 `all, frozen` 是 3.2e-16 到 3.8e-16（要求小於 1e-12）；A 組 27 組對照都讀到 1.00e-6（要求 ±10 %）（證據：results/gpufe_verify/v2/v05d_reg_slip035.json、results/gpufe_verify/v2/v05d_reg_readout.json）
3. 閘門三不過：`v05d_reg_flsym` 的 `contact, frozen` 種子 21、22、23 是 5.999e-3、5.000e-3、1.0344e-2；帶是 1e-3 到 1e-2。註冊沒有寫用哪個種子，我照 V5 其他地方的規則取最壞的種子，1.0344e-2 超出上緣。看過資料才改成「三個裡兩個」或取中位數，等於動門檻，所以不改 → 整份作廢（證據：results/gpufe_verify/v2/v05d_reg_flsym.json、results/gpufe_verify/v2/v05d_regsym_readout.json、results/gpufe_verify/v2/GPUFE_V5D_PREREGISTRATION.md）
4. 帶為什麼太窄（推論）：帶是從開發的兩個種子（3.0e-3、3.5e-3）定的，上下各留不到半個數量級；這個讀數隨方向 v 變，註冊的三個種子散在 5.0e-3 到 1.03e-2。量法本身沒有看到異常：同一個算例不對稱化（`v05d_reg_fl`）`contact, frozen` 是 1.2e-15 到 1.7e-15（證據：results/gpufe_verify/v2/v05d_dev_flsym.json、results/gpufe_verify/v2/v05d_reg_fl.json）
5. 程序上的出入：註冊寫「對照不過就提前結束、不看主結果」。我在 06:05 先讀了已完成的 9 個狀態的數，之後才核對閘門三；車道腳本也照原樣把剩下的名字跑完。所以主結果是在知道閘門結果之前就看過的（證據：results/gpufe_verify/v2/v05d_reg_readout.json）
6. 觀察到的數（不是判定），A 組 9 個狀態：`all, frozen` 小算例 3.0e-16 到 4.6e-16，正式摩擦模型 5.6e-16 到 5.8e-16，綁定模型 5.6e-16（分母是全模型的 |K v|，正式模型約 8e5，由元素主導）。`contact, frozen`（分母是 |K_c v|）小算例 6.7e-16 到 1.7e-15，正式摩擦模型 1.5e-14 到 5.8e-14，綁定模型 `v05d_reg_p007tied` 3.2e-12 到 3.7e-12。最後一個高於註冊寫的「捨入在 1e-13 以下」；推論的原因是接觸部分用「全部的 K v 減掉沒有接觸的 K v」算，兩個 8e5 的數相減剩 1e2，相對捨入被放大；這個原因沒有另外測（證據：results/gpufe_verify/v2/v05d_reg_readout.json、results/gpufe_verify/v2/v05d_reg_p007tied.json）
7. 近似一（法向當常數）的大小，只報告，各寫分母。`all, exact`（分母全模型 |K v|）：小算例 2.8e-5 到 1.5e-3，正式釋放步 3.1e-5 到 3.4e-5，三個負載窗口 1.3e-6 到 3.6e-6，綁定模型 3.3e-9 到 2.0e-8。`contact, exact`（分母 |K_c v|）：小算例 5.5e-5 到 5.5e-3，正式釋放步 4.4e-3 到 4.8e-3，三個負載窗口 6.5e-5 到 1.6e-4，綁定模型 2.8e-5 到 1.6e-4（證據：results/gpufe_verify/v2/v05d_reg_readout.json、results/gpufe_verify/v2/v05d_reg_p093rel.json、results/gpufe_verify/v2/v05d_reg_p086win.json）
8. 近似二（對稱化），S 組，只報告：小算例 `v05d_reg_flsym` 的 `all, frozen` 1.0e-3 到 2.5e-3、`contact, frozen` 5.0e-3 到 1.03e-2。正式綁定模型 `v05d_reg_p007sym` 的 `all, frozen` 1.6e-8 到 3.0e-8、`contact, frozen` 1.4e-4 到 2.4e-4；這個狀態只有 1 個無摩擦節點在接觸，所以它幾乎沒有考到對稱化。`v05d_reg_p007tied` 與 `v05d_reg_p007sym` 也不是同一個狀態（在接觸的節點 2 個對 1 個；兩次運算的 `matrix` 選項不同，走到探測點的路徑不同）（證據：results/gpufe_verify/v2/v05d_regsym_readout.json、results/gpufe_verify/v2/v05d_reg_p007sym.json、results/gpufe_verify/v2/v05d_reg_p007tied.json）
9. 預測對錯：1 沒有實現（數字都在 1e-12 以下，但註冊作廢，沒有「通過」）。2 多處錯：`all, exact` 在 `stick650`、`rot650` 低於 5e-5，在綁定模型低於 1e-6；`contact, exact` 在 `stick650`、`rot650`、三個負載窗口、綁定模型低於 1e-3。3 前半對（`flsym` 的 `all, frozen` 在 5e-4 到 3e-3 之內）；後半錯（`p007sym` 讀到 1.6e-8 到 3.0e-8，兩支都不是）。4 在 A 組與 `p007sym` 對；在 `flsym` 錯：那裡真實的項比植入的大，對照讀到的是真實的項（1.0e-3 到 2.5e-3），這一點我事先該排除。5 的數字對（三種接觸狀態都有，動態有摩擦的狀態 3 個），但註冊作廢（證據：results/gpufe_verify/v2/GPUFE_V5D_PREREGISTRATION.md、results/gpufe_verify/v2/v05d_reg_readout.json、results/gpufe_verify/v2/v05d_regsym_readout.json）

## 五、尺度

- 本效應：閘門三的讀數超出帶的上緣 3.4 %（1.0344e-2 對 1e-2）。
- 同批資料裡已知可偵測的效應：這個讀數在三個種子之間本來就差 2.1 倍（5.0e-3 到 1.03e-2）；植入 1e-6 的對照讀到 1.00e-6。
- 比值：1.03（1.0344e-2 ÷ 1e-2）。超出的量比種子之間的散布小得多：這是帶定得太窄的樣子，不是量法壞掉的樣子；但帶是事先寫死的，不能事後放寬。

## 六、不能宣稱

- 不能說「V5 通過」或「V5 部分通過」：這份註冊作廢，沒有判定；第一次註冊判「無法判定」；出廠原樣的 Taylor 階是 1。V5 維持 DEV。
- 不能把 A 組的數說成「註冊通過的結果」：它們是一份作廢註冊裡觀察到的數。要不要採信，或另開一份新註冊（新名字、新種子、閘門的算法事先寫清楚），由負責人決定；我沒有重跑，也沒有自己開新的註冊。
- 不能說這個量法獨立於自動微分：K 的接觸部分本身就是用自動微分從 `pair_forces*` 做出來的；這裡比的是兩條程式路徑，不是兩種數學方法。
- 不能用 `v05d_reg_p007sym` 的 3e-8 說「對稱化在綁定模型可以忽略」：那個狀態只有 1 個無摩擦節點在接觸。綁定模型的對稱化大小仍以第一次註冊 p005 的數為準（只留無摩擦接觸、只動從面節點的 Taylor 測試 1.4e-3；全部項測試 1.8e-6，分母全模型）。
- 不能只報 `all, frozen`：正式模型的分母由元素主導（|K v| 約 8e5，|K_c v| 約 1e2 到 2e4），要同時寫 `contact, frozen` 與它自己的分母。
- 不能推到沒考的東西：縮減到剛體與關節自由度的那一步、積分點接觸（預設關）、剛體自身的慣性項。
- 不能從近似的大小推論收斂速度或答案的準確度。
- 不能解除限制 R04 或改能力標籤；預設與門檻都沒有動。
