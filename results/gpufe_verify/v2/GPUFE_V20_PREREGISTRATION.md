# GPUFE_V20 的預先註冊

寫成時間：2026-12-14 09:33 (+0800)。**本檔在跑任何會產生結論的運算之前寫完並 commit。**

## 問題與為什麼要問
驗證計畫的 V20（gate 3，黏死 cage）：自製 GPU 求解器 gpufe 算「黏死」類別的兩個窗口（前屈、後伸），判定指標跟 FEBio 差多少。計畫的門檻是 ≤ 5 %（負責人定的，不動），而且 0 個判定翻轉。

為什麼現在問：開發設計 p000 上原本差 10.9 %。原因找到了，有兩個，都是 FEBio 這邊的行為：
1. FEBio 的自動罰則在斜的面上比公式小（剪切項重複算）。逐面量過，1861 個面，中位數差 1.2e-5（`v20_autopen_check_dev_p000.json`）。
2. FEBio 續算（restart）時把黏死重新黏一次（`v20_febio_restart_tie.json`）。這一組的 FEBio 窗口都是續算。

gpufe 照這兩件事做之後，四個開發設計的六個窗口都在 1.6 % 以內。現在要在沒看過的設計上問同一個問題。

**這一題問的範圍**：gpufe 用「FEBio 的罰則算法」加上「在續算時間重新黏一次」，能不能重現 FEBio 的續算窗口。不是問預設設定的 gpufe，也不是問 FEBio 的續算窗口對不對（那是負責人待決第 53 題）。

**與計畫的差別（照實寫）**：計畫寫「p062＋radial＋family B 共 3 設計」。p062 不在這一組 FEBio 續算資料裡。這裡用 5 個保留設計（p039、p046、p121、p131、p137），是這一組裡兩個窗口都正常結束、而且 gpufe 從沒算過的全部設計。面的型態：p131 整面硬（214.6 MPa）、p046 平面（斜度 4.8 與 8.1 度）、p039／p121／p137 軟硬混合。

## 資料與構築（事先寫死）
- 程式狀態：evo commit 1865b8e 之後加上本檔與 `gpufe/verify/v20_read.py` 的那一個 commit。`gpufe/` 與 HEAD 相同才跑（`regrun.sh` 會拒跑）。
- 參考：平台 `human_study/al_v2/tied_cov_split/` 的 FEBio 續算窗口，目錄 p039_gpu3、p046_gpu5、p121_gpu6、p131_gpu6、p137_gpu6，各取 `w_flexion` 與 `w_extension`。10 個窗口都已正常結束到 t 4.0（只讀記錄檔確認過）。這些檔案只讀不改。
- gpufe 的每一次計算：`v20_window.py <窗口的 case.feb> 3000 v20_<設計>_<窗口> plot=1 deterministic=true auto_penalty_modulus="febio" retie_at="restart"`。從頭算到 3.5（插入、放開、加載），在續算時間把兩個黏死重新形成，再算窗口到 4.0。續算時間由程式從 `restart.feb` 與輸入檔的步驟長度算出來，不是手填。其他選項都是預設值。GPU 0，`OMP_NUM_THREADS=2`，`CUBLAS_WORKSPACE_CONFIG=:4096:8`。
- 10 次計算，每個名字只跑一次（`regrun.sh` 一個名字只准一次）。沒算完的不重跑，照下面的規則算不通過。
- 讀數前的轉檔：`v19_plot.py gpufe <gpufe 的 run 目錄> <FEBio 窗口目錄> v20_<設計>_<窗口>`，兩邊用同一批判定程式（e04、e05、e03）。
- 只讀 FEBio 的三種前置檢查（都在註冊之後才對保留設計跑）：
  - `v01_reader_audit.py --tag v01_reader_audit_v20_<設計>`，兩個窗口的輸入檔。
  - `v20_autopen_check.py <FEBio 母目錄> v20ref_<設計>`：FEBio 的逐面罰則對 gpufe 的 'febio' 算法。
  - `v20_ref_spread.py <FEBio 窗口目錄> v20ref_<設計>_<窗口>`：參考自己的讀數有多穩（下面的 J）。

## 讀數（事先寫死）
由 `gpufe/verify/v20_read.py p039 p046 p121 p131 p137` 一次讀出，寫到 `v20_readout.json`。規則全在那支程式裡，這裡用白話再寫一次。

每個窗口比這幾個數字（gpufe ÷ FEBio − 1）：
1. e04 的 `mu_squeeze`（這一組的判定數字：要多少摩擦才不會被擠出去）。
2. e04 的 `N_total`（兩個面的總正向力）。
3. e05 的 `peak`（壓縮讀值的峰值）。
4. 驅動力矩 `M_at_target`：只在 FEBio 的窗口沒到目標力矩時比（那時讀的是 t 4.0 的力矩）。
- e03 的 `mu_drop` 只列出來，不進判準（開發時它在到達目標的窗口算不完）。

界限：每個數字 |差| ≤ 5 %。分母太小時改用絕對界限（下限 × 5 %）：`mu_squeeze` 的 FEBio 值 < 0.005、`peak` < 0.05、`N_total` < 10 N、力矩 < 50 N·mm。

參考有效性（只看 FEBio）：J = |讀數用到的兩個輸出狀態的 `mu_squeeze` 之差| ÷ |讀數|。到達目標的窗口，是夾住目標力矩的兩個狀態；沒到達的，是最後兩個狀態。**J > 5 % 的窗口，它的 `mu_squeeze` 不計入**（參考自己就抖得比門檻大，考不了這個門檻），其他數字照算。開發窗口的 J：3.65 %、2.3 %、1.7 %、0.6 %、0.06 %、0.01 %。

判定翻轉（要 0 個）：
- (a) 每個窗口「有沒有到目標力矩」兩邊要一樣。
- (b) 每個設計「哪一個窗口的 `mu_squeeze` 比較大」兩邊要一樣；只在 FEBio 的兩個值相差超過 10 % 時才算。

## 尺規驗證（七關）
**V1 量綱**：比的是同一支判定程式對兩個求解器輸出算出來的同一個數字，同單位，相除是無因次的百分比。問題問的就是這個差。
**V2 虛無非退化**：不是統計檢定，沒有虛無分布。對照是「這個檢查會不會不過」：p000 上用舊的罰則算法、不重黏，`mu_squeeze` 差 −10.9 %，超過門檻；只改罰則差 −2.6 % 與 −5.1 %；只重黏差 −8.6 % 與 +7.5 %。四種組合的數字不一樣，讀數不是常數。
**V3 虛無形狀**：不適用（沒有分布）。分母退化用上面的絕對下限處理；開發時 `mu_squeeze` 最小 0.019，離下限 0.005 很遠。
**V4 可達性**：可達。開發的六個窗口最大差 1.6 %（計入的數字）。門檻 5 % 是計畫裡負責人定的，不是從這些結果反推的。
**V5 可比性**：兩邊是同一份輸入檔、同一批判定程式、同一個讀數時間規則。不同的只有求解器。FEBio 是續算，gpufe 是連續算加重黏，這個差別就是本題要考的仿真。
**V6 複合分數**：不適用（沒有加權和；每個數字各自對門檻）。
**V7 尺度對比**：已知可偵測的效應：罰則算法的差在 p000 上讓 `mu_squeeze` 動 8 個百分點，重黏動 3 到 5 個百分點。門檻 5 % 比前者小、跟後者同級，所以兩個仿真缺一個就大概會不過。參考自己的抖動（J）最大看過 3.65 %，所以另外設了 J 的有效性規則。

## 閘門與判準（對照不過就作廢，提前結束、不看主結果）
閘門（任何一個不過，整題判「算不出」，不挑設計、不丟設計）：
- G1 讀檔稽核：5 個設計的兩個窗口輸入檔都 PASS（0 個 DEFECT、0 個 UNKNOWN）。
- G2 罰則算法：`v20_autopen_check` 對每個設計是 PASS 或 NO DATA（面沒有進入滑動接觸、沒東西可量）。出現 FAIL 就是 'febio' 算法對那個設計不成立，整題作廢。
- G3 續算時間：每一次算完的 gpufe 計算，報告裡 `retie_at` 是 [3.5]，而且兩個黏死都重新形成。
- G4 參考有效性檔：10 個窗口的 J 都算得出來。
- `regrun.sh` 拒跑（註冊沒 commit、`gpufe/` 與 HEAD 不同、preflight 不過）就不算跑過。

判準：
- 「通過」：閘門全過；`mu_squeeze` 有效的窗口 ≥ 8 個（10 個裡）；每個計入的數字都在界限內；0 個翻轉。
- 「不通過」：閘門全過、有效窗口 ≥ 8，但有任何一個計入的數字超過界限，或有翻轉，或有任何一次 gpufe 計算沒算完（沒算完算不通過，不算缺資料）。
- 「算不出」：閘門不過，或 `mu_squeeze` 有效的窗口 < 8 個。
- 門檻（5 %、下限、J 5 %、10 %、8 個）在跑之前凍結，不因結果移動。不通過就照實記，V20 維持未通過。

## 背景一致性（這個預測要對得上誰）
- results/gpufe_verify/v2/v19_gpufe_dev_v20k_p000_flexion_fbpen_retie.json：相容。開發設計 p000 前屈，同一組設定，`mu_squeeze` 差 +0.6 %。
- results/gpufe_verify/v2/v19_gpufe_dev_v20k_p000_extension_fbpen_retie.json：相容。p000 後伸，差 −0.2 %。
- results/gpufe_verify/v2/v19_gpufe_dev2_v20k_p012_flexion.json：相容。軟面設計 p012 前屈，差 +1.2 %。
- results/gpufe_verify/v2/v19_gpufe_dev2_v20k_p037_extension.json：相容。軟硬混合面 p037 後伸，差 −0.9 %。
- results/gpufe_verify/v2/v19_gpufe_dev2_v20k_p010_extension.json：相容。平面設計 p010 後伸，差 −0.1 %；但 C3 的水平位置差 12 µm，比其他設計大，平面設計（保留的 p046）是我比較沒把握的。
- results/gpufe_verify/v2/v20_autopen_check_dev_p000.json：相容。FEBio 的逐面罰則等於 'febio' 算法。
- results/gpufe_verify/v2/v20_febio_restart_tie.json：相容。FEBio 續算會重黏（小模型上證明過）。
- results/gpufe_verify/v2/v20_febio_split_vs_unsplit_dev.json：待定。FEBio 對 FEBio 的成對比較說重黏影響 < 1 %，那是硬面設計；p000 上 gpufe 估 3 到 5 %。保留設計的面比 p000 硬，影響應該在兩者之間，這一題量不到（沒有不重黏的 FEBio 窗口）。

## 事先預測（對錯都記）
- 整題「通過」：70 %。
- 計入的數字裡最大的 |差| 小於 3 %：60 %。
- 至少一個窗口的 `mu_squeeze` 因為 J > 5 % 不計入：35 %。
- p046（平面）的罰則檢查是 NO DATA：60 %。
- 出現判定翻轉：5 %。
- 最大的差出現在 p046：40 %。

## 不可以用來說的話
- 不能說「預設設定的 gpufe 通過 V20」。通過的是加了兩個仿真選項的設定。預設值要改的話，之前通過的項目要用新預設重新確認。
- 不能說 FEBio 的續算窗口是對的。續算重黏是 FEBio 這邊的缺陷（待決第 53 題）；這裡只考 gpufe 能不能重現它。
- 不能推到側彎與軸向旋轉窗口：gpufe 的關節只做了 Ry。
- 不能推到連續算的窗口，也不能推到比 p000 更軟或更斜的面。
- 不能拿 gpufe 的數字去排名或下判定：限制 R04 不變，能力標籤 GPUFE 維持暫停。
- 5 個設計、10 個窗口，不是統計結論。

## 輸出
- results/gpufe_verify/v2/v20_window_v20_<設計>_<窗口>.json、v19_gpufe_v20_<設計>_<窗口>.json（各 10 份）
- results/gpufe_verify/v2/v20_ref_spread_v20ref_<設計>_<窗口>.json（10 份）、v20_autopen_check_v20ref_<設計>.json（5 份）、v01_reader_audit_v20_<設計>.json（5 份）
- results/gpufe_verify/v2/v20_readout.json（總表與判定）
- results/gpufe_verify/v2/logs/v20_*.{before,after}.txt、.log、.done
- results/gpufe_verify/v2/GPUFE_V20_CONCLUSION_AUDIT.md（跑完之後的結論稽核）
