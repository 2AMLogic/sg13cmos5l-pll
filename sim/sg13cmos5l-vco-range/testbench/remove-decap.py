import sys, klayout.db as db
ly = db.Layout(); ly.read(sys.argv[1]); top = ly.cell("pll_vco")
removed = []
for inst in list(top.each_inst()):
    n = inst.cell.name
    if "XCDECAP" in n.upper():
        removed.append(n); inst.delete()
print("instances removed:", removed, "children:", sorted({i.cell.name for i in top.each_inst()}))
assert len(removed) == 1
for c in list(ly.top_cells()):
    if c.name != "pll_vco": ly.prune_cell(c.cell_index(), -1)
ly.write(sys.argv[2])
