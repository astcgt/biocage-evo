"""Writes B/mentor.json. Every number comes from check.out, verify.out or i04_layout.py in this folder. usage: python write_mentor.py"""
import json, os
HERE = os.path.dirname(os.path.abspath(__file__)); REL = 'work/round2/learn_reh_1228/B/mentor'
LIM = ("Grammar v0 limit: faces always follow the endplates and nothing can stick out, so the hard height equals the local gap (minus soft layers or recess) and can exceed the front entrance; "
       "insertion (S2) is not checked by the compiler and is unverified")
B = {
 'I-01': (["Horseshoe ring 1.8 mm wide, open over 4 mm at the rear; void 0.58-0.59 (check.out)",
           "Belly 1.0 mm wide and 0.9 mm deep, 0.3 mm proud of the hard walls (one third of its thickness, the squeeze the idea allows); free space on both sides to spread into",
           "Dovetail groove kept: mouth 0.6 mm, bottom 1.0 mm; hard walls at least 0.4 mm; outer edges of the walls stepped at 45 degrees (S5)",
           "Pointed window roof for printing on edge left out: the compiler builds along Z (S5) and the part passes without it",
           "Grammar v0 limit: the belly follows the bone face from the start, so the belly has no crown of its own and is not squeezed into the hollow. The card already says that the climb out of the hollow is not tested",
           "Grammar v0 limit: the recessed hard walls have no contact surface (C3 warning, 504 columns), so the take-over by the frame is not modelled", LIM],
          "Soft bellies held in undercut grooves of a hard horseshoe frame are the only parts that touch the two bone faces, and they can deform into the hollows.",
          "Material only: solid voxels identical, contact columns identical (verify.out)."),
 'I-02': (["Realised lean, head against foot, for the card (verify.out): one 0.2 mm column to the rear / front and one to the outside. Rear struts 5.6 degrees together at the 0.5 mm height (4.0 front-back, 4.0 sideways), front struts 6.8 (4.8 and 4.8); at 0.8 mm 5.0 and 6.0. Twin 0. The card is not void",
           "Struts 2.0 x 2.4 mm (rear) and 2.0 x 2.0 mm (front), hard height 2.4-3.3 mm; joints 0.4 mm soft; sleeves at least 0.4 mm",
           "Base 0.8 / 0.6 mm and shoes 0.8 / 0.6 mm thick (rear / front), so that the front struts stay long enough for a lean near 6 degrees",
           "Sockets in base and shoes replaced by a flat 0.4 mm soft joint: a socket would have to move with the foot and change the base in the twin. Strut ends are rounded by one 0.2 mm step",
           "One sleeve outline that covers both foot positions, so design and twin differ in material only", LIM],
          "Four short hard struts lean outward to the rear and to the front between soft joints, so pushing the base sideways or backward straightens one pair against the bone.",
          "Material only: solid, base, shoes, sleeves and contact columns identical; only foot and strut body move (verify.out)."),
 'I-03': (["Realised lean (verify.out): tip to root 0.4 mm = two columns, 35-41 degrees over the leaning part for the rows that lean to the rear (14 where the outline cuts the first row), 32-39 for the front row; twin 0. Below 0.51 mm depth the root pocket goes straight down",
           "Fins 0.8 mm wide front to back (0.6 mm measured across the leaning fin, idea: 0.8 mm), 0.4 mm proud of the hard stop, pitch 1.4 mm: five rows lean to the rear, the front row leans forward",
           "First drafts refused (compiler: S4_void 0.479-0.491; S5_overhang up to 0.0125, limit 0.005). Changes: holes through the ring wall between the hard posts (at most 2.4 mm wide), ring 1.6 mm, stop surface with 45 degree chamfers at its free edges",
           "One draft compiled at the 0.8 mm height but had the undercut roots merged into one soft layer; now at least 0.4 mm of hard wall stays between two slots and all hard material is one part (verify.out). The undercut is therefore on one side only",
           "Front tip of the ring trimmed at x = 4.4 mm (S5: no unsupported nose in front of the front row)",
           "Grammar v0 limit: the hard stop is recessed and has no contact surface (C3 warning, 739 columns): the soft fins carry the whole load at every load level", LIM],
          "Rows of soft fins lean with their tips to the rear (front row: to the front) and stand proud of a hard ring, so sliding drags the tips and straightens the fins against the bone.",
          "Tip patches, number, width and height of the fins, posts and stop surface identical; only the fins below the tip and their slots move (verify.out: difference 0.26-1.02 mm from the faces)."),
 'I-04': (["S4: two pads of 4 x 6 mm would fill about half of the footprint (48 of 92 mm2). Pads are now about 3.4 x 2.8 mm each, 17.4 mm2 together; void 0.508-0.510",
           "Head from x = 2.2 mm to the front edge, 6 mm wide, as large as in the sketch; one rib of 0.8 mm along each side instead of two; cloth = soft hem between ribs and head; soft band 0.8 mm at the rear",
           "A first layout with a small head and wide ribs gave no contrast for the card: hard front -0.057 against pads -0.054 net slope. With the present head: pads -0.054, hard front of the twin -0.097, twin by area -0.079, contrast 0.025 (senior's estimate 0.041; i04_layout.out, verify.out). Geometry only, not a simulation",
           "The gap under the pads still widens to the rear (net slope -0.054): the 'high in front, low at the rear' gap of the idea does not exist there. The idea's own fall-back is used: pads where the two faces are closer to parallel",
           "Soft cover 0.5 mm on head and ribs reaches the bone, because a recessed face has no contact surface (C3)", LIM],
          "Hard material bears on both bones only at the two rear pads; head and ribs yield under a soft cover.",
          "Material only: the cover (0-0.5 mm from the faces, x > -1.0 mm) is hard (verify.out)."),
 'I-06': (["Realised place of the front pads, for the card: x 2.3 to 4.3 mm, |y| 1.5 to 4.9 mm, 9.8 mm2 together, net slope -0.120; rear feet x -4.3 to -1.7 mm, |y| 1.7 to 5.5 mm, 19.4 mm2, net slope -0.050 (verify.out). With the senior's method this gives -0.064 at an 80 % rear share against -0.074 by area, contrast 0.010 (card: 0.004)",
           "The slope that closes behind the hollow, the premise of the idea, is not there under the feet (net slope -0.050). This is no reason for a rejection; the card tests the smaller backward push",
           "Ring about 1.2 mm thick, clear of the bone, with 45 degree brackets at the posts and beside the pads: without them the ring hangs over more than the 2.0 mm bridge of S5",
           "Pads 1.42 mm high on each side; cup walls 0.4 mm thick and 0.5 mm high; feet 2.6 mm deep with a 45 degree flare and a 0.4 mm soft film",
           "Feet follow the bone instead of an own slope and are not limited to 4.2 mm", LIM],
          "Hard rear feet and tall soft front pads on one flat hard ring send most of the load through the rear bone faces.",
          "Material only: the pads are hard from 0.4 mm below the face on; solid and contact columns identical (verify.out)."),
 'I-09': (["Realised lean (verify.out): 27-30 degrees in the free part of the four middle rows, tip to root 0.2-0.4 mm (one to two columns); the first and the last row are cut by the outline and lean less. Twin 0",
           "Six fins per rail and face (sketch: five), 0.8 mm front to back, 0.5 mm proud, across the full rail width of about 2.5 mm; '0.8 mm wide' of the idea read as the front-to-back size",
           "Slots undercut by 0.2 mm on one side; at least 0.4 mm of hard wall between two slots",
           "S5: the cross bars are clear of the lower bone and would hang free; six soft printing ribs (0.4 mm wide, 2.9 mm2 together) on the lower face only, identical in design and twin. They touch the lower bone and are not part of the idea",
           "First draft refused (compiler: C2_no_contact_over_void, 4 quads): a rib stood one column beside a fin; the rib was moved",
           "Front tip of the frame trimmed at x = 4.2 mm (S5)",
           "Grammar v0 limit: the hard frame is recessed and has no contact surface (C3 warning, 763 columns): the frame never takes over and the fins carry the whole load", LIM],
          "One column of soft fins on every side rail and face leans with all tips to the rear, so a backward push drags the fins upright against the bone.",
          "Tip patches, number, width and height of the fins, frame and printing ribs identical; only the fins below the tip and their slots move (verify.out: difference 0.41-1.10 mm from the faces)."),
 'I-10': (["Pivot places recomputed from the realised contact lines, as the card asks (verify.out): contact lines at x = -3.11 and 3.44 mm. Design pivot at -0.98 mm, front arm / rear arm 2.07-2.08; twin pivot at 0.23 mm, ratio 0.96. Exact places would be -0.92 and 0.17 mm; the lattice step is 0.2 mm",
           "Without the pivots the two hard arms are separate parts at both heights (verify.out), so the load between them passes the pivots and the soft parts only",
           "Pivots 2.4 x 1.6 mm each, 7.7 mm2 together (idea: 5 x 1.6 mm each): S4 leaves no room for wider side bars (void 0.532-0.552)",
           "Handle 2.5 mm deep instead of about 2 mm, so that the lower arm spans no more than the 2.0 mm bridge of S5 on each side of its printing rib",
           "Recess of the middle: one lattice layer (0.15-0.25 mm) instead of 0.1 mm. Stops sit inside the soft strip, 0.5 mm apart (S5)",
           "S5: printing supports, identical in design and twin and not part of the idea: four soft pillars (neck 0.6 x 0.6 mm) between the rear jaws, one soft rib of 0.4 mm under each side bar (1.9 mm2 together, on the lower bone). The rib stands between the two pivot places, 0.8 mm from the design pivot and 0.4 mm from the twin pivot, and shares the load of the lower arm: hand estimate of stiffness, rib about 50 N/mm against 74 N/mm (ends of the side bars free to turn) to 970 N/mm (ends clamped), so its share is between about 5 and 40 % and is not settled (rib_estimate.out)",
           "First draft refused (compiler: S5_overhang 0.0074, limit 0.005): side bars trimmed at |y| = 5.2 mm, pillars moved outward",
           "Limit of the case builder: no contact between parts of the cage, so the overload stops cannot act; the middle of the arms has no contact surface (C3) and cannot take over at high load", LIM],
          "Two hard arms rock on hard pivots set one third of the way from the rear to the front contact line, so load on the front handle presses the rear jaw against the bone with twice the force.",
          "Both pivots, same size and shape, move 1.2 mm forward; arms, contact columns, strip, stops and printing supports identical (verify.out)."),
}
built = [dict(idea_id=i, spec_file=f'{REL}/{i}.spec.json', twin_spec_file=f'{REL}/{i}t.spec.json', repairs=r, mechanism_kept=m, twin_difference=t) for i, (r, m, t) in B.items()]
out = dict(role='mentor', round=2, batch='learn_reh_1228', built=built, rejected=[], grammar_requests=[
    "contact surface on a recessed hard face that takes over after a given squeeze (I-01, I-03, I-09, I-10): today a recessed face never touches the bone",
    "surface offset relative to the endplate: protruding or independently curved faces with free height (I-01, I-02, I-06)",
    "leaning fin or strut primitive with an angle (I-02, I-03, I-09 are column steps today; finer angles need a finer lattice)",
    "mid-height primitive: distance from the mid-surface or height as a fraction of the local column height (I-02, I-06)",
    "automatic printing supports below a recessed frame, reported separately from the design's contact area (I-09, I-10)",
    "build direction as an option of check S5 (I-01, I-09 and I-10 are meant to be printed on edge or on their side; the compiler builds along Z only)",
    "contact between parts of the cage (overload stops, sliding pivots): a limit of the case builder, not of the grammar (I-10)"],
  flags_for_the_integrator=[
    dict(severity='major', what="I-01, I-03 and I-09 touch the bone with soft material only (25.3, 28.8 and 21.8 mm2 on the upper face) and nothing takes over. 100 N gives a mean pressure of 4.0, 3.5 and 4.6 MPa, close to the soft modulus of 5.25 MPa; the soft parts will deform strongly and a run may not be computable",
         evidence='check.out (areas); work/round2/learn_reh_1228/config.json grammar_genes E_soft 5.25; docs/PLAN.md 100 N follower load; own division, not a simulation'),
    dict(severity='minor', what="Mean stress at 1164 N if the smallest hard section between the arms or plates carried everything: I-10 pivots 151 MPa (7.7 mm2), I-02 struts 66 MPa (17.6 mm2). S6 is not tested by the compiler", evidence='verify.out (sections); own division'),
    dict(severity='minor', what="The specifications carry an extra text field 'realisation' that says what was built. 'mechanism' is the sentence of the idea, unchanged. The blind tagger sees both; the compiler ignores the extra field", evidence='make_specs.py, function save')],
  self_checks=dict(compile=f'all 14 specifications build at 0.8 and 0.5 mm ({REL}/check.out, reports in {REL}/build); the command line of ops/geom_compile.py builds all 14 files as handed over ({REL}/cli.out)',
    facts=f'{REL}/verify.out (script verify.py)', generator=f'{REL}/make_specs.py', drafts=f'{REL}/drafts.txt: compiler lines of the refused drafts (the draft files themselves were overwritten)', other=f'{REL}/i04_layout.py, rib_estimate.py, unsup.py, c2.py, view.py, gapmap.py',
    not_checked='S2 insertion, S6 strength, S7 height loss, S8 bone pressure and S10 interface shear are not tested by the compiler. The case builder was not run on these files. No simulation was run'),
  summary_zh=("七個點子都寫成了可以製造的設計規格，每個點子另有一份只拿掉關鍵機制的對照設計，共十四份。十四份在撐高 0.8 毫米和 0.5 毫米下都通過幾何檢查程式，沒有退回任何點子。目前沒有跑力學模擬，所以不知道哪一個設計有效。\n"
    "主要修改如下。\n"
    "一、沙包軟墊（I-01）：軟墊比硬框高 0.3 毫米，嵌在口窄底寬的溝裡；對照設計把軟墊換成硬料，形狀完全相同。\n"
    "二、斜撐塊（I-02）：在 0.5 毫米撐高下，後排實際傾斜 5.6 度，前排 6.8 度，對照設計 0 度，兩者確實不同。\n"
    "三、斜鰭片（I-03）：鰭片傾斜約 32 到 41 度，後方與兩側共五排朝後，前緣一排朝前。環壁開了孔，才保住一半以上的空間。\n"
    "四、雨傘（I-04）：點子要的兩塊 4×6 毫米承重墊會佔掉約一半面積，所以縮小到每塊約 3.4×2.8 毫米。\n"
    "五、後硬前軟（I-06）：硬環加了 45 度的托架，否則列印時會懸空。\n"
    "六、單向鰭片（I-09）：鰭片露出的部分傾斜約 27 到 30 度，全部朝後；前後橫樑下方加了六條很細的軟料支撐，方便列印。\n"
    "七、曬衣夾（I-10）：支點位置依實際接觸線重新計算，前後力臂比是 2.1 比 1，對照設計約 1 比 1。支點截面兩側合計只有 7.7 平方毫米，比點子原本要的小，極限壓力下的強度沒有檢查。\n"
    "需要先知道的限制有四點。\n"
    "第一，I-04 和 I-06 期待後方骨面會把支架往前推，但在這個骨頭模型上，承重位置的骨面仍然是把支架往後推，只是推力比前段小。這兩個設計只能測「往後推的力有沒有變小」。\n"
    "第二，I-01、I-03、I-09 只有軟料碰到骨頭。真實設計中硬框會在軟料壓扁後接手承重，但目前的建模方法做不出這個接手過程，所以軟料要承受全部壓力，變形會很大，模擬可能算不完。\n"
    "第三，I-10 內部的硬止擋在模擬裡碰到也不會互相頂住，所以過載保護沒有被模擬。\n"
    "第四，支架能不能從前方放進去、強度夠不夠、骨頭壓力高不高，幾何檢查程式都不會檢查，這次也沒有驗證。"))
json.dump(out, open(os.path.join(HERE, '..', 'mentor.json'), 'w'), indent=1, ensure_ascii=False); print('written', len(built), 'built')
