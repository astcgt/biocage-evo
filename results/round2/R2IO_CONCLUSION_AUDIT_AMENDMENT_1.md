# R2IO_CONCLUSION_AUDIT_AMENDMENT_1 結論稽核

**稽核時間**：2026-12-23 06:04 (+0800)
**對應預先註冊**：results/round2/R2IO_PREREGISTRATION_AMENDMENT_1.md
**判定**：不通過

（對應同主註冊的稽核 `results/round2/R2IO_CONCLUSION_AUDIT.md`：「未接通」寫成「不通過」，「部分接通」是「灰區」。本檔只管修訂 1 新增的那一段 L2b，判定依**第一次嘗試**。）

## 結論句

修訂 1 的 L2b（手寫規格的編譯網格設計 io_C02，測試編號 p913）第一次嘗試有一格卡住：FEBio 求解與建檔都完成，但讀數指令拿到案例資料夾而不是窗口資料夾，第一次讀出失敗。依修訂 1 的規則，這讓總判定成為「未接通」。
修改後重跑（同一支讀數程式、改給窗口資料夾）之後，L2b 的 FEBio 與 gpufe 兩格都走完，兩邊紀錄欄位相同；所以可以說「一個編譯網格的設計已從設計檔走到兩種求解器的讀數紀錄」，但要帶著「FEBio 的讀數是第二次」這個註記。

## 一、方法

- 器材量的物理量：L2b 兩格（FEBio + cuDSS、gpufe）各自有沒有由規定的指令鏈產生一份狀態 `read` 的讀數紀錄（有／沒有），以及中間有沒有失敗或手動的輸入輸出步驟。
- 真值／比較對象的物理量：修訂 1 沿用主註冊寫死的「走完／求解未完成／卡住」定義。
- 同一種物理量嗎：是
- 若否，合法的統計量是：不適用

## 二、資料

**非統計結論**：只有一個設計、一個窗口、兩格，每格是「有沒有走完」的單一次判斷；沒有比值，也沒有分母可以退化。

- 樣本數：n = 1 個設計（io_C02，p913，撐高 0.8 mm，伸展窗口），兩格。
- 覆蓋度：一個力學上普通的手寫規格（四條線寬、全硬料）；不是任何一臂的設計。屈曲窗口沒有跑。

## 三、背景

- 這個結論必須與下列先前結果／文獻相容：
  - `results/round2/R2IO_CONCLUSION_AUDIT.md`：相容。本檔是它的 L2b 那一段；判定、數字、限制都以那一份為準。
  - `results/round2/R2IO_PREREGISTRATION.md`：相容。判準與時間目標全部沿用；L2 的 FEBio 仍是「求解未完成」，所以重跑後最高也只到「部分接通」。
  - `docs/GPUFE_VERIFICATION_PLAN.md`：相容。限制 R04 維持；gpufe 的讀數只列出。
  - `ops/r2_round.py`：矛盾。它的讀數步驟有與手打指令相同的錯（給案例資料夾）。處理：已修正、加自我測試，並在真的窗口上跑過（見邏輯第 4 步）。

## 四、邏輯

1. p913 的置入在時限 90 分鐘內正常結束（3188.8 秒，約 53 分鐘），窗口輸入檔建好並通過關卡，伸展窗口正常結束（261.3 秒）→ FEBio 的求解與建檔完成（證據：results/round2/R2IO_timing.json、work/round2/io_check_1223/febio_lane_log.txt）
2. 第一次讀出的狀態是 `read_error`（指令給的是案例資料夾）→ 依定義這一格第一次是卡住 → 修訂 1 的規則：「L2b 有一格卡住：總判定未接通」（證據：results/round2/eval/io_check_1223/p913_extension_febio_cudss.first_attempt_wrong_folder.json）
3. 修改後重跑：同一支讀數程式、窗口資料夾，狀態 `read` → FEBio 這一格重跑後走完（證據：results/round2/eval/io_check_1223/p913_extension_febio_cudss.json）
4. 修正後的回合驅動程式讀數步驟：p913 伸展窗口的讀數與第 3 步相同；另外對 2026-12-11 的煙霧測試案例 p901 做開發性質的讀出，伸展與屈曲兩個窗口都讀得出來 → 預設的兩個窗口路徑都通（證據：results/round2/eval/io_check_1223/p913_extension_febio_cudss.driver_read_after_fix.json、results/round2/eval/io_check_1223/p901_flexion_febio_cudss.driver_read_dev.json、results/round2/eval/io_check_1223/p901_extension_febio_cudss.driver_read_dev.json）
5. gpufe：同一份窗口輸入檔只啟動一次，算到終點（544 秒，上限 3600 秒），紀錄狀態 `read`，沒有手動步驟 → 走完（證據：results/round2/eval/io_check_1223/p913_extension_gpufe.json、work/round2/io_check_1223/gpufe_lane_log.txt）
6. 兩邊紀錄的最上層欄位與 `readout` 欄位集合相同 → 格式一致（證據：results/round2/R2IO_timing.json 的 format_check）

與修訂 1 不同的地方：窗口用 4 執行緒、換到 6 號卡；我在「窗口建好、窗口還沒啟動」之間停掉自己的跑道，讓平台主線的 C 跑道先拿核心，再用同一支跑道程式接著跑（排程上的手動介入，沒有手改任何輸入檔或輸出檔）。

事先預測的對錯：L2b FEBio 走完（80 %）→ 求解算完，讀數第一次失敗。L2b gpufe 走完（65 %）→ 對。

## 五、尺度

- 本效應：置入用了 53 分鐘（3188.8 秒）。
- 同批資料裡已知可偵測的效應：修訂 1 事先寫死的時限 90 分鐘。
- 比值：0.59（53 ÷ 90）。置入在時限內結束，離時限還有 37 分鐘；但 4 號卡與核心是共用的，53 分鐘不是乾淨的牆鐘時間。

## 六、不能宣稱

- 不能說 L2b「第一次就走完」：FEBio 的讀數是第二次。
- 不能從 io_C02 一個例子說「格網文法的設計算得動」，也不能從 io_R01 一個例子說「算不動」。
- 不能把 gpufe 的讀數拿來排名或判定（R04）；兩邊後向位移 0.3461 與 0.3536 mm 的差只列出。
- 不能報兩個求解器的速度比。
- io_C02 不是任何一臂的設計，它的讀數與篩選標籤不是設計的結論。
