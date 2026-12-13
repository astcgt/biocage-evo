# GPUFE_V21A 結論稽核

**稽核時間**：2026-12-13 15:40 (+0800)
**對應預先註冊**：/raid/jupyter-alz.ee09/projects/claude-work/biocage-evo/results/gpufe_verify/v2/GPUFE_V21A_PREREGISTRATION.md
**判定**：不通過

## 結論句

V21a（gpufe 與 FEBio 在真實摩擦生產輸入檔上的滑動量比較）不通過。
三份保留輸入 gpufe 都算到 t 4.0。窗口終點的滑動向量與 FEBio 差 0.013、0.028、0.036 mm（FEBio 終點滑動量的 1.7 %、2.1 %、4.2 %），都在容許值內；但窗口內最大差 0.041、0.092、0.036 mm，其中兩份超過容許值（0.039、0.067 mm）。
差異在窗口開始之前就存在：隨動載荷步結束時（t 3.5）FEBio 的滑動量約為 gpufe 的兩倍（0.093 對 0.047 mm、0.032 對 0.017 mm），成因還沒量化。

## 一、方法

- 器材量的物理量：gpufe 算出的滑動向量 s(t)（cage 全部節點位移的平均減 C4 終板節點位移的平均，mm），線性內插到 FEBio 的輸出時間。
- 真值／比較對象的物理量：FEBio 對同一份輸入檔寫出的同一組節點的位移，算出的同一個滑動向量（mm）。FEBio 是比較對象，不是真值。
- 同一種物理量嗎：是
- 若否，合法的統計量是：不適用

## 二、資料

**非統計結論**：只有三份保留輸入，逐份比位移差（mm）與事先寫死的容許值；百分比的分母是 FEBio 的終點滑動量 0.785、1.331、0.864 mm，都大於 0.4 mm，沒有退化。

- 樣本數：n = 3 份保留輸入（p038 伸展、p038 屈曲、p026 伸展），各 41、114、39 個 FEBio 輸出時間。
- 覆蓋度：兩個設計、兩個載荷方向、一個摩擦係數（0.3）。調參檔 p014 另列，不算證據。

## 三、背景

- 這個結論必須與下列先前結果／文獻相容：
  - `docs/GPUFE_VERIFICATION_PLAN.md` V21：相容。門檻 5 % 照計畫；本次只做「與 FEBio 比」一小項，結果是不通過，V21 維持未過。
  - `results/gpufe_verify/v2/v20_window_dev_p014_full1.json`：相容。調參檔終點差 0.54 %、全程 2.9 %；保留輸入比它差（終點 1.7–4.2 %、全程 4.2–6.9 %），這是在調參檔上定規則時該預期的方向。
  - `results/gpufe_verify/gate1c/gate1c_report.json`：待定。方塊測試法向力比 FEBio 高 3 %，成因未量化；它與本次差異的關係還沒查。
  - `human_study/DECISIONS.md` 2026-11-06 第 3 項與限制 R04：相容。本次結果不解除 R04。
  - `results/gpufe_verify/v2/GPUFE_V22_CONCLUSION_AUDIT.md`：相容。V22 量黏死檔的速度，本次量摩擦檔的滑動量，互不取代。

## 四、邏輯

1. 三份保留輸入都算到 t 4.0、沒有略過的增量 → 沒有「算不出」（證據：results/gpufe_verify/v2/v20_window_v21a_p038_ext.json、results/gpufe_verify/v2/v20_window_v21a_p038_flex.json、results/gpufe_verify/v2/v20_window_v21a_p026_ext.json 的 stop = finished、t_end = 4.0）
2. 容許值 L = max(5 % × FEBio 終點滑動量，0.02 mm) = 0.0393、0.0666、0.0432 mm；R1-終點 0.0133、0.0283、0.0361 mm 都 ≤ L；R1-全程 0.0409、0.0916、0.0361 mm，前兩份 > L → 兩份 R1 不符合 → 依預先註冊的總判定為「不通過」（證據：results/gpufe_verify/v2/v20_window_v21a_p038_ext.json、results/gpufe_verify/v2/v20_window_v21a_p038_flex.json、results/gpufe_verify/v2/v20_window_v21a_p026_ext.json 的 compare.cage_vs_c4_mm）
3. R2：C3 的 x 位置最大差 14.5 %、9.9 %、14.0 %（> 5 %），z 位置 0.5 %、0.5 %、0.8 % → 即使 R1 全符合，也只會是「灰區」（證據：results/gpufe_verify/v2/v20_window_v21a_p038_ext.json 的 compare.c3）
4. 各步結束時的滑動向量：t 1 相同（差 ≤ 0.0001 mm）；t 2 與 t 3 差 0.004 mm；t 3.5 差 0.047、0.047、0.016 mm，FEBio 約為 gpufe 的兩倍 → 差異主要在隨動載荷步（t 3.0–3.5）產生，窗口內的最大差出現在窗口開頭（伸展）或滑動最快的時段（屈曲，gpufe 的滑動曲線比 FEBio 晚約 0.02 個時間單位）（證據：results/gpufe_verify/v2/v21a_window_start.json）
5. 閘門 1（讀檔稽核 0 缺陷）與閘門 2（gate 1c 低載荷對照列、gate 1e 負對照）都成立 → 本次有效（證據：results/gpufe_verify/v2/v01_reader_audit_dev_holdout.json、results/gpufe_verify/gate1c/gate1c_report.json、results/gpufe_verify/gate1e/gate1e_report.json）
6. 程式版本：求解器檔案與 commit 64e776b 相同。三個結果檔的 dirty 標記為真，原因是 `gpufe/verify/v17g_hold_restart.py`（別的工作階段的未提交修改）與未追蹤的 `gpufe/verify/v03_materials.py`；第三份執行期間（15:41:36）`gpufe/newton.py` 加了一個預設不生效的開發選項，該行程 15:41:10 已載入完畢（證據：results/gpufe_verify/v2/v20_window_v21a_p026_ext.json 的 prov.time）
7. 啟動紀錄：第一份在 15:14 啟動後不到一分鐘被我停掉（preflight 回報載入檢查不通過，原因是執行檔在被匯入時就讀命令列參數）；修正只動執行檔的參數處理（commit da44cb2），沒有讀任何結果，15:16 重新啟動後每份只跑一次（證據：results/gpufe_verify/v2/GPUFE_V21A_PREREGISTRATION.md）

事先預測的對錯：三份都算完（預測 60 %）→ 對。每份 R1 符合（預測 75 %）→ 三份裡只有一份。R2 的 x 超過 5 %（預測 70 %）→ 三份都超過。預測的總判定「灰區」→ 實際「不通過」，比預測差。

## 五、尺度

- 本效應：R1-全程 0.041、0.092、0.036 mm（終點滑動量的 5.2 %、6.9 %、4.2 %）；R1-終點 0.013、0.028、0.036 mm。
- 同批資料裡已知可偵測的效應：0.01 mm（預先註冊 V7：調參檔上兩種圓角寬度流程的差）。
- 比值：1.38（最大的一份，p038 屈曲：全程差 0.0916 mm ÷ 容許值 0.0666 mm；另兩份是 1.04 與 0.84）。p038 屈曲超出容許值 0.025 mm，是已知可偵測效應 0.01 mm 的 2.5 倍，超出是真的。p038 伸展只超出 0.0016 mm，小於 0.01 mm，屬於「在門檻上」，單看這一份不能分辨過或不過；總判定「不通過」由屈曲那一份決定。

## 六、不能宣稱

- 不能說 gpufe「已驗證」或可用來排名、判定：R04 維持，V21 未過。
- 不能說「終點差在 5 % 內所以 V21a 通過」：事先寫死的規則要求終點與全程都在容許值內。
- 不能說差異的成因已經知道：只知道它在隨動載荷步產生。增量大小（gpufe 0.05，FEBio 0.003–0.03）、FEBio 剛體在靜態步累積的速度、置入時的 0.004 mm 差，都還只是候選。
- 不能說 gpufe 比 FEBio 準或不準：FEBio 自己的滑動量也隨增量數改變（計畫 V17）。
- 不能報速度比：FEBio 的時間只有窗口，gpufe 的時間是整個流程。
- 這三份保留輸入已經用掉；之後改程式再比，要另選保留輸入。

## 補記（2026-12-13 16:35，判定不變）

- 註冊的「可比性」漏列一項：三份 FEBio 參考的**窗口**有開靜摩擦記憶，但窗口接續用的**母流程**（t 0–3.5）沒有開。母流程存檔與 `pilot_mu03/p038_gpu1`、`pilot_mu03/p026_gpu0` 的存檔 sha256 相同，而那一批的紀錄檔沒有靜摩擦記憶那一行。gpufe 全程都用有記憶的規則。所以 t 3.5 的差距裡，除了時間點不同，還可能含兩種黏著規則的差；兩者沒有分開量。
- 這三份的 FEBio 母流程增量紀錄其實存在（上述兩個目錄的 `case.log`：109 與 68 個增量），當時沒有找到。之後量化成因可以用它。
- 之後的量化（`GPUFE_V21C_CONCLUSION_AUDIT.md`，調參設計 p014、摩擦係數 0.35）依註冊作廢；描述性數字是預設增量差 0.0228 mm、踩 FEBio 時間點差 0.0036 mm。它不改本份的判定。

## 補記二（2026-12-13 18:26，獨立稽核之後；判定不變）

- 結論句的「FEBio 的滑動量約為 gpufe 的兩倍（0.093 對 0.047 mm、0.032 對 0.017 mm）」是 x 分量。註冊的讀數是向量：t 3.5 時 0.098 對 0.053 mm（1.8 倍）、0.039 對 0.025 mm（1.6 倍）。
- 本檔開頭的稽核時間 15:40 是建立範本的時刻；內容是在第三份結果（15:47）與 `v21a_window_start.json`（15:48）之後填的。
- 程式版本無法由紀錄檔驗證：這一次沒有留跑前跑後的 `git status`；邏輯第 6 步的說明是唯一的依據。之後的註冊執行（V21C、V21D、階段 1A、V3）都有留。
