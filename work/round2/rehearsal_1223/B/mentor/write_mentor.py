import json, os
H = os.path.dirname(os.path.abspath(__file__)); D = 'work/round2/rehearsal_1223/B/mentor'
FEET = "S5 (45 degree / 2 mm bridge rule): the frame is recessed from the lower endplate, so soft printing feet (0.4 mm wide on the lower face) were added; {}. They touch the lower bone and are not part of the idea"
STATIC = "grammar v0 limit: only one static shape can be described, so folding flat for insertion is not in the specification; insertion (S2) is not checked by the compiler and is unverified"
def b(i, rep, kept): return dict(idea_id=i, spec_file=f'{D}/{i}.spec.json', twin_spec_file=f'{D}/{i}t.spec.json', repairs=rep, mechanism_kept=kept)
built = [
 b('I-01', [FEET.format('design 2.24 mm2, twin 2.08 mm2, against 19.0 / 18.2 mm2 of pads') ,
   "S7 / S6 and grammar v0 limit (a recessed column has no contact surface, so the recessed frame can never meet the bone): each hard cone is wide and ends one layer below the soft surface. Hard material at a pad is therefore about 5.6 mm tall at the rear midline (0.8 mm height), above the 4.9 mm the idea asks for; the frame itself stays at 4.5 mm or less",
   "S5 (0.4 mm walls): one long pad per side arm and three pads on the rear bar instead of a row of small domes; two closed air cells of 0.4 mm per pad with flat roofs; no dome, because the faces follow the endplates",
   "Twin: the pads are mirrored about x = 0.32 mm, but the three front-bar pads sit 0.24 mm (middle) and 0.64 mm (outer) further back than the exact mirror image, because the front outline is narrower. Pad area differs by 4.6 %, lower-face area with feet by 4.9 % (card limit 5 %)"],
   "Soft air-cell pads with hard cones touch the bone only on the rear bar and the rear half of the side arms, in the hollow, and the hard ring stays clear of the bone."),
 b('I-02', [FEET.format('2.88 mm2, identical in design and twin, against about 8.2-8.6 mm2 of lobes; about 15-18 % of the lower-face force in my small-strain estimate'),
   "S3 (one part): the axle is a hard half-round bearing fused to the frame, and each lobe is bonded to it through a thin soft sleeve; turning is elastic, not a free joint",
   "S8 / S6: two axles per side beam instead of one (four lobes per endplate), to spread the load",
   "Hard stops: the frame ledge under the lobe skirts with one soft layer between; a stop across an open gap would not act, because the case builder defines no contact between parts of the cage",
   "Lattice: the spiral outline is a staircase and the contact patch follows the endplate", STATIC],
   "Each lobe touches one endplate 0.8 mm behind its axle and turns on a soft sleeve, so backward drag of the frame turns it higher; in the twin the offset is zero."),
 b('I-03', [FEET.format('4.00 mm2, identical in design and twin, against 12.5 mm2 of tips'),
   "Lean 0.4 mm (two lattice columns, the minimum named on the card) over 1.8 mm of height = 12.5 degrees, slightly above the 8-12 degrees of the idea",
   "S3: the round root seat is a bonded hard root; soft material only surrounds the last 0.4 mm of the root",
   "A clear gap was cut around each foot. In earlier drafts the foot touched the pocket wall along an edge or a side and the lean gave no extra push on the bone; joins.py now finds every foot separate from the frame above its root",
   "The gap walls are the idea's hard stops, but they cannot act in the model (no contact between parts of the cage)", STATIC],
   "Four backward-leaning hard feet per endplate stand between a recessed horseshoe frame and the bone, so moving the frame backward straightens them; in the twin they are upright with the same tips."),
 b('I-04', [FEET.format('design 2.56 mm2, twin 2.16 mm2, against 10.2 / 10.4 mm2 of ridges'),
   "S3: the round pivot in its groove is a bonded hard neck, 0.8 mm long front to back",
   "S7: the slot between the arms is about 0.45 mm and filled with soft material, so the arms cannot fold together under load; the front spring is thicker",
   "Card condition (ridge behind the pivot, in the hollow): pivot at x = -0.6, design ridge at x = -2.4, twin ridge at x = +1.2 mm, lever arm 1.8 mm in both",
   "Grammar v0 limit: the slot is placed at a fixed distance from the lower endplate, because no primitive follows the mid-height; the upper arm is thicker than the lower one at the rear"],
   "Two U-shaped hard arms, joined by side pivots and a soft front spring, touch the bone only through rounded transverse ridges that sit in the hollow behind the pivot."),
]
fe = [json.loads(l) for l in open(H + '/fe_check.out')]
out = dict(role='mentor', round=0, batch='rehearsal_1223', built=built, rejected=[],
 grammar_requests=["mid-height primitive: distance from the mid-surface, or height as a fraction of the local column height (needed by I-04, useful for I-02 and I-03)",
  "inclined strut / wedge primitive with an angle, and a cylinder with a left-right axis (I-02 and I-03 are staircases of slabs today)",
  "automatic printing supports below a recessed frame, reported separately from the design's contact area",
  "contact between parts of the cage (hard stops, sliding seats): not a grammar item but a limit of the case builder that I-02, I-03 and I-04 meet",
  "compiler warning when two hard parts share only an edge or a corner"],
 self_checks=dict(compile="all 8 specifications build at 0.8 and 0.5 mm (mentor/check.out)", separation="mentor/joins.out",
  small_strain_estimate=dict(rows=fe, height_mm=0.5, script=D + '/fe_check.py', meaning="linear voxel model between two rigid bonded faces, used only to choose repairs. clamp_top / clamp_bottom = push on the bone (N) when the frame is moved 0.1 mm backward; not a platform result and not a score"),
  open_risk="S7 (height loss at most d/2 at 150 N) is not checked by the compiler. The linear estimate at 0.5 mm height gives 0.59 mm (I-01), 0.73 mm (I-02) and 0.45 mm (I-04) per 100 N, above the 0.25 mm limit; I-03 gives 0.13 mm per 100 N. The estimate ignores the stiffening of the soft material at large strain, so only the simulation decides."),
 summary_zh="四個點子都寫成了可以製造的設計規格，每個點子另有一份拿掉關鍵機制的對照組，共八份；八份在撐高 0.8 毫米和 0.5 毫米下都通過幾何檢查程式。沒有退回任何點子，也還沒有跑任何正式模擬。主要修改有三類。第一，硬框離開下方骨面後列印時會懸空，所以八份規格都加了細小的軟料支撐腳；支撐腳會碰到下方骨面，不屬於原來的點子。凸輪和斜撐腳兩個點子的設計與對照組用相同的支撐腳，軟木塞和曬衣夾兩個點子的支撐腳位置和面積略有不同。第二，支架必須是一整塊，所以凸輪的轉軸、斜撐腳的根部和曬衣夾的支點都改成黏在一起、靠材料變形轉動，不是能自由轉動的關節。第三，模型不計算支架內部零件互相碰撞，隔著空隙的硬擋塊在模擬裡不會發揮作用。我用簡化的小變形計算檢查機制：把框架往後移 0.1 毫米時，凸輪和斜撐腳的設計會把骨面壓得更緊，兩者的對照組不會；這只用來決定怎麼修改，不是正式結果。需要注意的風險：同一個簡化計算顯示，軟木塞、凸輪、曬衣夾三個設計在撐高 0.5 毫米時偏軟，受壓後的高度損失可能超過規定上限，要由正式模擬判定。另外，能不能從前方放入還沒有檢查，規格描述的是放到定位後的形狀。")
json.dump(out, open(H + '/../mentor.json', 'w'), indent=1, ensure_ascii=False)
