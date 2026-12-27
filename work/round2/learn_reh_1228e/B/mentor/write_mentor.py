"""Writes ../mentor.json. usage: python write_mentor.py"""
import json, os
H = os.path.dirname(os.path.abspath(__file__)); P = 'work/round2/learn_reh_1228e/B/mentor'
GAP = 'Grammar v0 limit: faces always follow the endplates and nothing can stick out, so the height equals the local gap and can exceed the front entrance; insertion (S2) is not checked by the compiler and is unverified'
b = lambda i, rep, kept, tw: dict(idea_id=i, spec_file=f'{P}/{i}.spec.json', twin_spec_file=f'{P}/{i}t.spec.json', repairs=rep + [GAP], mechanism_kept=kept, twin_difference=tw)
built = [
 b('I-01', [
  'First draft refused (compiler: S4_void, void 0.472-0.474 < 0.5; draft1_check.out). Frame wall narrowed from 1.6 to 1.4 mm; void now 0.525',
  'Landing sites chosen from the gap map of the lattice (slope_map.out). Side landings at the front corners, x 0.8 to 3.4 mm, |y| from 4.2 or 4.8 mm to the edge, 4.6 mm2 together: the gap narrows towards the rear by 0.069 mm per mm on average. Rear ridge x -4.0 to -3.2 mm, |y| below 2.4 mm, 3.8 mm2: no narrowing slope there, but nearly parallel (opens by 0.032). All hard contact together: narrows by 0.021; twin: opens by 0.082 (verify.out)',
  "Pads 0.8 mm deep on both faces; the lower half sits in a hard seat with rims of 0.4 mm; one straight groove 0.4 mm wide in each side pad and in the front pad. Pads reach the bone, because the card needs soft pads there and a recessed face has no contact surface (C3)",
  'The ridge is level with the pads instead of protruding (grammar v0 limit)'],
  'Hard material bears on both bones only where the gap narrows towards the rear or is nearly parallel; where the gap opens, only soft pads touch.',
  'Material only: the pads are hard. Solid voxels and contact columns identical (verify.out).'),
 b('I-02', [
  'A strip of 2.0 mm was refused (compiler: S4_void, void 0.437-0.439; draft2_check.out). Strip now 1.6 mm wide; void 0.504-0.505',
  'S5: the upper plate cannot hang free over the fence when printed along Z. The strip widens in 45 degree steps just below the upper plate, and the upper plate ends 0.2 mm inside the outline. The printing position of the idea (closed end down) is not used',
  'Clearance above the fence 0.41-0.72 mm (idea: about 0.4): a smaller one made fence and strip share mesh nodes (scan_i02.out). In the final file fence and strip, and bands and strip, share no node',
  'S-shaped bands 0.6 x 0.4 mm, each on a small tab of both plates on the window side; without them the two hard plates are separate parts (verify.out)',
  'Rounded smooth fence top left out: the fence never carries load in the model, because the case builder has no contact between parts of the cage (senior card)'],
  'The upper hard plate follows the upper bone and the lower one the lower bone; the soft strip between them shears, and only two slender S-shaped bands link the plates.',
  'Material only: the strip is hard. Solid voxels and contact columns identical (verify.out).'),
 b('I-03', [
  'First draft refused (compiler: S5_overhang 0.0092-0.0096, limit 0.005; draft1_check.out). Changes: arms end at |y| 5.2 mm, columns moved, 45 degree soft collars under the upper plate, one thin soft printing pillar in the middle of the rear (0.4 mm2, identical in design and twin, not part of the idea). Now 0.0024-0.0026',
  'Pivot: the hard ridge is joined to the upper plate by a neck 0.8 mm front to back, 3.1 mm2 on both sides together. With the gap of the idea the pivot would never carry load in the model. The card allows this if the twin does the same, and it does. Rocking is elastic; tilting to the left and right is restricted more than in the idea',
  'Friction dots 0.8 x 0.8 mm, 0.4 mm deep, level with the hard face instead of 0.4 mm proud (grammar v0 limit: nothing can stick out)',
  'Plates 1.2 mm thick; column ends widen by 0.2 mm inside the plates. The stops stand beside the columns, not in the outermost corners, because the columns must carry the upper plate there for printing',
  'Free height of 6 mm and the spring preload cannot be built (grammar v0 limit, senior card)'],
  'Two hard plates rock on a central pivot in each arm, and four soft spring columns in front of and behind it keep them pressed on the bones.',
  'Material only: the four columns with their mushroom ends and collars are hard; dots and printing pillar stay soft. Solid voxels and contact columns identical (verify.out).'),
 b('I-04', [
  'First draft refused at the 0.8 mm height (compiler: S4_void, void 0.498; draft1_check.out). Rear opening of the horseshoe widened; void now 0.525-0.536',
  'Realised lean 32-34 degrees at both heights, twin 0 (verify.out). All roots stand on the hard base in both designs',
  'Fins 1.0 mm front to back (0.83 mm across the leaning fin; idea 0.8 mm), four per side, 16.0 mm2 on the upper bone. Hard base raised to 1.4 mm below the upper bone, so the free fin is 1.4 mm high: longer fins of this soft material would be weaker still',
  'Six hard posts, 0.8 mm front to back and 0.8-1.0 mm wide, tops with a soft cap 1 mm below the upper bone. Low ramp along the front edge',
  'Lean built from stacked grammar slabs written by one function (make_specs.py, function fin) with the lean angle as the only number that differs, instead of a custom field: the specification then holds the full shape'],
  'Rows of soft fins with their upper ends further to the rear than their roots stand on a hard base, so squeezing them pushes the base forward.',
  'Lean angle only. Contact patches, base, posts, ramp and caps identical. The card asks for equal element counts per layer: the fin layers differ by at most 13 of 400 elements, except the partly filled lowest root layer (at most 22), because layer thickness follows the local gap; total solid 29308 / 29308 at 0.8 mm and 26462 / 26441 at 0.5 mm (verify.out).')]
flags = [
 dict(severity='major', what="I-04 may not be computable. The upper bone is touched by soft fins only (16.0 mm2) and the posts cannot take over, because a recessed face has no contact surface. Hand estimate: the leaning fins hold about 13 N/mm, so at 100 N they fold (free height 1.4 mm); the upright fins of the twin lose about 0.7 mm. No reason for a rejection", evidence=f'{P}/verify.out (I-04 hand estimate); docs/DESIGN_GRAMMAR.md, What v0 cannot do'),
 dict(severity='major', what="The premise in the senior's card I-01 (no narrowing slope for the ridge) holds only inside a second 1 mm inset. The lattice outline is already the disc outline minus 1 mm. On the full lattice 84 of 2311 columns (3.6 %) narrow by more than 0.035 mm per mm, all within 1 mm of the lattice edge, mainly at the front corners. The side landings of I-01 use them. Hypothesis, twin and threshold of the card are not affected", evidence=f'{P}/slope_map.out; platform scripts/common/cage_geom.py:15 and :64; work/agents/senior/sites_learn_reh_1228e.py (dout >= 1.0)'),
 dict(severity='major', what="I-02 can be returned for a changed tag although its mechanism is unchanged: the idea was tagged wedge self-locking from a sentence in its weak-point text, while the mechanism sentence describes a soft layer that takes up neck motion. The specification follows the mechanism sentence; its wording was not adapted to the tag", evidence='work/round2/learn_reh_1228e/B/tags/I-02.json (quote); ideas/I-02.json'),
 dict(severity='minor', what='I-02 height loss: hand estimate 1.4 mm at 150 N at the 0.5 mm height, against the S7 limit of 0.25 mm (d/2). A wider strip is not possible (S4)', evidence=f'{P}/verify.out; docs/PLAN.md S7'),
 dict(severity='minor', what='Small hard sections: I-03 pivots 373 MPa at 1164 N if they carry everything (S6). I-01 landings about 10 MPa mean bone pressure at 100 N (S8). Hand estimates', evidence=f'{P}/verify.out')]
out = dict(role='mentor', round=2, batch='learn_reh_1228e', built=built, rejected=[],
 grammar_requests=[
  'contact surface on a recessed hard face that takes over after a given squeeze (I-04 posts, I-03 dots): today a recessed face never touches the bone',
  'surface offset relative to the endplate: protruding or independently curved faces with free height (I-01 ridge, I-03 dots and spring preload)',
  'leaning fin or strut primitive with an angle (I-04 fins, I-02 S-shaped bands are column steps today)',
  'layer-index region: select elements by layer number, so that a shifted part keeps its element count exactly (I-04 twin)',
  'build direction as an option of check S5 (I-02 is meant to be printed on its closed end, I-03 on its side; the compiler builds along Z only)',
  'contact between parts of the cage (fence, stops, sliding pivot): a limit of the case builder, not of the grammar (I-02, I-03)'],
 flags_for_the_integrator=flags,
 self_checks=dict(compile=f'all 8 specifications build at 0.8 and 0.5 mm ({P}/check.out); the command line of ops/geom_compile.py builds all 8 files as handed over ({P}/cli.out)', facts=f'{P}/verify.out (script verify.py)', generator=f'{P}/make_specs.py; run_all.sh repeats everything', drafts=f'{P}/draft1_check.out, draft2_check.out, draft3_check.out',
  not_checked='S2 insertion, S6 strength, S7 height loss, S8 bone pressure and S10 interface shear are not tested by the compiler; the numbers above are hand estimates. The case builder was not run on these files. No simulation was run'),
 summary_zh='''四個點子都寫成了可以製造的設計規格，每個點子另有一份只拿掉關鍵做法的對照設計，共八份。八份在撐高 0.8 毫米和 0.5 毫米下都通過幾何檢查程式，沒有退回任何點子。這一步沒有跑力學模擬，所以還不知道哪一個設計有效。

各設計的主要修改：
一、卡在石縫裡的石頭（I-01）：硬料只在三個地方直接頂住上下骨頭：後方一道橫脊，以及左右前角各一塊。前角的骨縫確實往後收窄；後方橫脊的位置沒有收窄，只是接近平行。其他地方都是 0.8 毫米厚的軟墊。對照設計把軟墊全部換成硬料。
二、鞋墊（I-02）：上下兩片硬板夾一條 1.6 毫米寬的軟條，再用兩條細的 S 形硬帶連起來。軟條再寬，留給椎間盤的空間就會低於一半。對照設計把軟條換成硬料。
三、反向曬衣夾（I-03）：兩片硬板靠左右各一個支點擺動，前後共四根軟彈簧柱。支點改成用細頸和上板相連，因為目前的模型算不出支架內部零件互相頂住的力。對照設計把四根彈簧柱換成硬料。
四、向後斜的軟鰭片（I-04）：鰭片實際傾斜 32 到 34 度，對照設計是直立的，兩者碰到上方骨頭的位置完全相同。

需要先知道的事：
第一，I-04 的模擬可能算不完。只有軟鰭片碰到上方骨頭，粗估在 100 牛頓下鰭片就會整個倒下。真實設計會由硬柱接手承重，但目前的模型做不出這個接手過程。
第二，資深者的實驗卡說骨面沒有任何往後收窄的地方。重新量測後發現，靠近支架邊緣有 3.6% 的面積是往後收窄的，主要在左右前角，I-01 就用了這些位置。實驗卡的假設、對照設計和判定門檻都不受影響。
第三，I-02 可能因為「機制標籤改變」而被程式退回。原本的標籤取自點子裡談弱點的一句話，不是談主要做法的那一句。規格忠於點子的主要做法，沒有為了配合標籤而改寫文字。
第四，I-02 的軟條偏軟，粗估在 150 牛頓下會矮 1.4 毫米，超過規定的上限（撐高量的一半，在 0.5 毫米撐高下是 0.25 毫米）。
第五，支架能不能從前方放進去、強度夠不夠、骨頭壓力高不高，幾何檢查程式都不會檢查，這次也沒有驗證。''')
json.dump(out, open(H + '/../mentor.json', 'w'), indent=1, ensure_ascii=False)
