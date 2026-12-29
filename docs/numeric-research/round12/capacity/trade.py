"""Price of growth for a guard who gains only vitality."""

from design import *

for item in (20, 21, 30):
    units = [one(i, k, 30, 20) for i, k in enumerate((13, 0, 14))]
    units[2] = resolve(physical(2, *CAT[14], (20, item, 20, 20, 20, 20)), 2, 30)
    g, fx, _ = assemble(units)
    E = [a.base.ehp(0.5) for a in g]
    tax = penalty("12", E)
    print(item, sum(E), tax[2], 16 * g[2].base.a * (1 - tax[2]))
