# GPUFE_V16 結論稽核

**稽核時間**：2026-12-14 20:05 (+0800)
**對應預先註冊**：results/gpufe_verify/v2/GPUFE_V16_PREREGISTRATION.md
**判定**：不通過

## 結論句

V16（gpufe 與 FEBio 的摩擦差異能不能用黏著點規則解釋）註冊判「不通過」：三個算例裡只有第三個有差異可以解釋：前兩個算例上，出廠預設、換規則、不換規則，和 FEBio 的差都是同一個 0.32 % 與 0.31 %（規則在那裡沒有作用，所以它們不是「解釋成功」的證據）。在第三個算例上，gpufe 換成 FEBio 的規則（含每個增量第一次線搜尋後再重設一次）之後還差 1.05 %（門檻 1 %）。
這一個算例上大部分的差被解釋了：出廠預設的 gpufe 與 FEBio 差 7.4 %，只換「每個增量重設」差 10.4 %，再加「線搜尋後重設」降到 1.05 %；起滑前兩個增量的比值對到 0.001 以內。剩下的 1 % 落在滑動平台上，原因沒有查。

## 一、方法

- 器材量的物理量：頂面的切向反力 ÷ 正向反力（無因次），取拖動段 20 個增量，gpufe 的值減 FEBio 的值，最大差除以 μ。
- 真值／比較對象的物理量：FEBio 4 在同一份輸入檔、同樣增量上的同一個比值（無因次）。
- 同一種物理量嗎：是
- 若否，合法的統計量是：不適用

## 二、資料

**非統計結論**：每一格是 20 個確定的差裡最大的一個，對一條事先寫死的線（1 % 的 μ），沒有抽樣分布；分母 μ 是輸入值（0.2 或 0.3）。

- 樣本數：n = 3 份報告 × 4 個 gpufe 支線 = 12 個 gpufe 運算，加 3 × 2 個 FEBio 運算；4 個註冊名稱各跑一次，結束碼都是 0。
- 覆蓋度：12 個 gpufe 運算全部收斂到 t = 1。出廠 FEBio 三份都正常結束、都是 20 個拖動增量。有黏著記憶的 FEBio 在 `reg_a`、`reg_b` 結束，在 `reg_f` 沒有算完。三份報告與開發運算同參數，不是獨立資料。
- 分母／虛無的分布形狀：不適用（見上面的非統計結論；results/gpufe_verify/v2/v16_reg_readout.json）。

## 三、背景

- 這個結論必須與下列先前結果／文獻相容：
  - docs/GPUFE_VERIFICATION_PLAN.md：相容。計畫第 5 節寫「FEBio 在第一次線搜尋還會再重設一次（讀程式得出，未實測）」；這一次量到：加上這一步，起滑段的差從 10.4 % 降到 0.3 %。
  - results/gpufe_verify/v2/GPUFE_V11_CONCLUSION_AUDIT.md：相容。V11 記了出廠 FEBio 的比值在 6 個算例上偏低，原因寫「推測」。這裡的三個算例是 FEBio 沒有自己切小增量的那三個，在這三個上 FEBio 的平台比值只低 0.5 % 到 2 %；V11 那 15 % 的偏低出現在它切小增量的算例上，這一次沒有考到。
  - results/gpufe_verify/v2/v17h_block_slip_onset.json：相容。出廠 FEBio 的摩擦平台隨增量數變、有黏著記憶的版本不變，已經記錄過。
  - results/gpufe_verify/v2/GPUFE_V12_CONCLUSION_AUDIT.md：相容。出廠 FEBio 保持段的漂移與增量數成正比，與「每個增量重取黏著點」一致。

## 四、邏輯

1. 4 個註冊名稱各跑一次、結束碼 0；程式與註冊在同一個 commit（d1e7684）；來源紀錄的 `dirty_gpufe` 是 true，原因是別條工作線的 `gpufe/verify/v17g_hold_restart.py`（證據：results/gpufe_verify/v2/v16_reg_readout.json、results/gpufe_verify/v2/GPUFE_V16_PREREGISTRATION.md）
2. 閘門過：`reg_f` 上出廠 FEBio 拖動段前兩個增量的比值是 0.1269、0.2334，共 20 個拖動增量，與事實表相同（證據：results/gpufe_verify/v2/v16_reg_f.json、results/gpufe_verify/v2/v16_facts_f.json）
3. 偵測對照過：`reset` 支線（少了線搜尋後那一步）在 `reg_f` 差 10.4 %，大於 5 %；最大差在第 2 個拖動增量（0.2645 對 0.2334）（證據：results/gpufe_verify/v2/v16_reg_f.json）
4. `reset2` 支線（判定線）：`reg_a` 0.32 %、`reg_b` 0.31 % → 過（這兩格三個支線的數字相同，規則沒有作用）；`reg_f` 1.05 % → 不過。`reg_f` 前兩個增量與 FEBio 差 −0.0003、−0.0008；最大差在第 11 個拖動增量（0.2970 對 0.2939），在滑動平台上（證據：results/gpufe_verify/v2/v16_reg_f.json、results/gpufe_verify/v2/v16_reg_readout.json）
5. `rmap` 支線（對有黏著記憶的 FEBio）：`reg_a` 0.39 % → 過；`reg_b` 19.2 % → 不過，那個 FEBio 在最後 7 個增量的比值從 0.2985 掉到 0.2417 再回到 0.293 附近，gpufe 一直是 0.299；`reg_f` 那個 FEBio 沒算完 → 算不出。支線記「算不出」（證據：results/gpufe_verify/v2/v16_reg_b.json、results/gpufe_verify/v2/v16_reg_readout.json）
6. `shipped`（出廠預設，只列出）：對出廠 FEBio 差 0.32 %、0.31 %、7.4 %（證據：results/gpufe_verify/v2/v16_reg_readout.json）
7. 預測對錯：五項都對（判定不通過；`reg_f` 1.05 %；前兩個增量 0.001 以內；`reset` 10 %；`rmap` 三格；全部收斂）。預測直接來自同參數的開發運算（證據：results/gpufe_verify/v2/GPUFE_V16_PREREGISTRATION.md、results/gpufe_verify/v2/v16_dev_f2.json）

## 五、尺度

- 本效應：判定線上不過的一格是 1.05 % 的 μ（`reg_f`，`reset2`）。
- 同批資料裡已知可偵測的效應：門檻 1 %；同一份報告上少一個步驟的差是 10.4 %。
- 比值：1.05（1.05 % ÷ 1 %）。這是邊緣不過：超出門檻 0.05 個百分點。

## 六、不能宣稱

- 不能說「V16 通過」或「差異已經完全解釋」：判定線在一個算例上超出門檻；剩下 1 % 的來源沒有查（gpufe 的正向力比 FEBio 高約 2 %，會不會漏進比值沒有單獨量）。
- 不能說「幾乎通過所以算通過」：門檻是計畫寫的，沒有動。要不要接受這 0.05 個百分點由負責人決定。
- 不能說「FEBio 線搜尋後的重設是程式錯誤」：這裡只量到「gpufe 加了這一步就對得上 FEBio 的起滑段」。
- 不能從 `rmap` 對有黏著記憶 FEBio 的結果推到正式窗口：那個 FEBio 在這批靜態小算例上有算不完的、有比值亂跳的；正式窗口是動態步，收斂情形另外有紀錄。
- 不能說這是獨立驗證：三個算例與開發同參數；只用了增量固定的三個（計畫沒有這個限制，偏離列在待決第 65 題）。「差除以 μ」是我定的。
- 不能解除限制 R04 或改能力標籤；預設與門檻都沒有動。
