# TIE5357 的預先註冊

寫成時間：2026-12-14 11:46 (+0800)。**本檔在跑任何會產生結論的運算之前寫完並 commit。**

## 問題與為什麼要問
平台待決第 53 題與第 57 題，PI 2026-12-14：「全部依照建議，全部你需要的授權，不用停下來問我，做到完成結束」（兩題的建議都是甲）。
- 第 53 題（重黏）：FEBio 從存檔重啟窗口時，會在當下位置把黏死介面重新黏一次（`FETiedElasticInterface::Serialize` 不把「已黏」旗標寫進重啟檔；小模型重啟後介面重疊量變 1.96 倍）。黏死配置的六個窗口都是重啟窗口。問題：對籠面最軟的 2 個設計，「不重啟、一路算下去」的前屈窗口，判定數字（所需摩擦係數 mu_squeeze）與重啟窗口差多少？超過 2 % 嗎？
- 第 57 題（自動罰則）：FEBio 的自動罰則在斜面上比公式小（斜 10 度剩 0.80 倍）。問題：籠面軟的一個設計，接觸罰則乘 2，六個黏死窗口的 mu_squeeze 差多少？這個差當作黏死配置精度預算的一項。
圖像：第 53 題像量「把鎖緊的螺絲鬆開、原地重鎖」會不會改變讀數；第 57 題像把「防穿透的虛擬彈簧」換成兩倍硬，看讀數動多少。

## 資料與構築（事先寫死）
- 選設計的規則（寫死）：TIEDCOV 讀值（results/method/slipout/tiedcov/<設計>_gpu*__flexion.e04.json）中，前屈窗口到達目標、且 mu_squeeze ≥ 0.01 的設計，依籠面軟側模數 E_soft（平台 tied_cov_split/<設計>_params.json）由小到大；參數與已選設計完全相同的重複設計跳過；同值取編號小的。mu_squeeze 下限 0.01 的理由：2 % 的相對門檻在讀值 0.005 時只有 0.0001，低於讀值雜訊（NUM-07 量到的兩種算法差 0.0004–0.0006），沒有鑑別力。結果：p000（E_soft 1.715 MPa，前屈 mu_squeeze 0.0220）、p131（E_soft 2.237 MPa，0.0231）。被下限排除的更軟設計：p049（= p089 = p141，同一設計）與 p108，前屈 mu_squeeze 0.0049 與 0.0079。p131 是 gpufe V20 的保留設計，V20 已在 2026-12-14 判讀完，保留設計已用完；本測試是 FEBio 對 FEBio，不碰 gpufe。
- 第 53 題臂 C（連續）：平台新集合 human_study/al_v2/pilot_tie53c/<設計>。參數檔 = tied_cov_split/<設計>_params.json，只改兩個鍵：physio_split false（不拆窗、不重啟）、physio_windows ["flexion"]（插入後只接前屈一個動作）。現行 h14 建模，h24 必須通過。
- 第 57 題臂 P（罰則 ×2）：平台新集合 human_study/al_v2/pilot_tie57/p000。參數檔 = tied_cov_split/p000_params.json，只改 penalty 10.0 → 20.0（全部接觸對的罰則因數，含黏死介面與滑動接觸；auto_penalty 不變）。拆窗六個窗口，流程與 tied_cov_split 相同。
- 設定類別（一次編輯，只新增）：pilot_tie53c/ = tied_cov_split 類別 + physio_split false + physio_windows ["flexion"]；pilot_tie57/ = tied_cov_split 類別 + penalty 20.0。同一次編輯另加 MU03_DT_STEP 的 pilot_mu03rdt5/（見該檔）。編輯後立刻對所有已建、未開跑的運算重做 h24。
- 對照（已存，不重跑）：TIEDCOV 的 tied_cov_split/p000_gpu5 與 tied_cov_split/p131_gpu6（同一個執行檔 cbuild、同一套建模程式）。
- 建構閘門（寫死，程式 ops/tie5357.py gate）：
  - 臂 C：新模型的 case.feb，在第一個動作步驟（physio_flexion）之前的全部內容，去掉 `<plot_level>PLOT_STEP_FINAL</plot_level>` 之後，要與 tied_cov_split/<設計>/case.feb 相同；載荷曲線只允許 21 號、22 號的數值寫法與最後一點不同，以及對照多出 23–27 號（其他窗口的振幅）。21、22 號在 3.0–4.0 秒的值要相同。前屈步驟的轉角目標（prescribe_Ry 的值）要與對照的 w_flexion/restart.feb 相同（臂 C 的步驟多一段 4.0–4.5 秒的回程，不讀）。
  - 臂 P：新模型的 case.feb 與每個 w_*/restart.feb，把罰則 20.0 換回 10.0 之後，要與 tied_cov_split/p000 的對應檔逐位元相同。
- 執行：ops/tie5357_lane.sh（與本檔同一個 commit），一條 lane，GPU 從 3、5、6 中選一張，4 核心，經 wait_quota.sh 排隊；h18 執行（h24 在 h18 內再查一次）。**每個運算只跑一次**；中斷或被看門狗停掉都記「算不出」，不重跑。順序：pilot_tie53c/p000、pilot_tie53c/p131、pilot_tie57/p000。

## 讀數（事先寫死）
- 讀數程式 ops/tie5357.py read（與本檔同一個 commit）：對每個運算用 methods/e04_dislocation.py 的 main（與 TIEDCOV 讀數 ops/tiedcov_read.py 相同的呼叫），取窗口的 mu_squeeze、N_total、target_reached、posterior_rim_posterior_mm。
- 第 53 題：每個設計，前屈 mu_squeeze 的相對差 r = (C − 對照) / 對照。判定（每個設計）：|r| ≤ 2 % →「維持」（不改 FEBio，只在報告註明）；|r| > 2 % →「不通過」（照第 53 題甲做 FEBio 測試版執行檔，並列出受影響的黏死窗口）。任一臂沒有前屈讀值 →「算不出」。兩設計的總判定取較差者（不通過 > 算不出 > 維持）。
- 第 57 題：六個窗口中兩邊都到達目標的窗口，算 |Δmu| = |P − 對照|。精度預算項 = 這些窗口 |Δmu| 的最大值（同時記相對差）。判定：最大值 ≤ 0.005（篩檢灰帶 0.140 ± 0.005 的半寬）→「通過」；> 0.005 →「不通過」（黏死配置的篩檢灰帶要加寬，另案處理）。兩邊都到達的窗口少於 3 個 →「算不出」。
- 描述（不進判定）：t 3.5 狀態的 C3 剛體位置與轉角差（C3pot.txt）、後方平移差；沒到達目標的窗口在相同終點時間的 mu_squeeze 差。

## 尺規驗證（七關）
**V1 量綱**：第 53 題問「判定數字差多少」，讀的就是判定數字 mu_squeeze（無因次）；第 57 題同。
**V2 虛無非退化**：虛無是「兩種算法相同」。已知的對照差不是零：NUM-07（p062，硬面）連續對拆窗 mu_squeeze 差最大 0.00062、相對 0.5–0.7 %（後伸 2.7 %，值 0.014）；第 53 題證據三 p121 −0.8 %、p039 −0.09 %。讀數分辨得出 1 % 級的差。
**V3 虛無形狀**：不是統計檢定；每個比較只有一對運算，沒有分布。相對差的分母是對照的 mu_squeeze，用 ≥ 0.01 的下限避免分母接近零。
**V4 可達性**：2 % 是 PI 選定的第 53 題門檻；0.005 是平台既有的灰帶半寬；都不由本次結果界定。gpufe 的估計（p000 前屈 +2.6 % 到 +3.2 %；罰則約 9 %）表示兩邊都可能達到。
**V5 可比性**：臂 C 與對照只差「拆窗重啟」與否（建構閘門保證插入段相同）；臂 P 與對照只差罰則因數。同一個執行檔、同一套讀數程式、同樣 4 核心。不同點：臂 C 的步驟多一段回程（4.0 秒之後，不影響 4.0 秒前的讀值）。
**V6 複合分數**：不適用（單一讀值）。
**V7 尺度對比**：已知可偵測的效應：NUM-07 相對 0.5–0.7 %、證據三 0.09–0.8 %。門檻 2 % 是它們的 3 倍以上；差小於 0.5 % 時只能說「與硬面設計同級」，不能說「沒有效應」。

## 閘門與判準（對照不過就作廢，提前結束、不看主結果）
- 閘門 1（建構）：上面的建構閘門。不過 → 該臂不跑，記「無法判定」。
- 閘門 2（讀數重現）：ops/tie5357.py read 對對照資料夾重讀，mu_squeeze 要與 TIEDCOV 已存讀值（results/method/slipout/tiedcov/）相同到 1e-9。不過 → 全部「無法判定」。
- 閘門 3（插入段一致，臂 C）：t ≤ 3.5 的 C3pot.txt 各列與對照相同到 1e-6（相對）。不過 → 臂 C 照算，但結論寫明插入段不同，不能把差全部歸給重黏。

## 背景一致性（這個預測要對得上誰）
- 平台 human_study/PI_PENDING_DECISIONS.md 第 53 題證據二（小模型重啟後重疊量 1.96 倍、力掉 5.7 %）：相容，本次在實際模型量它的大小。
- 平台 human_study/PI_PENDING_DECISIONS.md 第 53 題證據三（p121 −0.8 %、p039 −0.09 %，硬面，舊執行檔）：相容，本次換軟面、現行執行檔。
- 平台 human_study/platform_capabilities.json NUM-07（p062 連續對拆窗，差最大 0.00062）：相容，同一種比較的硬面設計。
- 平台 human_study/PI_PENDING_DECISIONS.md 第 53 題 09:18 更新（gpufe 估 p000 前屈 +3.2 %）：待定，gpufe 的估計不是 FEBio 量測（限制 R04）。
- 平台 human_study/PI_PENDING_DECISIONS.md 第 57 題（罰則中位 0.80 與 0.58 倍；gpufe 估 p000 黏死前屈約 9 %）：待定，同上。
- results/method/fric/precision_budget.json（真實摩擦配置已有「罰則 ×2」一項）：相容，本次補黏死配置的同一項。

## 事先預測（對錯都記）
- 第 53 題：p000 前屈 mu_squeeze 連續比重啟大 2–4 %（「不通過」）；p131 在 1–3 % 之間。總判定是「不通過」的機率約一半。
- 第 57 題：p000 六個窗口 |Δmu| 最大 0.001–0.003，相對 5–10 %；判定「通過」。

## 不可以用來說的話
- 不能說「重黏對所有黏死窗口的影響都小於某個百分比」：只量 2 個軟面設計的前屈。
- 不能說「罰則 ×2 的差就是 FEBio 自動罰則偏軟造成的誤差」：×2 是敏感度，不是改正後的值。
- 不能用這些讀值改任何設計的判定：判定流程不讀 pilot_tie53c、pilot_tie57。
- gpufe 的估計不能拿來當本次的對照或佐證（限制 R04）。

## 輸出
- results/method/fric/tie5357/（每個運算的 e04 讀值）、results/method/fric/tie5357_readout.json（判定、差值、閘門結果）。
- 結論稽核 results/method/fric/TIE5357_CONCLUSION_AUDIT.md（postflight）。
- 平台紀錄：DECISIONS、PI_PENDING 第 53、57 題的結果行；第 57 題的預算項寫進黏死配置的精度說明（NUM-17 是真實摩擦配置，不動）。
