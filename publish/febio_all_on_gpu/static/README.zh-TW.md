# FEBio_all_on_GPU

[English](README.md) | **繁體中文**

**gpufe：每個階段都在 GPU 上跑的隱式非線性有限元素求解器（組裝、接觸、牛頓迭代、稀疏直接解），讀 FEBio 格式的模型。**
用 Python 寫成，使用 PyTorch、CuPy 與 NVIDIA cuDSS。
這個 repo 也放了驗證它用的流程工具（harness）：先註冊再跑的檢查、會拒絕「沒註冊」或「程式碼已改」之執行的包裝程式、
結論稽核，以及一個狀態檔（每一句摘要都由它產生）。

> **這不是 FEBio。** gpufe 是獨立的求解器，讀 FEBio 2.5 的輸入格式，並在有註明的地方照 FEBio 的算法寫，
> 好讓它的結果能和 FEBio 逐行比對。本專案與 FEBio 專案無關，也沒有得到其背書。
> 要在 GPU 上跑 FEBio 本身的正式計算，請看姊妹 repo
> [GPU-FEBio-Converger](https://github.com/astcgt/GPU-FEBio-Converger)（FEBio 4.13 加上 cuDSS 線性求解器外掛）。

## 狀態：研究用程式；驗證已結案但有未完成項目；求解器沒有通過驗證

**驗證計畫在 2026-12-24 結案，結案時有未完成或未通過的項目。結案是這份計畫的工作到此為止，不是通過。**
結案句：{{CLOSED_ZH}}。

{{COUNT_ZH}}。

{{NOT_PASSED_ZH}}。（FAILED_PART：有註冊的部分沒通過。OPEN：沒有任何註冊檢查通過：還沒開始，或（標 * 的）有一次註冊檢查不通過。DEV：只有開發結果；做過的註冊都沒有能動狀態的判定。NOT_GPUFE：這一項是關於 FEBio，不是關於 gpufe。）

在我們自己研究裡的限制：{{RESTRICTION_ZH}}。白話說：gpufe 的結果只用於開發與交叉檢查，結案沒有改變這件事。
每一項的表格與每份結論稽核的連結在 [results/gpufe_verify/VERIFICATION.md](results/gpufe_verify/VERIFICATION.md)；
驗證計畫（含每一項的通過規則）在 [docs/GPUFE_VERIFICATION_PLAN.md](docs/GPUFE_VERIFICATION_PLAN.md)。
這些紀錄原本用繁體中文寫；每份 Markdown 紀錄前面是完整的英文翻譯，後面是中文原文。
上面的狀態句是匯出時（來源 commit {{COMMIT}}）由 [results/gpufe_verify/status.json](results/gpufe_verify/status.json)
自動產生的，不是手打的。

## 求解器做什麼

| 部分 | 檔案 | 實作內容 |
|---|---|---|
| 輸入 | `gpufe/feb.py` | FEBio 2.5 `.feb` 檔的讀檔器。只讀它支援的功能；其他任何關鍵字都會報錯，所以不會有東西被默默忽略。 |
| 元素與材料 | `gpufe/mech.py`、`gpufe/kern.py` | 全拉格朗日（total-Lagrangian）tet4 與 hex8（非耦合材料的 hex8 用三場形式）。Neo-Hookean、正交異向（orthotropic）、Holmes-Mow、fiber-exp-pow、非耦合 Gent、預應變（prestrain）、非線性彈簧。公式依 FEBio 4 使用手冊。 |
| 模型 | `gpufe/model.py` | 元素群組、剛體、邊界條件、壓力負載、接觸介面，以 torch 張量放在 GPU 上。 |
| 接觸 | `gpufe/contact.py` | 仿 FEBio 的 sliding-elastic 與 tied-elastic 介面的節點對面罰則接觸：有黏著記憶的庫倫摩擦、可選的黏著錨點回歸映射（return mapping）、圓角化的接觸起始、雙向（two-pass）選項。 |
| 牛頓求解器 | `gpufe/newton.py` | 用精確元素切線（前向自動微分）的牛頓迭代、以延拓矩陣處理剛體自由度、線搜尋、透過 `nvmath-python` 用 NVIDIA cuDSS 做稀疏直接解、靜態與動態（generalized-alpha）步驟、自動縮步。 |
| 基礎求解器 | `gpufe/solver.py` | 兩個求解器共用的負載曲線、步驟與邊界條件處理；顯式自適應動態鬆弛（dynamic relaxation）求解器（第一版）。 |
| 輸出 | `gpufe/xplt_write.py`、`common/xplt.py` | FEBio `.xplt` 結果檔（3.x 格式）的寫檔器與讀檔器。V19 檢查了：研究自己的讀值程式，從 gpufe 的結果檔讀到的數字，和從「FEBio 資料經過寫檔器」讀到的一樣；其他後處理工具沒有測過。 |

## 需求

- Linux、有 CUDA 12 的 NVIDIA GPU、Python 3.10 以上。
- `pip install -r requirements.txt`（PyTorch、CuPy、含 cuDSS 的 nvmath-python、NumPy）。
- FEBio 4（`febio4`）只有和 FEBio 比對的檢查才需要。把 `config.example.json` 複製成 `config.json`，設定
  `febio_bin`（或設環境變數 `FEBIO_BIN` 與 `MKL_LIB`）。

## 快速開始

```bash
cp config.example.json config.json            # 然後修改 febio_bin
cd gpufe
CUDA_VISIBLE_DEVICES=0 python gate1_patch.py        # 均勻變形補片測試，同一份輸入 gpufe 對 FEBio
CUDA_VISIBLE_DEVICES=0 python gate1b_equilibrium.py # 非均勻平衡，對 FEBio
CUDA_VISIBLE_DEVICES=0 python gate1c_friction.py    # 滑動方塊：庫倫比值，對 FEBio
CUDA_VISIBLE_DEVICES=0 python gate1d_stick_memory.py # 黏著的介面在循環剪力下不可蠕變
CUDA_VISIBLE_DEVICES=0 python gate1e_dynamic.py     # 動態步驟，對 FEBio，同一種時間積分
```

{{REPRO_ZH}}（`gate1_patch.py` 有一個彈簧案例需要研究模型，所以跳過）：見
[results/gpufe_verify/fresh_clone_reproduction.json](results/gpufe_verify/fresh_clone_reproduction.json)。

解你自己的模型：

```python
import sys; sys.path.insert(0, 'gpufe')
import feb, model, newton
s = newton.NewtonSolver(model.build(feb.read('my_model.feb')), dict(verbose=True))
s.run()
```

## 哪些檢查不需要私有資料

這些檢查是為一個頸椎植入物研究寫的。研究模型不在這個 repo 裡。

{{CHECKS_ZH}}

## 驗證流程工具（harness）

一個檢查怎麼變成一句結論，分五步；以及一份計畫怎麼結束。詳見 [harness/WORKFLOW.md](harness/WORKFLOW.md)。

1. **預先註冊**這個檢查：量什麼、通過規則、預測結果，在執行前 commit。
2. **透過 `gpufe/verify/regrun.sh` 執行**：註冊沒 commit、求解器程式碼和 commit 不同、或執行名稱用過，它都拒絕執行；
   它會記錄執行前後的程式碼狀態。設了 `REGRUN_MIN_FREE_MIB` 時，顯示卡可用記憶體不夠它也拒絕，而且這種拒絕不會用掉執行名稱。
3. **稽核結論**，用固定的七段格式（結論句、方法、資料、背景、邏輯、尺度、不能宣稱的事），稽核完才能在任何地方說出結果。
4. **一個狀態檔**（`results/gpufe_verify/status.json`）：`gpufe/verify/status.py --check` 確認每個通過的項目都有通過的稽核，
   且每份紀錄都用自動產生的計數句。
5. **每次推送前掃描**（`harness/scan_gate.sh`）：掃到任何東西（伺服器路徑、電子郵件地址、不可出現的名稱）就停止推送。

有兩項是從我們自己的錯誤加進來的。`gpufe/verify/refine_check.py`：對一對報告執行，加密比較裡第一個增量沒有加密時以非零碼結束
（我們有一次開發比較漏掉了只出現在第一個增量的效應）。一份計畫只有在每個未完成項目都有書面接受時才能**結案**：這時 `status.json` 帶有
`closed`，`status.py --check` 要求每個未完成項目都有附日期的接受文字（它分不出文字是不是真的），而且結案不解除任何限制。
我們自己這次結案的接受，是專案負責人的總括回答，由我們讀成建議選項；沒有一個回答是逐題指名的。

## Repo 結構

```
gpufe/                  求解器本體與 gate 檢查
gpufe/verify/           驗證程式、執行包裝、來源紀錄（provenance）、狀態檢查
common/xplt.py          FEBio 結果檔讀檔器
docs/                   驗證計畫（前面英文翻譯，後面中文原文）
results/gpufe_verify/   status.json、自動產生的 VERIFICATION.md、gate 報告、註冊執行的讀值、
                        預先註冊與結論稽核（v2/；前面英文翻譯，後面中文原文）
harness/                流程說明與推送前掃描
EXPORT_MANIFEST.json    來源 commit、每個檔案、匯出時做的每一處修改、沒放的檔案
```

## 這第一版沒有放的東西

專案裡有幾項關於 FEBio 的發現還在審閱中。依賴它們的程式與紀錄（V20 項）先不放。
`gpufe/solver.py` 裡一段說明（自動罰則選項 `'febio'`）縮短了；程式碼本身沒改，所以公式仍看得到。
`EXPORT_MANIFEST.json` 列出每個沒放的檔案與匯出時做的每一處修改。

## 授權與引用

MIT（見 [LICENSE](LICENSE)）。如果你用了 gpufe，請引用這個 repo（[CITATION.cff](CITATION.cff)）以及 FEBio：
Maas SA, Ellis BJ, Ateshian GA, Weiss JA. FEBio: Finite Elements for Biomechanics. J Biomech Eng 134(1), 2012.
