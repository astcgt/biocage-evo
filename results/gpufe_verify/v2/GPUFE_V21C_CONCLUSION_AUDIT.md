# GPUFE_V21C 結論稽核

**稽核時間**：2026-12-13 16:33 (+0800)
**對應預先註冊**：results/gpufe_verify/v2/GPUFE_V21C_PREREGISTRATION.md
**判定**：無法判定

## 結論句

V21C 依註冊的閘門 4 作廢，判定詞記「無法判定」：B 臂有一個增量沒有收斂而被切成兩半（FEBio 的 3.14711 → 3.16028 這一步，gpufe 多踩了 3.153695），所以 B 臂不是完全踩 FEBio 的時間點（47 個區間裡 46 個相同）。
作廢不等於沒有數字。照實列出：預設增量（A 臂）在 t 3.5 的滑動向量與 FEBio 差 0.0228 mm；踩 FEBio 的時間點（B 臂，多一個點）差 0.0036 mm，是 A 臂的 16 %，也是容許值 0.010 mm 的 0.36 倍。這個方向與大小都指向「時間點不同」，但依註冊它不能寫成「已解釋」。

## 一、方法

- 器材量的物理量：gpufe 算出的滑動向量 s(t)（cage 全部節點位移的平均減 C4 終板節點位移的平均，mm），在隨動載荷步驟結束時（t 3.5）。
- 真值／比較對象的物理量：FEBio 對同一份輸入檔寫出的同一組節點的位移算出的同一個滑動向量（mm）。FEBio 是比較對象，不是真值。
- 同一種物理量嗎：是
- 若否，合法的統計量是：不適用

## 二、資料

**非統計結論**：一份輸入檔、兩臂各算一次，比兩個位移差（mm）與事先寫死的容許值 0.010 mm；比值的分母是容許值與 A 臂的差 0.0228 mm，都不是退化的分母（A 臂的差大於容許值，閘門 3 成立）。

- 樣本數：n = 1 份輸入檔（`physio_fric3/p014/case.feb`，摩擦係數 0.35），兩臂；FEBio 在這一步有 47 個收斂時間點。
- 覆蓋度：一個設計（調參設計 p014）、一個摩擦係數、只有隨動載荷步驟。不是保留輸入。

## 三、背景

- 這個結論必須與下列先前結果／文獻相容：
  - `results/gpufe_verify/v2/GPUFE_V21A_CONCLUSION_AUDIT.md`：相容。V21a 不通過的判定不變；本次沒有產生可以改寫它的結論。
  - `results/gpufe_verify/v2/v21a_window_start.json`：相容。它顯示差距出現在 t 3.0–3.5；本次的兩個數字與「差距來自這一步的時間點」同方向。
  - `results/gpufe_verify/v2/v20_window_dev_p014_inc2.json`：相容。註冊時列為待定的疑點（增量 0.025 時 C3 彈得比 FEBio 高）沒有妨礙 B 臂：B 臂的彈跳高度 x 0.287、z 0.889，FEBio 0.269、0.877。
  - `human_study/PI_PENDING_DECISIONS.md` 第 14 項（2026-11-22）：相容。FEBio 的滑動讀值對時間步敏感已有先例；本次沒有新增 FEBio 的量測。
  - `docs/GPUFE_VERIFICATION_PLAN.md` V21：相容。成因仍算「未量化」，V21 維持未過。
  - `human_study/DECISIONS.md` 2026-11-06 第 3 項與限制 R04：相容。本次結果不解除 R04。

## 四、邏輯

1. 兩臂都算到 t 3.5（閘門 2 成立）；A 臂 10 個增量、沒有切半；B 臂 48 個增量、切半 1 次（證據：results/gpufe_verify/v2/v20_window_v21c_A.json、results/gpufe_verify/v2/v20_window_v21c_B.json 的 stop = finished 與 counts）
2. A 臂 D_A = 0.0228 mm > 0.010 mm → 閘門 3 成立：這一份輸入檔上有差距可解釋（證據：results/gpufe_verify/v2/v21c_matched_points.json 的 arms.A.diff_end_mm）
3. B 臂在 FEBio 的 3.14711 → 3.16028 這一步不收斂，切成兩半後收斂 → B 臂的時間點比 FEBio 多一個 → 註冊的閘門 4「有切半則作廢」成立 → 判定作廢，不使用「已解釋」（證據：results/gpufe_verify/v2/v21c_matched_points.json 的 arms.B.cuts_in_step = 1、time_points_equal_febio = false 與 verdict）
4. 描述性數字（不是判定）：D_B = 0.0036 mm；步驟內最大差 0.0085 mm（t 3.147）；C3 彈跳高度 A 臂 x 0.239、z 0.858，B 臂 x 0.287、z 0.889，FEBio x 0.269、z 0.877 mm（證據：results/gpufe_verify/v2/v21c_matched_points.json）
5. 程式版本：兩個結果檔記的 commit 是 e30eb06 與 a981a29（註冊檔與補充的 commit）；`gpufe/` 目錄從 b6cc2c6 到 a981a29 沒有任何差異（`git diff --name-only b6cc2c6 a981a29 -- gpufe` 為空），所以求解器就是註冊寫的 b6cc2c6。dirty 標記為真，原因是註冊已列的兩個本次不用的檔案；跑前與跑後的 `git status` 相同（證據：results/gpufe_verify/v2/logs/v21c_git_before.txt、results/gpufe_verify/v2/logs/v21c_git_after.txt）
6. 閘門 1：gate 1、1b、1c、1d、1e 與 p062 回歸（961 次迭代）在 b6cc2c6 全過（證據：results/gpufe_verify/gate1c/gate1c_report.json、results/gpufe_verify/gate1e/gate1e_report.json、results/gpufe_verify/v2/v22_speed_regress2_p062_tied.json）
7. 註冊補充（16:23，讀數出來之前）裡有一句寫錯，在此更正：它說「V21a 的三份 FEBio 參考（`pilot_mu03rN`）是有開靜摩擦記憶的」。實際上只有**窗口**有開；窗口接續用的母流程存檔與 `pilot_mu03/p014_gpu1`、`p038_gpu1`、`p026_gpu0` 的存檔逐位元相同（sha256 相同），而那一批母流程的紀錄檔沒有靜摩擦記憶那一行。所以 V21a 與本次的 FEBio 母流程都是原廠黏著規則，gpufe 都是有記憶的規則；這一項不同在 V21a 的註冊裡也漏列了（證據：results/gpufe_verify/v2/GPUFE_V21C_PREREGISTRATION.md）

事先預測的對錯：A 臂 D_A > 0.010 mm（預測 85 %）→ 對。B 臂沒有切半（預測 70 %）→ 錯，切了一次，位置就在預測提到的 t 3.16 附近。B 臂 D_B ≤ 0.010 mm（預測 50 %）→ 數字上是，但因作廢不計。

## 五、尺度

- 本效應：D_B = 0.0036 mm（B 臂，t 3.5）；D_A = 0.0228 mm（A 臂）。
- 同批資料裡已知可偵測的效應：0.010 mm（註冊的容許值，高於靜態步驟結束時兩邊相差的 0.004 mm）。
- 比值：0.36（D_B ÷ 容許值 0.010 mm）。另一個比值 D_B ÷ D_A = 0.16。D_B 與靜態步驟留下的底（0.004 mm）同一個大小，表示在這一份上，踩同樣的時間點之後剩下的差已經分不出來源。

## 六、不能宣稱

- 不能說「V21a 的差距已解釋」：本次依註冊作廢。只能說「一份調參設計上的描述性結果指向時間點」。
- 不能說 V21a 或 V21 的任何小項通過；R04 維持，gpufe 不可用來排名或判定。
- 不能說「FEBio 的滑動量也隨增量改變」是本次量到的：本次沒有跑第二種增量的 FEBio。
- 不能把這一份（調參設計、摩擦係數 0.35）的數字外推到保留輸入或窗口內。
- 不能說兩種黏著規則（FEBio 原廠、gpufe 有記憶）在這一步沒有差：只看到合起來的差是 0.0036 mm，沒有分開量。
- 不能說哪一邊比較準：兩邊在這一步都還沒有對時間增量收斂（gpufe 增量 0.0025 時 C3 彈跳高度是增量 0.05 時的 2.4 倍）。
- B 臂不能重跑來「補過」這一關：每臂只跑一次。要正式回答，另寫註冊，並事先寫好切半時怎麼算。

## 勘誤（2026-12-13 18:26，獨立稽核之後；判定不變）

- 「不能宣稱」最後一點與註冊裡寫的「C3 彈跳高度是 2.4 倍」：2.4 倍是 C3 的 x 峰值（0.248 → 0.598 mm）。垂直方向（z 峰值）是 0.862 → 1.119 mm，1.3 倍。增量 0.0025 那一次停在 t 3.16，所以它的峰值只是下限。
- 註冊寫「兩次計算的報告都必須記到 b6cc2c6」，字面上不成立（報告記的是 e30eb06 與 a981a29，因為註冊與補充的 commit 移動了 HEAD）；實質條件（`gpufe/` 目錄與 b6cc2c6 無差異）成立，見邏輯第 5 步。
- 閘門 1 的關卡與 p062 回歸是在「之後提交成 b6cc2c6 的工作目錄」上跑的（16:15–16:19，提交在 16:19），報告本身沒有記 commit。
