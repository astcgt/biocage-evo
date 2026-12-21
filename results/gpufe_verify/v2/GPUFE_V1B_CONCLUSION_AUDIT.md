# GPUFE_V1B 結論稽核

**稽核時間**：2026-12-22 07:28 (+0800)
**對應預先註冊**：results/gpufe_verify/v2/GPUFE_V1B_PREREGISTRATION.md
**判定**：通過

## 結論句

V1 的「回顯比對」這一部分通過：110 個保留的運算資料夾，FEBio 印在紀錄檔開頭的 113584 個值，和 gpufe 讀同一份輸入檔後拿著的值逐一比對，缺陷 0（值不同 0、來路不明 0）；四個故意放的錯都被報出。
比對中看到一件 FEBio 自己改值的事：有摩擦的滑動接觸，輸入檔寫 `knmult` 0，FEBio 實際用 1（51 個摩擦資料夾各 2 筆，共 102 筆）。計畫項目 V1 整體仍是 DEV，因為階段切換測試還沒做。

## 一、方法

- 器材量的物理量：同一個模型參數的兩個值（FEBio 回顯的值、gpufe 讀到的值），同名同單位；相對差 1e-5 以內算相同。
- 真值／比較對象的物理量：FEBio 回顯的值（FEBio 建好的模型）。
- 同一種物理量嗎：是
- 若否，合法的統計量是：不適用

## 二、資料

**非統計結論**：逐值比對的確定性檢查，沒有抽樣分布也沒有分母；判定是缺陷數等於 0。

- 樣本數：n = 110 個運算資料夾（摩擦 42、黏死 57、8 圈 9、舊格式 2），是四個集合裡所有符合條件的資料夾扣掉開發用的 4 個；註冊名稱 `v01b_reg_echo` 跑一次，結束碼 0。
- 覆蓋度：110 個都讀完；值的分類：相同 73656、不進方程式 20786、用固定值 19040、FEBio 改值 102。回顯沒有的東西考不到：節點座標、元素連接、載荷曲線的點。
- 分母／虛無的分布形狀：不適用（見上面的非統計結論；results/gpufe_verify/v2/v01b_echo_reg.json）。

## 三、背景

- 這個結論必須與下列先前結果／文獻相容：
  - docs/GPUFE_VERIFICATION_PLAN.md：相容。V1 寫「節點、材料、曲線對 FEBio 回顯」；回顯只有節點數、元素數、曲線型式，座標與曲線的點考不到，已寫在不能宣稱。
  - results/gpufe_verify/v2/v01b_echo_dev.json：相容。開發 4 個資料夾 0 缺陷，註冊 110 個也是 0。
  - results/gpufe_verify/v2/v01_reader_audit_dev.json：相容。標籤層級的稽核在正式輸入檔 0 缺陷。
  - results/gpufe_verify/v2/v01c_auto_penalty_error.json：相容。自動懲罰找不到元素現在會報錯（五個情況都如預期）。
  - results/gpufe_verify/v2/GPUFE_V16_CONCLUSION_AUDIT.md：待定。V16 量到 gpufe 與 FEBio 的摩擦在一個算例差 1.05 %，原因沒有定案。這次看到 FEBio 在有摩擦時把 `knmult` 設成 1，滑移方向多一個高階項，gpufe 沒有這一項；它是不是那 1.05 % 的一部分，沒有測，只能算一個候選原因。

## 四、邏輯

1. 註冊 commit 03956ed 在先，運算在後（07:21 註冊，07:2x 執行）；程式是 commit 7e1e779 的版本；結束碼 0。來源紀錄的 `dirty_gpufe` 是 true，原因是別條工作線的 `gpufe/verify/v17g_hold_restart.py`。運算期間 GPU 0 上有我自己的一個開發運算在跑（V6 的開發，`dev_v6c_p014_b`）；本註冊只用 CPU、只做文字比對，不受影響（證據：results/gpufe_verify/v2/GPUFE_V1B_PREREGISTRATION.md、results/gpufe_verify/v2/v01b_echo_reg.json）
2. 閘門過：四個對照（材料值、接觸懲罰、步的容差各改 0.1 %，少一個節點）在清單第一個資料夾上各報出 1 筆缺陷；表格自我檢查過（`lsmin` 0.01、`lsiter` 5 等於原始碼的預設值）（證據：results/gpufe_verify/v2/v01b_echo_reg.json）
3. 主結果：110 個資料夾的 DIFFERS 與 UNKNOWN 合計 0 → 照註冊寫死的規則判「通過」（證據：results/gpufe_verify/v2/v01b_echo_reg.json）
4. FEBio 改值：102 筆都是 `knmult`（回顯 1、輸入 0），都在有摩擦的滑動接觸；黏死與舊格式的 59 個資料夾 0 筆。FEBio 原始碼（`FESlidingElasticInterface::Init`）寫「摩擦係數不為 0 時 knmult = 1」，而且這個值進到滑移方向的算式，不只是切線。gpufe 不讀 `knmult`（證據：results/gpufe_verify/v2/v01b_echo_reg.json、results/gpufe_verify/v2/v01b_echo_dev.json）
5. 分類表的兩個限制。一、沒有摩擦的接觸，`knmult` 一律歸「不進方程式」，所以它在那裡永遠不會被報成缺陷；理由（只進切線）是讀 FEBio 原始碼寫的，沒有另外測。二、剛體材料的 E 與 v 歸「不進方程式」：FEBio 的自動懲罰其實會用剛體的 E 與 v（面在剛體上時），gpufe 遇到這種面現在直接報錯，所以這個歸類只在「沒有接觸面在剛體上」時成立；7 個資料夾（每個集合至少 1 個）建解算器都沒有觸發報錯（證據：results/gpufe_verify/v2/v01c_auto_penalty_error.json、results/gpufe_verify/v2/v01b_echo_reg.json）
6. 只有 gpufe 拿著、回顯沒有的值：324 個材料的預應變梯度 F0（FEBio 不印）。這些沒有對到（證據：results/gpufe_verify/v2/v01b_echo_reg.json）
7. 預測對錯：1 對（通過，缺陷 0）；2 沒有發生（8 圈集合、舊格式都沒有新參數名，也沒有輸入檔與紀錄檔不同版的情況）；3 對（摩擦資料夾每個 2 筆，其餘 0）；4 對（證據：results/gpufe_verify/v2/GPUFE_V1B_PREREGISTRATION.md、results/gpufe_verify/v2/v01b_echo_reg.json）

## 五、尺度

- 本效應：缺陷 0 筆（110 個資料夾、113584 個值）。
- 同批資料裡已知可偵測的效應：改 0.1 % 的值報出 1 筆缺陷（四個對照各 1 筆）。
- **尺度例外**：這個結論是「缺陷 0 筆」，是計數，不是一個可以和已知效應相除的量。能說的尺度是偵測下限：相對差 1e-5（回顯的位數）；對照用的 0.1 % 是它的 100 倍，四個都被報出。

## 六、不能宣稱

- 不能說「V1 通過」：階段切換測試還沒做，V1 維持 DEV。
- 不能說節點座標、元素連接、載荷曲線的點、預應變梯度 F0 已經對過：FEBio 的回顯沒有這些。
- 不能說 gpufe 與 FEBio 的摩擦公式相同；也不能說 `knmult` 那一項就是 V16 差 1.05 % 的原因：那是沒有測的候選原因。
- 不能把「用固定值」「不進方程式」兩類的理由當成已測：本註冊只確認回顯值等於表裡寫的值，理由是讀程式寫下的。
- 分類表是看著 4 個開發資料夾定的，「FEBio 改值」這一類是看到差異後才加的；註冊用的 110 個資料夾沒有參與定表。
- 不能說 gpufe 已驗證或可用於排名與判定。限制 R04 與能力標籤不變。
