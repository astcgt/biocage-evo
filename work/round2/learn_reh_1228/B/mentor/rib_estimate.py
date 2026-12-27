"""I-10: hand estimate of how much load the soft printing rib under the lower arm can share. Beam formulas, not a simulation. usage: python rib_estimate.py"""
Eh, Es = 625.0, 5.25                       # MPa, work/round2/learn_reh_1228/config.json grammar_genes
I = 2 * 2.4 * 1.2 ** 3 / 12                # mm4, two side bars 2.4 mm wide, 1.2 mm thick
rib = Es * 1.92 / .2                       # N/mm, rib area 1.92 mm2 (check.out), one layer of about 0.2 mm
free, clamped = 48 * Eh * I / 6.55 ** 3, 192 * Eh * I / 4.4 ** 3      # span between the contact lines (verify.out) / between jaw and handle edges
print(f'rib {rib:.0f} N/mm; side bars {free:.0f} N/mm with free ends, {clamped:.0f} N/mm with clamped ends; share of the rib {rib / (rib + free):.2f} to {rib / (rib + clamped):.2f}')
