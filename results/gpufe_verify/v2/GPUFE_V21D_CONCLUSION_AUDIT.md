# GPUFE_V21D 結論稽核

**稽核時間**：2026-12-13 17:41 (+0800)
**對應預先註冊**：results/gpufe_verify/v2/GPUFE_V21D_PREREGISTRATION.md
**判定**：不通過

## 結論句

V21D（V21a 第二次：gpufe 在動態步驟踩 FEBio 的時間點，三份新的保留窗口）不通過。
三份都算到 t 4.0。p105 伸展符合：終點差 0.005 mm（FEBio 終點滑動量的 0.6 %），窗口內最大差 0.008 mm，容許值 0.041 mm。p093 屈曲不符合：終點差 0.128 mm（10.5 %），容許值 0.061 mm。p110 屈曲在門檻上：終點差 0.0235 mm，容許值 0.0204 mm，只超出 0.003 mm。
p093 的差不是慢慢累積的：到 t 3.95 為止最大差 0.053 mm（在容許值內）；在 t 3.976（力矩約 2700 N·mm，已超過目標力矩 1500 N·mm）gpufe 算出一次突然的回彈（一個增量內 cage 滑動量倒退 0.034 mm、接觸法向力由 207 降到 172 N），FEBio 沒有這個回彈。

## 一、方法

- 器材量的物理量：gpufe 算出的滑動向量 s(t)（cage 全部節點位移的平均減 C4 終板節點位移的平均，mm），線性內插到 FEBio 的輸出時間。
- 真值／比較對象的物理量：FEBio 對同一份輸入檔寫出的同一組節點的位移，算出的同一個滑動向量（mm）。FEBio 是比較對象，不是真值。
- 同一種物理量嗎：是
- 若否，合法的統計量是：不適用

## 二、資料

**非統計結論**：只有三份保留輸入，逐份比位移差（mm）與事先寫死的容許值；百分比的分母是 FEBio 的終點滑動量 1.223、0.829、0.408 mm，都大於 0.4 mm，沒有退化（p110 的 0.408 mm 剛好在界線上，所以它同時報 mm）。

- 樣本數：n = 3 份保留輸入（p093 屈曲、p105 伸展、p110 屈曲），各 112、26、377 個 FEBio 輸出時間。
- 覆蓋度：三個設計、兩個載荷方向、一個摩擦係數（0.3）。與 V21a 的三份合計六份窗口、五個設計。

## 三、背景

- 這個結論必須與下列先前結果／文獻相容：
  - `results/gpufe_verify/v2/GPUFE_V21A_CONCLUSION_AUDIT.md`：相容。V21a 第一次不通過；本次條件不同（踩 FEBio 時間點），結果仍是不通過。兩次不過的都是屈曲窗口，伸展窗口三份裡兩份符合、一份在門檻上。
  - `results/gpufe_verify/v2/GPUFE_V21C_CONCLUSION_AUDIT.md`：相容。V21C 作廢；本次用了它之後事先寫好的切半規則，多踩的中間點是 6、3、0 個，FEBio 的時間點沒有漏踩。
  - `results/gpufe_verify/v2/v20_window_dev_p014_mp.json`：相容。調參檔（伸展）的開發結果很好（0.0028／0.0135 mm）；本次伸展那一份也很好，屈曲不好。調參只在伸展窗口上做過，這是預期得到的方向。
  - `docs/GPUFE_VERIFICATION_PLAN.md` V21 與第 5 節：相容。V21 維持未過。計畫 V20／V21 寫的是比「判定指標」（目標力矩那一刻的讀數），本次註冊的讀數是整個窗口到 t 4.0，比計畫嚴；探索性讀數見邏輯第 6 步，不改判定。
  - `human_study/DECISIONS.md` 2026-11-06 第 3 項與限制 R04：相容。本次結果不解除 R04。
  - `results/gpufe_verify/gate1c/gate1c_report.json`：待定。方塊測試法向力比 FEBio 高 3 %，成因未量化；它與屈曲窗口差異的關係沒有查。

## 四、邏輯

1. 三份都算到 t 4.0（1008、379、2046 s，都在時間上限 3000 s 內）；FEBio 的時間點 189、69、415 個全部踩到，另外因切半多踩 6、3、0 個中間點 → 沒有「算不出」（證據：results/gpufe_verify/v2/v21d_readout.json 的 complete、missed_febio_points、extra_points）
2. 容許值 L = max(5 % × FEBio 終點滑動量，0.02 mm) = 0.0611、0.0414、0.0204 mm；R1-終點 0.1283、0.0050、0.0235 mm；R1-全程 0.1283、0.0079、0.0235 mm → p093 與 p110 不符合 → 依註冊的總判定為「不通過」（證據：results/gpufe_verify/v2/v21d_readout.json 的 r1_end_mm、r1_max_mm、L_mm、verdict）
3. R2：C3 的 x 位置最大差 8.7 %、3.9 %、7.6 %，z 位置 18.2 %、0.2 %、1.5 % → 只有 p105 在 5 % 內（證據：results/gpufe_verify/v2/v21d_readout.json 的 r2_x、r2_z）
4. p093 的差在哪裡產生：窗口開頭差 0.012 mm；到 t 3.95 最大 0.053 mm（t 3.711）；最大差在 t 4.0。gpufe 在 t 3.976 那個增量用了 43 次迭代，滑動量一步倒退 0.034 mm；FEBio 整個窗口單步最大倒退只有 0.0004 mm。兩邊的 C3 垂直反力都離開了 −100 N（FEBio 最高到 −71.7 N，gpufe 到 −83.0 N），表示兩邊在這一段都有動態事件，但走向不同（證據：results/gpufe_verify/v2/v21d_history_explore.json）
5. p110 的差是慢慢累積的：窗口開頭 0.008 mm，t 3.90 時 0.023 mm，終點 0.0235 mm；超出容許值 0.003 mm，小於已知可偵測的 0.01 mm → 屬於「在門檻上」，單看這一份不能分辨過或不過（證據：results/gpufe_verify/v2/v21d_history_explore.json）
6. 探索性讀數（結果出來之後才算的，不是判定）：正式判定程式讀的是「反力矩到達目標力矩 1500 N·mm 那一刻」的狀態。那一刻兩邊滑動向量的差：p093 0.0217 mm（FEBio 0.886 mm 的 2.4 %），p110 0.0099 mm（FEBio 0.158 mm，小於 0.4 mm 不報百分比）；兩份伸展窗口的力矩到不了 1500 N·mm（p105 最大 592 N·mm），判定程式用的是窗口終點（證據：results/gpufe_verify/v2/v21_target_moment_explore.json）
7. 閘門 1（讀檔稽核 0 缺陷）與閘門 2（gate 1c 低載荷對照列、gate 1e 負對照、p062 回歸 961 次迭代）都成立 → 本次有效（證據：results/gpufe_verify/v2/v01_reader_audit_dev_holdout2.json、results/gpufe_verify/gate1c/gate1c_report.json、results/gpufe_verify/gate1e/gate1e_report.json、results/gpufe_verify/v2/v22_speed_regress2_p062_tied.json）
8. 程式版本：三個結果檔記的 commit 是 777d853（註冊的 commit）；`gpufe/` 目錄從 a27e693 到 777d853 沒有差異；跑後多了一個未追蹤的讀出程式 `gpufe/verify/v21_holdout_readout.py`（執行期間寫的，不被求解器載入）。dirty 標記為真的原因與註冊所列相同（證據：results/gpufe_verify/v2/logs/v21d_git_before.txt、results/gpufe_verify/v2/logs/v21d_git_after.txt）
9. 讀檔稽核對 p093 窗口沒有印出「FEBio 靜摩擦記憶開啟」那一欄（另兩份有）；p093 窗口的 FEBio 紀錄檔裡有靜摩擦記憶那兩行，所以它是開的。這只是稽核程式的顯示缺口，不影響閘門 1（證據：results/gpufe_verify/v2/v01_reader_audit_dev_holdout2.json）

事先預測的對錯：三份都算完（預測 65 %）→ 對。每份 R1 符合（預測 75 %）→ 三份裡只有一份。至少一份 R2 的 x 超過 5 %（預測 60 %）→ 對，兩份。預測的總判定「灰區」→ 實際「不通過」，比預測差。連同 V21a，我兩次都高估了屈曲窗口的一致程度。

## 五、尺度

- 本效應：R1-全程 0.128、0.008、0.0235 mm（FEBio 終點滑動量的 10.5 %、1.0 %、5.8 %）。
- 同批資料裡已知可偵測的效應：0.01 mm（註冊 V7）；V21a 用預設增量時的 R1-全程是 0.036–0.092 mm。
- 比值：2.10（最大的一份，p093 屈曲：0.1283 mm ÷ 容許值 0.0611 mm；另兩份是 0.19 與 1.15）。p093 超出容許值 0.067 mm，是已知可偵測效應的 6.7 倍，超出是真的。p110 只超出 0.003 mm，在門檻上。總判定「不通過」由 p093 決定。

## 六、不能宣稱

- 不能說 gpufe「已驗證」或可用來排名、判定：R04 維持，V21 未過。
- 不能說「踩 FEBio 的時間點就會一致」：伸展窗口是這樣，屈曲窗口不是。
- 不能說「在目標力矩那一刻差只有 2.4 %，所以其實過了」：那是結果出來之後才選的讀數，只能當下一次註冊的設計依據。
- 不能說 p093 在 t 3.976 的回彈是 gpufe 的錯或 FEBio 的錯：只知道兩邊在那一段都有動態事件而走向不同，成因沒有量化。
- 不能說 gpufe 用自己的增量也會和 FEBio 一致：V21a 已量到不一致。
- 不能說結果對時間增量已收斂，也不能說哪一邊比較準。
- 不能報速度比：FEBio 的時間只有窗口，gpufe 的時間是整個流程。
- 這三份保留輸入已經用掉；之後改程式再比，要另選保留輸入。
