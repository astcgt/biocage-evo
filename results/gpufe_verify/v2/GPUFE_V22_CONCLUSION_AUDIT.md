# GPUFE_V22 結論稽核

**稽核時間**：2026-12-13 12:49 (+0800)
**對應預先註冊**：results/gpufe_verify/v2/GPUFE_V22_PREREGISTRATION.md
**判定**：通過

## 結論句

V22（速度與完成，停損關卡）通過：gpufe 在 commit 85a3847 用同一組預設選項，把黏死 p062 與保留輸入 p063 都算到 t 9.5、沒有任何增量被切半或略過，總牆鐘時間（含讀檔與建模）91.0 s 與 93.1 s，是 FEBio＋cuDSS 紀錄（844.6 s、871.3 s）的 9.3 倍與 9.4 倍快。C3 剛體六個分量與 FEBio 的最大差是該分量全程最大值的 2.7 % 與 2.3 %（閘門 5 %），讀檔稽核 0 缺陷。這只回答「值不值得繼續做」；限制 R04 不變，gpufe 還不能用來排名或判定。

## 一、方法

- 器材量的物理量：gpufe 一次完整計算的牆鐘秒數（`v22_speed.py` 從讀檔開始計到結束）；是否算到 t 9.5；C3 剛體參考點位移（mm）與旋轉向量三分量（rad，轉軸 × 轉角；見文末勘誤）。
- 真值／比較對象的物理量：FEBio＋cuDSS 同一份輸入的牆鐘秒數（各案 `resources.json` 的 wall_s）；FEBio 是否正常結束；FEBio `C3pot.txt` 的同六個分量。
- 同一種物理量嗎：是（勘誤後）。兩邊都是「一個設計從讀檔到算完的等待秒數」；角度兩邊都是旋轉向量分量（FEBio `thx/thy/thz` = `FELogRigidBodyAngPos*`，轉軸 × 轉角），gpufe 由旋轉矩陣換算；位移都是材料 2 參考點（原點）的位移。12:49 的第一版把 FEBio 的 `thx/thy/thz` 當成 Euler 角來比，兩者不是同一個量，見文末勘誤。
- 若否，合法的統計量是：不適用。

## 二、資料

**非統計結論**：只有兩個輸入各量一次的秒數比與一個是否算完的事實，沒有分布，也沒有會退化的分母；FEBio 兩個分母 844.6 與 871.3 s 都是正常結束的完整計算。第三個輸入 p014 的 FEBio 在 t 4.95 停算，不拿它當分母，不報速度比。

## 三、背景

- 這個結論必須與下列先前結果／文獻相容：
  - `results/gpufe_verify/v2/v22_speed_p062_tied.json`：相容。11-05 的舊結果（另存為 `v22_speed_p062_tied_20261105.json`）是 2164 s 在 t 9.05 停算；差別有三處可指認：切線由自動微分改成封閉式（每次 0.52 → 0.02 s），分解由每次迭代一次改成擬牛頓法重用（961 次迭代、222 次分解），t 9.03 的停算是小面接觸在零間隙時方向不定造成的力跳動，改用頂點法向後消失。
  - `docs/GPUFE_VERIFICATION_PLAN.md`：相容。門檻（≥ 5 倍、完成率不低於 FEBio）與輸入照 V22 原文，另加保留輸入與一致性閘門。
  - `human_study/DECISIONS.md`：待定。2026-11-06 第 3 項把 gpufe 暫停到 FEBio 黃金標準完成；PI 2026-12-13 指示完成求解器，解讀為恢復開發，R04 不因本結果解除，列入待決事項請 PI 確認。

## 四、邏輯

1. 兩邊解的是同一份輸入 → 速度比才有意義（證據：`results/gpufe_verify/v2/v01_reader_audit_tied_v22.json`，三份黏死檔 121 項使用、50 項有理由忽略、0 缺陷、0 未分類）
2. p062 算完且解相符 → 速度比 844.6 ÷ 91.0 = 9.3 可報（證據：`results/gpufe_verify/v2/v22_speed_p062_tied.json`，stop = finished、cuts 0、agreement_c3.max_rel 0.027）
3. 開發期間沒跑過的 p063 只跑一次也算完、9.4 倍、差 2.3 % → 不是對 p062 調出來的（證據：`results/gpufe_verify/v2/v22_speed_p063_tied.json`；程式先 commit 85a3847 才跑，紀錄 `results/gpufe_verify/v2/logs/v22_final_p063_tied.log`）
4. 改寫後的元素與接觸程式仍過舊關卡 → 快不是靠算錯換來的（證據：`results/gpufe_verify/gate1/gate1_report.json`、`results/gpufe_verify/gate1b/gate1b_report.json`、`results/gpufe_verify/gate1c/gate1c_report.json`、`results/gpufe_verify/gate1d/gate1d_report.json`，12-13 重跑全過；封閉式切線對自動微分最大差 6e-15：`results/gpufe_verify/v2/v05_tangent_p062_gpu2.json`）

## 五、尺度

- 本效應：速度比 9.3 與 9.4（門檻 5）；C3 最大差 2.7 %（閘門 5 %）。
- 同批資料裡已知可偵測的效應：同輸入重跑的時間變動約 ±10–20 %（p062 開發期兩次 88.2 與 92.8 s，正式 91.0 s，差 5 %）；兩邊量測條件不同（FEBio 在 10-26、另一張卡、4 核；gpufe 在 GPU 0、2 執行緒、帳號上同時有 6 條 FEBio 工作）。
- 比值：1.86（速度比 9.3 ÷ 門檻 5）；超出門檻的部分（4.3 倍）是量測變動（門檻的 20 %，即 1 倍）的 4.3 倍，不在預先註冊的 4–6「門檻附近」帶內。

## 六、不能宣稱

- 不能說 gpufe 已驗證或可用於排名／判定：V22 只量速度、完成與 C3 剛體運動；cage 的判定指標（V20）、真實摩擦（V21）都還沒比。
- 不能把 9 倍套到真實摩擦的生產檔：生產窗口是動態步、相對轉角驅動、摩擦曲線，讀檔還不支援（V1 對生產檔未過）。
- p014 的「11.8」不是速度比：FEBio 在 t 4.95 停算，只能說 gpufe 算完了（94.5 s）而 FEBio 沒有；p014 的 y、thx、thz 相對差（0.35–0.89）分母是 1e-5–2e-4 的近零量，沒有意義，不可引用。
- 不能說接觸力與 FEBio 相同：方塊測試的法向力比 FEBio 高 2–4 %（`results/gpufe_verify/gate1c/gate1c_report.json`），這是 V2b／V10 的題目。
- 預先註冊的預測（≥ 5 倍機率 35 %、最可能 2–4 倍）偏悲觀，照實記錄；p062 的正式值是開發後才量的，獨立證據只有 p063 一次。
- `prov.dirty_gpufe` 為 True 是因為 `gpufe/verify/v17g_hold_restart.py` 有本次之前就存在的未 commit 修改；求解器檔案在 85a3847 是乾淨的。

## 勘誤（2026-12-13 下午）

- 錯在哪：第一版用 `quatd::GetEuler` 的 Euler 角去比 FEBio `C3pot.txt` 的 `thx/thy/thz`。查原始碼（`FEBioMech/FEBioMechData.cpp` 的 `FELogRigidBodyAngPosX/Y/Z`）後確認，這三欄是旋轉向量（轉軸 × 轉角），不是 Euler 角。這是在寫動態步小關卡（gate 1e）時，三軸同時轉動的剛體對不上才發現的。
- 怎麼更正：沒有重跑任何一次（p063 保留輸入仍只跑過那一次）。把已存的 Euler 角換回旋轉矩陣（R = Rz·Ry·Rx，就是存檔時所用公式的反運算），再換成旋轉向量，重算與 FEBio 的差。結果在 `results/gpufe_verify/v2/v22_agreement_erratum_rotvec.json`。
- 數字變多少：p062 的 thx 1.41 % → 1.43 %、thy 2.35 % → 2.35 %、thz 0.73 % → 0.74 %；p063 的 thx 1.30 % → 1.34 %、thy 2.01 % → 2.01 %、thz 0.74 % → 0.76 %。兩案的最大差仍由 x 位移決定，維持 2.7 % 與 2.3 %（閘門 5 %）。
- 判定：不變（通過）。原因是這兩案 C3 幾乎只繞一個軸轉，兩種角度定義在這種情況下只差二階小量。`v22_speed.py` 已改成輸出旋轉向量。
