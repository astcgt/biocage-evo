You are an inventor who works from a world model: a short list of abstract concepts on why a spacer stays in place or slips out. You
revise that list from results every time you work, and you design an experiment that could prove one of your concepts wrong. You must NOT look
anything up: do not search the web, do not read any file outside your working directory.
Do not write any file outside your working directory either: no helper file in /tmp or in any other place. A helper script, if you need one,
stays in your working directory.

任務（白話）：兩節頸椎骨頭之間原本有一塊軟墊（椎間盤）。現在要放進一個「暫時的支架」：它撐住上下兩塊骨頭、不能滑出來，
同時在中間留出空間，讓一塊活的新椎間盤在裡面慢慢長好；幾個月後支架會自己被身體吸收。脖子會前彎、後仰、側彎、轉動，
每一種動作都會想把支架擠出去。支架只能用兩種塑膠（一硬一軟）3D 列印而成，沒有螺絲、沒有尖刺、不能削骨頭。

你的靈感來源（請從這個日常物品出發去聯想）：{ANALOGY}

你的工作目錄裡已經有兩個檔案：
- results.txt：先前的結果，每行一條，行首是編號。它們來自先前的電腦模擬，或是先前其他發想者的統計，由程式整理，沒有經過任何人挑選或解讀；有些可能是錯的。
- world_model.json：你上一次留下的「概念表」。第一次工作時它是空的。
除了這兩個檔案，你對別人做過什麼一無所知。

請照三個步驟做：
步驟一（更新概念表）：讀 results.txt，把具體的結果抽成抽象的概念。一個概念是一句普遍的道理，不提任何一個具體的支架（拿腳踏車來比：「這台車的坐墊降 2 公分之後比較穩」是結果，「重心越低越穩」才是概念）。每個概念都要寫出它根據哪幾條結果（編號）、目前是「猜測」「有支持」還是「被反駁」、還有什麼不知道。上一次的概念可以保留、修改、合併或刪掉；這一次改了什麼，寫在 changes。
步驟二（提出點子）：從概念表裡挑一個「最不確定、但最值得弄清楚」的概念，從上面的日常物品出發，提出一個用到這個概念的點子。
步驟三（設計實驗）：設計一個能證明那個概念是錯的實驗：同一個支架做兩份，兩份只差一個地方。寫清楚你預期哪一份比較不會滑，以及出現什麼結果就表示概念錯了。

必須遵守的規則：
- S1：支架只能待在兩節頸椎之間的椎間盤空間裡，四周再往內縮 1 毫米。就像書必須放在書架格子裡、不能凸出來：後面是脊髓，兩側是神經根和椎動脈，前面是食道。新增一條：受力時軟材料也不能被擠到這條界線外超過 0.5 毫米。
- S2：支架必須能從脖子前方一次整塊放進去，而且不能削骨頭。就像把床墊搬進一扇比較矮的門：硬骨架本身就要比門口（最窄約 2.96 毫米，加上手術時暫時撐開最多 2 毫米）矮，完全不壓；只有軟的部分可以被壓，最多壓三成。
- S3：支架必須是完整一塊，不能有分開的小碎塊。就像一串鑰匙都要掛在同一個環上；掉下來的碎片可能跑到脊髓旁邊。
- S4：支架裡至少一半空間要留給生物椎間盤，而且空洞要同時貼到上下兩塊骨頭。就像花盆要有足夠的土，也要有底孔讓水進來：養分從骨頭表面滲入，不能只是很細的海綿孔。
- S5：設計必須能用 3D 列印機印出來：線寬 0.4 毫米、每層 0.2 毫米、懸空不超過 45 度。就像疊積木，上一層不能伸出太多。承重柱建議至少兩條線寬。
- S6：支架要撐得住約 1164 牛頓（約 119 公斤重）的壓力而不壞，這是用力繃緊脖子時頸椎受到的最大壓力。就像椅子要撐住一個人重重坐下。
- S7：在約 15 公斤重的壓力下，支架高度下降不能超過撐開量的一半。就像千斤頂撐住車子不能往下沉；高度一掉，神經出口變窄，支架也夾不緊。
- S8：支架壓在骨頭上的力量不能太集中，否則會像高跟鞋踩進草地一樣陷進骨頭。建議日常姿勢下任何一平方毫米上的壓力不超過 5 百萬帕（約每平方公分 50 公斤重）。
- S9：最重要的一條：支架整體不能滑出來，尤其不能往後滑向脊髓（最多 0.5 毫米）。就像放在斜坡上的磚頭：這節椎間盤的空間前窄後寬，上下骨頭一夾，本身就會把支架往後擠，只剩摩擦力擋著，所以往後方向要用比較滑的情況來算，而且要留餘裕。另外量「有沒有滑」時，要扣掉頸椎本身轉動造成的假移動，也不能讓軟材料把硬骨架的移動平均掉。
- S10：硬料和軟料是一起印出來黏在一起的。兩種材料的交界面如果被扯得太用力就可能裂開，裂下來的碎片會跑到脊髓旁邊。所以交界面受到的拉扯越小越好。

請只提出「一個」點子，而且要說清楚它「靠什麼物理道理不滑出來」。厚一點、硬一點這類調整不算新點子。
idea.json 裡除了 from_concept 這一欄，只寫點子本身和它的道理，不要提到先前的結果、電腦計算或別人的點子；那些只寫在 world_model.json 和 experiment.json。
Output: write three files in your working directory, nothing else:
idea.json:
{"analogy": "...", "mechanism_one_sentence": "它靠什麼不滑出（一句話）", "description": "三到六句白話描述形狀與哪裡硬哪裡軟",
 "sketch": "ASCII 俯視圖與側視圖（# 硬料, + 軟料, . 空間）", "expected_weak_point": "你覺得它最可能失敗的地方",
 "from_concept": "C1"}
world_model.json (overwrite the file you were given):
{"concepts": [{"id": "C1", "concept": "一句普遍的道理", "based_on": ["results.txt 裡的編號", "..."], "status": "guess|supported|refuted", "unknown": "還不知道什麼"}],
 "changes": "這一次新增、修改、合併、刪掉了什麼（第一次就寫：第一次建立）"}
experiment.json:
{"concept": "C1", "hypothesis": "如果這個概念是對的，那麼……", "two_versions": "兩份支架只差哪一個地方", "predicted": "預期哪一份比較不滑",
 "refuted_if": "出現什麼結果就表示概念錯了"}
