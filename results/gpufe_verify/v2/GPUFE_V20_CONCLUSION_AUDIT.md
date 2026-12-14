# GPUFE_V20 結論稽核

**稽核時間**：2026-12-14 09:44 (+0800)
**對應預先註冊**：results/gpufe_verify/v2/GPUFE_V20_PREREGISTRATION.md
**判定**：算不出

## 結論句

V20 的第一次註冊判「算不出」：閘門沒過，照註冊提前結束，gpufe 在 5 個保留設計上一次都沒有算，主結果沒有看。
沒過的原因有三個，都在我寫的檢查規則這一邊，不在求解器：(1) 讀檔稽核 5 個設計都通過，但讀數程式找錯檔名；(2) 罰則算法檢查在 p121 的下面那一面，中位數差 1.2e-4，我事先寫的界限是 1e-4；(3) 參考有效性的量 J 在 10 個窗口裡有 3 個超過 5 %，有效窗口只剩 7 個，不到規定的 8 個。
V20 維持未通過。門檻沒有動。

## 一、方法

- 器材量的物理量：三個只看 FEBio 檔案的前置檢查。讀檔稽核（輸入檔的每個項目有沒有被讀到，計數）；FEBio 結果檔裡每個面的罰則（壓力 ÷ 穿透量，N/mm³）對 gpufe 的 'febio' 算法（同單位，相對差）；FEBio 窗口裡讀數用到的兩個狀態的 mu_squeeze 之差 ÷ 讀數（無因次）。
- 真值／比較對象的物理量：事先寫死的界限（0 個缺漏；相對差中位數 1e-4、最大 5e-3；J 5 %）。
- 同一種物理量嗎：是
- 若否，合法的統計量是：不適用

## 二、資料

**非統計結論**：每個檢查是一個設計或一個窗口的一個數字對一個事先寫死的界限，沒有抽樣分布，也沒有會退化的分母。

- 樣本數：n = 5 個保留設計（p039、p046、p121、p131、p137），10 個 FEBio 窗口；20 個註冊名字各跑一次（5 個讀檔稽核、5 個罰則檢查、10 個 J），加一次讀數。gpufe 的 10 次窗口計算沒有跑。
- 覆蓋度：只有 FEBio 這一邊的檔案。主比較（gpufe 對 FEBio）沒有資料。
- 分母／虛無的分布形狀：不適用（見上面的非統計結論；results/gpufe_verify/v2/v20_readout.json）。

## 三、背景

- 這個結論必須與下列先前結果／文獻相容：
  - results/gpufe_verify/v2/v20_autopen_check_dev_p000.json：相容。開發設計上 'febio' 算法的中位數差 1.2e-5 與 1.5e-5（各 900 多個面）；保留設計上 1.6e-5 到 1.2e-4，面越少（81 到 607 個）差越大。兩種算法本身差 5 % 以上，所以 1.2e-4 仍然是「同一個算法」，只是超過我寫的界限。
  - results/gpufe_verify/v2/v20_ref_spread_dev_p000_flexion.json：矛盾。開發時 J 最大 3.65 %，我以為 J 量的是 FEBio 讀數的抖動。保留窗口上 J 到 8 %、18 %、23 %，但那三個窗口的 FEBio 狀態是平滑的，只是 mu_squeeze 隨力矩變得快、相鄰兩個輸出狀態隔 0.05。J 把「斜率大」也算成「不穩」，這個量設計錯了。處理：這一次照註冊判「算不出」；不事後改規則救這一次。
  - results/gpufe_verify/v2/v19_gpufe_dev2_v20k_p012_flexion.json：待定。開發設計上的主比較在 1.6 % 以內；保留設計上的主比較沒有跑，所以這一次沒有新的證據支持或反對。
  - docs/GPUFE_VERIFICATION_PLAN.md：相容。V20 的門檻（≤ 5 %、0 個翻轉）沒有動，V20 仍是未通過。

## 四、邏輯

1. 讀檔稽核 5 個設計都 PASS，但檔名是 v01_reader_audit_v01_reader_audit_v20_<設計>.json，註冊與讀數程式寫的是 v01_reader_audit_v20_<設計>.json → 讀數程式判 G1 沒過（證據：results/gpufe_verify/v2/v01_reader_audit_v01_reader_audit_v20_p039.json、results/gpufe_verify/v2/v20_readout.json）
2. 罰則檢查：p039、p131、p137 PASS，p046 NO DATA，p121 FAIL（下面那一面 81 個面，中位數 1.2e-4 > 1e-4；最大 1.7e-3 在界限內）→ 照註冊 G2 沒過，整題作廢（證據：results/gpufe_verify/v2/v20_autopen_check_v20ref_p121.json）
3. J：p121 後伸 8.4 %、p131 後伸 17.8 %、p137 前屈 23.2 % 超過 5 %，其他 7 個窗口在 0.2 % 到 3.3 % → mu_squeeze 有效的窗口 7 個，少於 8 個；就算閘門過了也是「算不出」（證據：results/gpufe_verify/v2/v20_ref_spread_v20ref_p137_flexion.json、results/gpufe_verify/v2/v20_ref_spread_v20ref_p131_extension.json、results/gpufe_verify/v2/v20_ref_spread_v20ref_p121_extension.json）
4. 閘門沒過 → 批次腳本在 gpufe 計算之前停下，10 個窗口名字沒有起跑紀錄 → 主結果沒有看，保留設計對 gpufe 仍是沒看過的（證據：results/gpufe_verify/v2/logs/v20_read.done、results/gpufe_verify/v2/v20_readout.json）
5. 預測對錯：「整題通過 70 %」錯（算不出）；「至少一個窗口因 J 不計入 35 %」發生了（3 個）；「p046 的罰則檢查是 NO DATA 60 %」對；其餘三項（最大差、翻轉、最大差在 p046）沒有資料（證據：results/gpufe_verify/v2/GPUFE_V20_PREREGISTRATION.md）

## 五、尺度

- 本效應：p121 下面那一面，'febio' 算法與 FEBio 逐面罰則的中位數相對差 1.2e-4。
- 同批資料裡已知可偵測的效應：事先寫的界限 1e-4（從一個開發設計的 1.2e-5 訂的，沒有雜訊模型）。
- 比值：1.2（1.2e-4 ÷ 1e-4）。超過界限 0.2 倍；同一個檢查裡兩種算法的差是 5 % 以上，是這個差的 400 倍以上。

## 六、不能宣稱

- 不能說 V20 通過，也不能說 V20 不通過：主比較沒有跑。
- 不能說 'febio' 算法在 p121 上不成立：差 1.2e-4，而另一種算法差 5 % 以上。只能說它超過了我事先寫的界限。
- 不能說這三個 FEBio 窗口的讀數不穩：J 大是因為讀數隨力矩變得快，不是抖動。
- 不能事後把界限改成 1.2e-4 以上、或把有效窗口數改成 7，再說這一次通過。要再考，就要重新註冊，把改了什麼、為什麼改寫清楚。
- 開發設計上的 1.6 % 不是保留設計上的證據。
- 限制 R04 不變；gpufe 的數字不能用來排名或下判定。
