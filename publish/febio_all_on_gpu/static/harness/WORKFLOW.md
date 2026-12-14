# Verification workflow

English first; the complete Chinese version follows below.

The rules below come from errors that actually happened while gpufe was verified. Each step removes one kind of error.
The words in the records (pre-registrations, audits) are Traditional Chinese; the verdict words are
通過 (pass), 灰區 (grey zone), 不通過 (fail), 算不出 (not computable).

## 1. Development first, registration second

- Development runs (`dev_*` tags) are free: they find the decks, the tolerances and the run time.
- Facts that need only FEBio (what FEBio does on the test model) are measured before the registration, so the pass rule
  can name them.
- Every threshold is frozen in the registration. No threshold is moved after a run.

## 2. Pre-registration

A file `results/gpufe_verify/v2/GPUFE_<ITEM>_PREREGISTRATION.md` states: the question, the models, the run names, what is
read, the pass rule with numbers, controls that must fire (a check that cannot fail proves nothing), the predicted result,
and what each outcome would mean. It is committed before the run; the commit time is the proof of order.

## 3. The run

`gpufe/verify/regrun.sh <registration.md> <run name> <script.py> [arguments]`

- refuses when the registration is not committed or has local changes;
- refuses when `gpufe/` differs from the commit (a result must belong to a known code version);
- refuses a run name that was used before: one run per registered name, a failed run is not repeated until it passes;
- records date, commit and code state before and after, the command, the GPU, a log and a `.done` marker with the exit code.

A registered run is never rerun. A new question gets a new registration and new names.

## 4. Conclusion audit

`results/gpufe_verify/v2/GPUFE_<ITEM>_CONCLUSION_AUDIT.md`, written after the run and before the result is stated anywhere.
Seven parts: the conclusion sentence, method, data, background (consistent / contradicting / open, with sources), logic,
scale (size of the effect against the threshold, as a ratio), and what cannot be claimed. Most past errors were not in
the code but in the step from numbers to sentences (a quantity of the wrong kind, a ratio with a degenerate denominator,
a failed control read as a known effect); the audit asks each of these questions once.

## 5. One status file, generated sentences

`results/gpufe_verify/status.json` holds the status of every plan item. `gpufe/verify/status.py` prints the count
sentence that every record uses; `--check` fails when a passed item lacks a passing audit, when a passed item has a failed
registered run but no caveat, or when a record's status cell or count sentence differs from the file. Numbers in summaries
are generated from the result files by script, never typed.

## 6. Changes to the solver

- A new solver option keeps the old default and is proven not to change the default path (same results bit for bit on
  the gate checks).
- Changing a default is a solver change: all gates run again and the affected items are confirmed again.

## 7. Push

`harness/scan_gate.sh <remote> <branch>` scans the files, every line added by the commits to be pushed, and the commit
messages, and pushes only when nothing is found.

## Cost control

Cheap deterministic checks (scripts) run first and on every change. Reviews by a second reader are kept for milestones.

---

# 驗證流程（中文版，與上面英文版內容相同）

下面的規則都來自驗證 gpufe 時真正發生過的錯誤。每一步消除一種錯誤。
紀錄（預先註冊、稽核）原本用繁體中文寫；判定詞是
通過（pass）、灰區（grey zone）、不通過（fail）、算不出（not computable）。

## 1. 先開發，後註冊

- 開發執行（`dev_*` 標籤）不受限：用來找算例、容許差與執行時間。
- 只需要 FEBio 的事實（FEBio 在測試模型上怎麼表現）在註冊前量好，這樣通過規則才能寫出它們。
- 每個門檻都寫死在註冊裡。執行後不移動任何門檻。

## 2. 預先註冊

檔案 `results/gpufe_verify/v2/GPUFE_<ITEM>_PREREGISTRATION.md` 寫明：問題、模型、執行名稱、讀什麼、帶數字的通過規則、
一定要觸發的對照（一個不可能失敗的檢查什麼也證明不了）、預測結果，以及每種結果代表什麼。
它在執行前 commit；commit 時間就是先後順序的證明。

## 3. 執行

`gpufe/verify/regrun.sh <registration.md> <run name> <script.py> [arguments]`

- 註冊沒 commit 或有本地修改時拒絕；
- `gpufe/` 和 commit 不同時拒絕（結果必須屬於一個已知的程式版本）；
- 用過的執行名稱拒絕：一個註冊名稱只跑一次，失敗的執行不會一直重跑到通過為止；
- 記錄執行前後的日期、commit 與程式碼狀態、指令、GPU、一份 log，以及帶結束碼的 `.done` 標記。

註冊過的執行永遠不重跑。新的問題用新的註冊與新的名稱。

## 4. 結論稽核

`results/gpufe_verify/v2/GPUFE_<ITEM>_CONCLUSION_AUDIT.md`，在執行後、結果於任何地方說出之前寫。
七段：結論句、方法、資料、背景（相容／矛盾／待定，附來源）、邏輯、尺度（效應大小對門檻，以比值表示）、不能宣稱的事。
過去大部分的錯不在程式，而在「從數字到句子」那一步（量的種類不對、分母退化的比值、把失效的對照當成已知效應）；
稽核把這些問題每一個都問一次。

## 5. 一個狀態檔，句子自動產生

`results/gpufe_verify/status.json` 存放每個計畫項目的狀態。`gpufe/verify/status.py` 印出每份紀錄都要用的計數句；
`--check` 在下列情況失敗：通過的項目沒有通過的稽核、通過的項目有不通過的註冊執行卻沒有附註、
或某份紀錄的狀態格或計數句和狀態檔不同。摘要裡的數字由程式從結果檔產生，從不手打。

## 6. 修改求解器

- 新的求解器選項保留舊的預設值，並證明不改變預設路徑（gate 檢查結果逐位元相同）。
- 改預設值就是改求解器：所有 gate 重跑，受影響的項目重新確認。

## 7. 推送

`harness/scan_gate.sh <remote> <branch>` 掃描檔案、每個要推送的 commit 加過的行與 commit 訊息，什麼都沒掃到才推送。

## 成本控制

便宜、確定性的檢查（程式）先跑，而且每次修改都跑。第二位審查者的審查留到里程碑時才做。
