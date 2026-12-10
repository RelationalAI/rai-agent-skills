# Path Queries
<!-- v1-SENSITIVE -->

> **PREVIEW.** The path API is still settling. Check the pitfalls table before teaching a pattern that is not shown here.

Path queries answer questions about the routes between entities: whether a route exists, one route per pair, every route, or how many routes there are. They run natively over the ontology. No `Graph()` instance is needed.

A path query has up to three parts. The **pattern** says which paths match. `.exists()` on the pattern is a condition that a matching path exists; it needs no selector. Otherwise a **selector** says which of the matching paths to keep, and the last call says what to return: `.paths()` for the paths themselves or `.count()` for their number.

```python
src, dst = Person.ref(), Person.ref()
pattern = model.path(src.follows.repeat(1, 3), dst)           # 1. pattern

pattern.exists()                                              # a condition: a matching path exists
pattern.any().per(src, dst).paths()                           # one path per pair
pattern.any_shortest().per(src, dst).paths()                  # one shortest path per pair
pattern.all_shortest().per(src, dst).paths()                  # every shortest path per pair
pattern.all_shortest().per(src, dst).count()                  # number of shortest paths per pair
pattern.all().paths()                                         # every matching path
pattern.all().count()                                         # number of matching paths
```

## Choose the selector

Enumerating every path is the most expensive case. Ask for the least that answers the question.

| Question | Write | Cost |
|---|---|---|
| Does a matching path exist? Are X and Y connected? Which pairs, sources or targets are connected? | `pattern.exists()` | Polynomial. No paths are built. |
| One route per connected pair | `pattern.any().per(src, dst).paths()` | Polynomial. |
| One *shortest* route per pair | `pattern.any_shortest().per(src, dst).paths()` | Polynomial. |
| How many routes? | `pattern.all().count()` | Polynomial. No paths are built. |
| How many shortest routes per pair? | `pattern.all_shortest().per(src, dst).count()` | Polynomial. No paths are built. |
| Every shortest route per pair | `pattern.all_shortest().per(src, dst).paths()` | Output can be exponential. Run `.count()` first. |
| Every route | `pattern.all().paths()` | Output can be exponential. Run `.count()` first. |

Today `.any()` returns the same path as `.any_shortest()`. A later release may make `.any()` return a longer path faster, so write `.any_shortest()` only when the route must be shortest.

Some questions should not use the `path` library:

| Question | Use instead |
|---|---|
| The set of nodes reachable from X, on a built `Graph` | `graph.reachable()` |
| Only the length of the shortest route | `graph.distance()` |
| Per-entity counts over one hop | `aggregates.count(...).per(...)` |
| Endpoints of a fixed-length chain | A plain PyRel chain, `Person.follows.follows.name` |

Reach for `.paths()` when the route itself is the answer, or when a predicate or metric runs over the whole sequence: e.g., a value summed along the route ("total weight within budget"), a constraint over the sequence ("traverses at least 2 nodes of type T").

## The pattern

`model.path(...)` takes a sequence of nodes, edges, unions and nested patterns. Nodes are a `Concept` or a `Ref`. Edges are a single-step chain like `Person.follows` or `x.follows`, or a bare `Relationship`. A `model.union(...)` of nodes or of edges goes in a node or edge position, and a nested `model.path(...)` acts as a sub-path. Consecutive arguments are joined: the end of one argument is the start of the next. So `path(src, Person.follows, dst)` binds `src` and `dst` to the two ends of the edge, and `src == Person`. `path(a.ships_to, b.supplies)` traverses the two edges in series, with the final node unnamed. Two adjacent nodes, as in `path(A, B, ...)`, refer to the same node. Nodes before the first edge and after the last edge are the pattern's endpoint identifiers. Omit them and the endpoints are implicit.

- **`.repeat(min, max)`** on an edge sets the hop bounds: `repeat(3)` is exactly 3 hops; `repeat(1, 20)` is 1 to 20, inclusive; `repeat(0, 5)` allows a zero-length path. Always give a finite integer `max`; `math.inf` fails with a `TypeError` when the query runs. A pattern may be repeated once; a second `.repeat()` raises `PathRepeatAppliedTwiceError` and a nested repeat raises `PathAPINotImplemented`.
- **`.where(...)`** attaches a filter to the pattern. It must come *before* `.repeat(...)`; the other order raises `PathFilterAfterRepeatError`. A filter before a repeat is applied to _each matched subpath_ of the final matched Path.
- **Use the return value.** `.where()`, `.repeat()` and `.per()` return a new pattern or selector and leave the original as it is, so one pattern can be shared and specialized in different ways. A call on its own line, such as `pattern.where(f)`, has no effect; write `pattern = pattern.where(f)` or chain the calls.
- **Endpoints must be named** for the grouped selectors. `.per(src, dst)` takes the pattern's first and last node identifiers, in that order. Prefer starting the first edge from the source ref and ending with the target ref, `path(src.edge.repeat(...), dst)`. Write the source as its own node, `path(src, Node.edge.repeat(...), dst)`, when its type differs from the edge's concept, e.g. when the src is a specific subtype but you want to match repeated edges traversing a more generic supertype. Any other grouping raises `PathSelectorPerError`. `.all()` keeps every path, so it has no `.per()`.
- **Each node position needs its own identifier.** Reusing a `Concept`, `Ref` or `Relationship` at two positions raises `PathInternalError`. Write `a, b, c = Node.ref(), Node.ref(), Node.ref()` and use each once.
- **Same relationship, many hops:** `Node.r.repeat(1, N)`. A multi-step chain `Node.r.r` currently raises. A bare `Relationship` currently has no `.repeat()`: `rel.repeat(1, N)` reads as a field named `repeat`, and the pattern raises `PathInternalError: unsupported path segment`. Repeat it as a pattern instead, `model.path(rel).repeat(1, N)`.

### Constructor patterns

**(a) A binary relationship**, direct or derived. When the data holds an intermediary concept with two relationships to the same node type, derive a binary edge between the endpoints and traverse that:

```python
# Intermediary `Message` has .sender and .recipient, both to `Person`s.
Person.messaged = model.Relationship(f"{Person:sender} messaged {Person:recipient}")
a, b = Person.ref(), Person.ref()
model.where(Message.sender(a), Message.recipient(b)).define(a.messaged(b))

src, dst = Person.ref(), Person.ref()
p = model.path(src.messaged.repeat(1, 6), dst).all().paths()
```

**(b) A higher-arity relationship**, only when the intermediary's identity must be recovered *along* the path. The relationship's first field is the source and its last field is the destination; both must be entity-typed, or the pattern raises `PathEdgeLabelError`. Entity-typed fields are stored in and can be read from `relationship_fields`. Value-typed fields cannot; read those with a separate query on the intermediary concept.

```python
# {Node:src} via {Via:v} reaches {Node:dst}: src and dst are entities, v is recovered per hop.
Node.reaches = model.Relationship(f"{Node:src} via {Via:v} reaches {Node:dst}")
model.where(v.from_(src), v.to_(dst)).define(Node.reaches(src, v, dst))
p = model.path(src.reaches.repeat(1, 3), dst).all().paths()

df = model.where(p.relationship_fields).select(
    p.alias("path"),
    p.relationship_fields["index"].alias("hop"),
    p.relationship_fields["field_index"],        # always 1 here: v has field index 1 in `Node.reaches`
    Via(p.relationship_fields).name.alias("via"),
).to_df()
```

**(c) Different relationships in series.** Pass them as separate edges. Consecutive edges share the node between them: below, `b` ends the `ships_to` hop and starts the `supplies` hop.

```python
a, b = Node.ref(), Node.ref()
model.path(a.ships_to, b.supplies).all().paths()                 # one of each, in order
model.path(a.ships_to, b.supplies).repeat(1, 5).all().paths()    # the pair, repeated up to 5 times
```

**(d) A union of nodes or edges.** `model.union(...)` in a node position matches any of its members; in an edge position it traverses any of its members.

```python
model.path(src, model.union(Dog, Person), ...)               # this node is a Dog or a Person
model.path(src, model.union(Node.ships_to, supplies), dst)   # this hop is either relationship
```

Union members have rules of their own. A member of a node union cannot be referenced outside the union, not even in an attached `.where()`. Edge-union members must be single-hop and unrepeated and may not be unary. An edge union can only be filtered on when every member is a chain from the same ref, e.g., if the path pattern contains `model.union(e.eats, e.chews)`, you may attach a filter on `e`. A union of path()s is not supported.

### `path(...).repeat()` is not `edge.repeat()`

`Criminal.follows.repeat(3)` repeats the edge: only the source must be a `Criminal`. `model.path(Criminal.follows).repeat(3)` repeats the pattern: every intermediate node must be a `Criminal`. Identifiers inside a repeated `path()` are scoped to it. They cannot be referenced outside it, and a repeated pattern cannot contain another repeat.

## Reading a path

`.paths()` returns a `DerivedColumn` of `Path` values. Bind it with a walrus inside `where()` and read its properties. Each property has two shapes:

- **Projection, in `select(...)`:** `p.length`; `p.nodes["index"]` for the position column and `Concept(p.nodes).property` to cast the node and read a property; `p.relationships["relationship"]` for the per-hop edge identifier.
- **Constraint, in `where(...)`:** you can filter on `Path` properties like length, nodes, relationships, and relationship fields. `p.nodes` is indexed by position, and `p.relationships` and `p.relationship_fields` by hop. For example, `idx = Integer.ref(); where(p, Flagged(p.nodes(idx)))` filters for paths where at least one node is flagged.

A path `p` has `L := p.length` hops, and thus has `L + 1` nodes at positions `0..L`. The pattern's endpoint identifiers unify with positions `0` and `p.length`, so `src` and `dst` can be used in the enclosing `where()`, `select()` and `define()`.

```python
src, dst = Node.ref(), Node.ref()
df = model.where(
    p := model.path(src.linked.repeat(1, 5), dst).any_shortest().per(src, dst).paths(),
).select(src.id, dst.id, p.length, p.nodes["index"], Node(p.nodes).id.alias("node")).to_df()
```

**`.exists()`** is a condition, not a column. Use it as a filter in `where()`, or call `.as_bool()` on it to select `True`/`False`. Which endpoints you select decides what is checked: `select(src, dst, pattern.exists().as_bool())` answers per pair, `select(src, ...)` whether each source reaches any target, `select(dst, ...)` whether any source reaches each target, and `select(pattern.exists().as_bool())` whether any matching path exists at all. An attached `.where()` changes which rows are `True`, e.g., `select(src, dst, pattern.where(src.id == 1).exists().as_bool())`; only an enclosing `where()` drops rows, e.g., `where(src.id == 1).select(src, dst, pattern.exists().as_bool())`.

**Counts** are aggregates. Used bare they give the global total, or no row when nothing matches; `n | 0` gives 0. Group them where they are used, `n.per(dst)`, like any PyRel aggregate. A group with no path gets a missing value, not 0; write `n.per(dst) | 0` to get 0. For `.all_shortest()`, the selector's `.per(src, dst)` decides which paths count as shortest and the result's `.per(...)` decides how the count is summed.

## Where to put a filter

A filter can go in three places. Prefer the tightest one that fits, because it prunes during the search rather than after.

**1. In the pattern: node types.** Pass typed refs as endpoints or interior nodes.

```python
src, dst = SrcType.ref(), DstType.ref()  # Restricts the type of src and dst
p = model.path(src, Node.linked.repeat(1, N), dst).any_shortest().per(src, dst).paths()
```

**2. In an attached `.where()`: one node, both ends of one hop, or the path's first and last node.** A filter on one node or on one hop is built into the search. A filter that relates the first node to the last node is accepted, but it runs after the search, so it does not prune.

```python
a, b, src, dst = Node.ref(), Node.ref(), Node.ref(), Node.ref()
model.path(a.ships_to, b.supplies).where(b.location == "Seattle")                     # one node's property
model.path(a.ships_to, b.supplies).where(VIP(a))                                      # one node's type
model.path(a.ships_to, b.supplies).where(a.id < b.id)                                 # both ends of one hop
model.path(src.linked.repeat(1, N), dst).where(src.id == "X", dst.id == "Y")          # two one-node filters; both prune
model.path(src.linked.repeat(1, N), dst).where(src.rank < dst.rank)                   # relates first and last node; runs after the search
```

Supported spellings reference the node identifier directly: `VIP(x)`, `vip(x)` for a bare relationship, `x.is_vip` for an attached one, and expressions over literals like `x.age + 2 > 20`. Spellings that introduce a fresh variable are rejected (raises `PathInternalError: could not be routed`): `x == VIP.ref()`, `Person.is_vip(x)`, `Person.age(x) > 20`. A filter that spans more than one hop raises `PathInternalError`, unless it references only the path's first and last node. Set membership, `x.id.in_([...])`, also raises `PathInternalError`; use form 3, or define a unary relationship for the set and filter on that.

**3. In the enclosing `where()`: whole-path and per-node conditions.** These apply after the search. Bind the path first.

```python
src, dst = SrcType.ref(), DstType.ref()
idx = Integer.ref()
p = model.path(src, Node.linked.repeat(1, N), dst).all().paths()
model.where(p, src.id.in_(["X", "Y"]))                              # endpoint set membership
model.where(p, p.length == 7)                                       # whole-path property
model.where(p, Flagged(p.nodes(idx)))                               # SOME node is flagged
model.where(p, not_(where(Flagged(p.nodes(idx)))))                  # NO node is flagged
model.where(p, Node(p.nodes(p.length - 1)).location == "New York")  # the node before the end
```

Only the endpoints unify outside the pattern. Referencing an interior identifier in the enclosing `where()`, `select()` or `define()` raises `PathVariableUnificationError`; filter interior nodes with form 2 or with `p.nodes(idx)`. Existential and universal are easy to confuse: `where(p, pred(p.nodes(idx)))` keeps paths where *some* node satisfies the predicate; wrap the predicate in `not_(where(...))` to keep paths where *no* node does.

Model a flag as a subconcept (`Flagged(x)`) or a unary relationship (`x.is_flagged`), which hold only the true cases. A bare `Boolean` property such as `x.flagged` checks only that a value exists, so it matches `False` too; `not_(where(...))` on it drops paths through nodes marked `False`; compare explicitly with `x.flagged == True` instead.

A universal "only through unflagged nodes" condition is cheaper as an attached filter on a nested, repeated segment:

```python
link_from_unflagged_src = model.path(Node.linked).where(not_(Flagged(Node)))
p = model.path(src, link_from_unflagged_src.repeat(1, N), dst) \
         .where(not_(Flagged(dst))).all().paths()
```

## Aggregate along a route

Score or rank routes by a per-node value summed over the sequence. `reachable()` and `distance()` discard the sequence, so this is a path-only operation. The per-node value is often an upstream reasoner output, such as a centrality score.

```python
from relationalai.semantics.std import aggregates

src, dst = SrcType.ref(), DstType.ref()
p = model.path(src, Node.linked.repeat(1, N), dst).all().paths()
model.where(p, total := aggregates.sum(Node(p.nodes).value).per(p)).select(p, total)
```

Count paths with the counting selectors, not with `count()` over `.paths()`. `aggregates.count(p)` over `.all().paths()` enumerates every path first; `.all().count()` does not, so it may be significantly faster.

## Walks, cycles, and path restrictors

`.all().paths()` and `.all().count()` have **walk** semantics: a path may revisit nodes and edges. There are no simple path (no repeated nodes except the endpoints), acyclic path (no repeated nodes), or trail (no repeated edges) restrictors.

- **On a DAG** (bills of materials, dependency and supply graphs), walks are acyclic paths already. Check with `Graph.is_acyclic()` if unsure.
- **On a cyclic graph**, to keep only walks that never revisit a node (i.e., acyclic paths), filter after enumeration:
  ```python
  i, j = Integer.ref(), Integer.ref()
  acyclic = model.where(p, not_(where(i < j, p.nodes(i) == p.nodes(j))))
  ```
  This filter runs after the search, so it does not reduce its cost. Currently, acyclic/simple paths and trails cannot be counted without enumerating them.

For every route question, decide whether walks answer it or it requires a restrictor; state that choice in the answer as a business condition, such as "routes that do not visit a site twice".

## Save and classify paths

`Path` is a concept. Attach relationships to flag, classify and query paths like any entity, and bind a path back onto the concept it belongs to:

```python
critical = model.Relationship(f"{Path:p} is a critical path")
model.where(p := model.path(...).all().paths(), <predicate over p>).define(critical(p))

Concept.route = model.Relationship(f"{Concept} has {Path}")
model.where(p := model.path(src, ..., dst).any_shortest().per(src, dst).paths()).define(src.route(p))
```

## Pitfalls

| Mistake | Cause | Fix |
|---|---|---|
| Enumeration blows up or runs forever | `.all().paths()` and `.all_shortest().paths()` can produce exponentially many paths | Use `.exists()`, `.any_shortest()` or a `.count()` if that answers the question. Otherwise, apply filters in an attached `.where()`, and run `.all().count()` first |
| A `.where()` or `.repeat()` has no effect | The call's result was dropped, as in `pattern.where(f)` on its own line; these methods return a new pattern | `pattern = pattern.where(f)`, or chain the calls |
| A count is missing instead of 0 | Groups with no path produce no row | Append `\| 0` to the grouped count: `n.per(dst) \| 0` |
| `Chain.repeat(N)` and `path(...).repeat(N)` give different answers | Edge-repeat constrains only the source; pattern-repeat constrains every interior node | `C.r.repeat(3)` for "starts at a C"; `path(C.r).repeat(3)` for "every node is a C" |
| Integer columns error in pandas | Index and id columns arrive as `Int128` | Cast with `.astype(int)` before pandas math or grouping |

## Cross-link

Graph-level questions (centrality, community, components) go through `Graph()`; see [algorithm-selection.md](algorithm-selection.md). A path query can consume a `Graph()` output, such as a centrality score, as the per-node value it sums along a route.
