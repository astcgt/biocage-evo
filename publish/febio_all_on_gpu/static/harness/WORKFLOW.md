# Verification workflow

English first; the complete Chinese version follows below.

The rules below come from errors that actually happened while gpufe was verified. Each step removes one kind of error.
The words in the records (pre-registrations, audits) are Traditional Chinese; the verdict words are
通過 (pass), 灰區 (grey zone), 不通過 (fail), 算不出 (not computable), 無法判定 (cannot be judged: a gate of the
registration was not met or a needed run is missing).

## 1. Development first, registration second

- Development runs (`dev_*` tags) are free: they find the decks, the tolerances and the run time.
- Facts that need only FEBio (what FEBio does on the test model) are measured before the registration, so the pass rule
  can name them.
- Every threshold is frozen in the registration. No threshold is moved after a run.
- A refinement comparison refines the whole path. A list of halved increments also halves the first increment of the
  step: `gpufe/verify/refine_check.py <coarse report> <fine report>` fails when it does not. (Error behind the rule: a
  development comparison kept the first increment, read 0.03 times the bound, and missed a difference of 22 to 58 times
  the bound that is made in that first increment.)
- Before names that can run only once: one stand-in pass of the whole main path (same program, same options) on a range
  outside the judged one. It shows the report name and the stop, and the timeouts are sized from it.

## 2. Pre-registration

A file `results/gpufe_verify/v2/GPUFE_<ITEM>_PREREGISTRATION.md` states: the question, the models, the run names, what is
read, the pass rule with numbers, controls that must fire (a check that cannot fail proves nothing), the predicted result,
and what each outcome would mean. It is committed before the run; the commit time is the proof of order.

Rules that each come from one error:

- A tolerance leg runs on every list of increments that is compared. A tolerance effect is stated only for the list on
  which it was measured. (Error: "the stop rule is not the source" was written from a tolerance leg on the fine list
  only.)
- A variant that the rule treats as a limit (best case, worst case) or as a control gets an ordering check in the
  registration that can prove it wrong, for example "a start at 90 % of the answer must not do better than the start
  called perfect". When the ordering fails, the verdict by the written rule stands, the limit is void, and the audit says
  so. (Error: a start at the accepted state was registered as the upper limit; a start at 90 % did better, because the
  ratio tests of the stop rule take their references from the same solve.)
- When the earlier estimate sits on the threshold, two repeats are registered and both must fall on the same side;
  otherwise the verdict is 無法判定.
- Designs for a hold-out check are chosen by a written rule before any of them is solved, with reserves in a fixed order.

## 3. The run

`gpufe/verify/regrun.sh <registration.md> <run name> <script.py> [arguments]`

- refuses when the registration is not committed or has local changes;
- refuses when `gpufe/` differs from the commit (a result must belong to a known code version);
- refuses a run name that was used before: one run per registered name, a failed run is not repeated until it passes;
- records date, commit and code state before and after, the command, the GPU, a log and a `.done` marker with the exit code;
- with `REGRUN_MIN_FREE_MIB=<n>` set: refuses, without using up the name, while the card has less free memory than n MiB
  (a process stopped a moment ago still holds its memory; one registered design was lost this way).

A registered run is never rerun. A new question gets a new registration and new names.

- Every run sits inside a hard `timeout`; a lane stops starting new runs at a time written before its first run.
- A lane is left alone until it writes its end marker. A name lost to the operator's handling is "not counted": it is
  recorded as such and never run again.
- No file under `gpufe/` changes while a registered lane runs (the wrapper would refuse the next run).

## 4. Conclusion audit

`results/gpufe_verify/v2/GPUFE_<ITEM>_CONCLUSION_AUDIT.md`, written after the run and before the result is stated anywhere.
Seven parts: the conclusion sentence, method, data, background (consistent / contradicting / open, with sources), logic,
scale (size of the effect against the threshold, as a ratio), and what cannot be claimed. Most past errors were not in
the code but in the step from numbers to sentences (a quantity of the wrong kind, a ratio with a degenerate denominator,
a failed control read as a known effect); the audit asks each of these questions once.

- The read-out program is the only judge. It is tested on altered copies of reports before the run, so that every
  verdict it can give has been seen once.
- A cause that was not measured is written as "inferred, not tested". Two causes that the runs cannot tell apart are
  both listed.
- A second reader sees the audit before the result goes to a public place, not after. (Error: two sentences that said
  more than the data went public and were corrected five minutes later.) A correction gets a revision line in the audit;
  the verdict line is not edited.

## 5. One status file, generated sentences

`results/gpufe_verify/status.json` holds the status of every plan item. `gpufe/verify/status.py` prints the count
sentence that every record uses; `--check` fails when a passed item lacks a passing audit, when a passed item has a failed
registered run but no caveat, or when a record's status cell or count sentence differs from the file. Numbers in summaries
are generated from the result files by script, never typed.

Closing. An item ends in one of two ways: passed with a passing audit, or accepted in writing by the project lead as
unfinished or not passed (`accepted` in the status file, with the words of the decision). When the file carries `closed`,
`status.py --check` also fails unless every item that did not pass carries a dated acceptance text, the `closed` block has all
its fields, and both restriction texts still say that the restriction stays; it prints the closing sentence. The check
cannot tell whether an acceptance text is true, and it does not read the rows of the record: a reader does that. An item
that keeps the word OPEN or DEV after a registered check that was not passed is marked * in the status line.
Closing by acceptance ends the work; it does not lift a restriction on the use of the solver.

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
通過（pass）、灰區（grey zone）、不通過（fail）、算不出（not computable）、無法判定（cannot be judged：註冊的閘門沒過，
或缺少必要的執行）。

## 1. 先開發，後註冊

- 開發執行（`dev_*` 標籤）不受限：用來找算例、容許差與執行時間。
- 只需要 FEBio 的事實（FEBio 在測試模型上怎麼表現）在註冊前量好，這樣通過規則才能寫出它們。
- 每個門檻都寫死在註冊裡。執行後不移動任何門檻。
- 做細化比較時，整條路徑都要細化。增量減半的清單，步驟的第一個增量也要減半：
  `gpufe/verify/refine_check.py <粗的報告> <細的報告>` 在沒有減半時會失敗。（這條規則背後的錯：一次開發比較沒有動第一個增量，
  讀到界限的 0.03 倍，漏掉了正好在第一個增量產生、界限 22 到 58 倍的差。）
- 只能跑一次的名稱開始之前：先在判定範圍以外的一段，把整條主路徑（同一支程式、同樣的選項）跑一次替身。
  它確認報告檔名與停止方式，時間上限也依它來定。

## 2. 預先註冊

檔案 `results/gpufe_verify/v2/GPUFE_<ITEM>_PREREGISTRATION.md` 寫明：問題、模型、執行名稱、讀什麼、帶數字的通過規則、
一定要觸發的對照（一個不可能失敗的檢查什麼也證明不了）、預測結果，以及每種結果代表什麼。
它在執行前 commit；commit 時間就是先後順序的證明。

下面每一條各來自一個錯：

- 每一張拿來比較的增量清單都要有收緊容差的那一條。容差效應只能對量過的那張清單說。
  （錯：只在細增量清單上量了容差，就寫成「停止條件不是來源」。）
- 規則裡被當成極限（最好、最壞）或對照的那個變體，註冊裡要有一個能證明它錯的順序檢查，
  例如「猜對九成的起點不可以比號稱完美的起點好」。順序不成立時：照規則的判定仍然算數，但那個極限作廢，稽核要寫明。
  （錯：把「起點＝被接受的狀態」註冊成上限；結果猜對九成的起點更好，因為停止條件的比值檢查拿同一次求解自己的量當分母。）
- 事前的估計正好落在門檻上時，註冊兩次重複，兩次都要落在同一側；否則判定是「無法判定」。
- 保留設計的名單，在任何一個候選設計被求解之前用寫好的規則選定，候補的順序也固定。

## 3. 執行

`gpufe/verify/regrun.sh <registration.md> <run name> <script.py> [arguments]`

- 註冊沒 commit 或有本地修改時拒絕；
- `gpufe/` 和 commit 不同時拒絕（結果必須屬於一個已知的程式版本）；
- 用過的執行名稱拒絕：一個註冊名稱只跑一次，失敗的執行不會一直重跑到通過為止；
- 記錄執行前後的日期、commit 與程式碼狀態、指令、GPU、一份 log，以及帶結束碼的 `.done` 標記；
- 設了 `REGRUN_MIN_FREE_MIB=<n>` 時：卡上可用的顯存少於 n MiB 就拒絕，而且不耗掉名稱
  （剛被停掉的行程還佔著顯存；有一個註冊的設計就是這樣損失的）。

註冊過的執行永遠不重跑。新的問題用新的註冊與新的名稱。

- 每個執行都包在硬性的 `timeout` 裡；跑道在第一個執行之前就寫好「幾點之後不再開始新的執行」。
- 跑道寫出結束標記之前不要碰它。因為操作者的處理而損失的名稱算「不計」：照實記錄，永遠不重跑。
- 註冊的跑道在跑的時候，`gpufe/` 底下的檔案都不改（否則包裝程式會拒絕下一個執行）。

## 4. 結論稽核

`results/gpufe_verify/v2/GPUFE_<ITEM>_CONCLUSION_AUDIT.md`，在執行後、結果於任何地方說出之前寫。
七段：結論句、方法、資料、背景（相容／矛盾／待定，附來源）、邏輯、尺度（效應大小對門檻，以比值表示）、不能宣稱的事。
過去大部分的錯不在程式，而在「從數字到句子」那一步（量的種類不對、分母退化的比值、把失效的對照當成已知效應）；
稽核把這些問題每一個都問一次。

- 讀出程式是唯一的裁判。執行之前先在改造過的報告副本上測過，讓它能給的每一種判定都出現過一次。
- 沒有量過的原因寫成「推論，沒有測」。執行分不開的兩個原因，兩個都列出來。
- 結果放到公開的地方之前，先請第二位讀者看過稽核，不是放出去之後才看。
  （錯：有兩句話說得超過資料，先公開了，五分鐘後才更正。）更正時在稽核加一行修訂紀錄；判定那一行不改。

## 5. 一個狀態檔，句子自動產生

`results/gpufe_verify/status.json` 存放每個計畫項目的狀態。`gpufe/verify/status.py` 印出每份紀錄都要用的計數句；
`--check` 在下列情況失敗：通過的項目沒有通過的稽核、通過的項目有不通過的註冊執行卻沒有附註、
或某份紀錄的狀態格或計數句和狀態檔不同。摘要裡的數字由程式從結果檔產生，從不手打。

結案。一個項目只有兩種結束方式：通過（有通過的稽核），或由專案負責人書面接受為未完成／未通過
（狀態檔的 `accepted`，附上決定的原話）。狀態檔帶有 `closed` 時，`status.py --check` 還會檢查：每個沒通過的項目都有附日期的接受文字、
`closed` 區塊欄位齊全、兩段限制文字都還寫著限制保留；並印出結案句。這個檢查分不出接受文字是不是真的，也不讀紀錄表的各列：那要由人來讀。
註冊檢查不通過之後仍維持 OPEN 或 DEV 的項目，在狀態行裡標 *。靠接受來結案只是結束工作，不會解除對求解器用途的限制。

## 6. 修改求解器

- 新的求解器選項保留舊的預設值，並證明不改變預設路徑（gate 檢查結果逐位元相同）。
- 改預設值就是改求解器：所有 gate 重跑，受影響的項目重新確認。

## 7. 推送

`harness/scan_gate.sh <remote> <branch>` 掃描檔案、每個要推送的 commit 加過的行與 commit 訊息，什麼都沒掃到才推送。

## 成本控制

便宜、確定性的檢查（程式）先跑，而且每次修改都跑。第二位審查者的審查留到里程碑時才做。
