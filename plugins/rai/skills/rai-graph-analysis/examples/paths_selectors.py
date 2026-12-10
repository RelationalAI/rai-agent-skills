# Pattern: answer a route question without enumerating every route.
# One pattern, four selectors. All four run in time polynomial in the graph size:
#   - pattern.exists(): which (src, dst) pairs are connected
#   - pattern.any_shortest().per(src, dst).paths(): one shortest route per pair
#   - pattern.all_shortest().per(src, dst).count(): how many shortest routes per pair
#   - pattern.all().count(): how many routes in total, counted as walks
# The functions .all_shortest().per(src, dst).paths() and .all().paths() are
# for enumerating all-shortest/all routes; their output can be exponential.
# The start filter is attached to the pattern with .where(), so it prunes during the
# search instead of filtering a finished result. Paths is PREVIEW.

from relationalai.semantics import Integer, Model, String

model = Model("paths_selectors")

# --- Ontology: sites that ship to each other ---
Site = model.Concept("Site", identify_by={"id": Integer})
Site.name = model.Property(f"{Site} has name {String:name}")
Site.ships_to = model.Relationship(f"{Site} ships to {Site}")

# --- Sample data: two 2-hop routes from Plant to Store, and a cycle back to Plant ---
sites = model.data([
    {"id": 1, "name": "Plant"},
    {"id": 2, "name": "Hub A"},
    {"id": 3, "name": "Hub B"},
    {"id": 4, "name": "Store"},
    {"id": 5, "name": "Depot"},
])
model.define(Site.new(id=sites.id, name=sites.name))

edges = model.data([
    {"src": 1, "dst": 2}, {"src": 2, "dst": 4},   # Plant -> Hub A -> Store
    {"src": 1, "dst": 3}, {"src": 3, "dst": 4},   # Plant -> Hub B -> Store
    {"src": 4, "dst": 5}, {"src": 5, "dst": 1},   # Store -> Depot -> Plant (a cycle)
])
model.define(Site.lookup(id=edges.src).ships_to(Site.lookup(id=edges.dst)))

# --- The pattern: routes of 1 to 4 hops that start at the Plant. The endpoints are
#     named so .per() can use them. The start filter is attached, so it prunes. ---
src, dst = Site.ref(), Site.ref()
from_plant = model.path(src.ships_to.repeat(1, 4), dst).where(src.name == "Plant")

# 1. Which sites can the Plant reach? .exists() is a condition, used as a filter.
reach = model.where(from_plant.exists()).select(dst.name.alias("site")).to_df()
print("Plant reaches:", ", ".join(sorted(reach["site"])))

# 2. One shortest route per pair, with its length.
shortest = model.where(
    p := from_plant.any_shortest().per(src, dst).paths()
).select(dst.name.alias("site"), p.length.alias("hops")).to_df()
print("\nShortest route from Plant, by destination:")
print(shortest.sort_values("site").to_string(index=False))

# 3. How many shortest routes per pair? Store has two: via Hub A and via Hub B.
#    The count is an aggregate: group it where it is used with .per(dst), and bind it
#    in where() so destinations with no route are left out instead of showing a gap.
per_pair = model.where(
    c := from_plant.all_shortest().per(src, dst).count().per(dst)
).select(
    dst.name.alias("site"), c.alias("num_shortest"),
).to_df()
print("\nNumber of shortest routes from Plant, by destination:")
print(per_pair.sort_values("site").to_string(index=False))

# 4. How many routes leave the Plant in total? Walks around the cycle count too.
#    This is the number .all().paths() would enumerate; check it before enumerating.
total = model.where(
    n_all := from_plant.all().count()
).select(n_all.alias("num_routes")).to_df()
print(f"\n{int(total.iloc[0, 0])} routes of 1 to 4 hops from the Plant (counted, not enumerated)")
