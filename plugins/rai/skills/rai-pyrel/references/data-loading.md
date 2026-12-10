<!-- TOC -->
- [Data Loading Patterns](#data-loading-patterns)
  - [Snowflake Type Mapping](#snowflake-type-mapping)
  - [Primitive Binding (Properties)](#primitive-binding-properties)
  - [Entity Reference Binding (Relationships / FKs)](#entity-reference-binding-relationships--fks)
  - [to_schema() Rules](#to_schema-rules)
  - [Boolean Columns from Source Data](#boolean-columns-from-source-data)
  - [Date and DateTime Columns](#date-and-datetime-columns)
  - [Optional vs Required Columns](#optional-vs-required-columns)
  - [Multiarity Property Loading](#multiarity-property-loading)
  - [Common Data Loading Mistakes](#common-data-loading-mistakes)
  - [Programmatic Entity Creation](#programmatic-entity-creation)
<!-- /TOC -->

## Data Loading Patterns

Comprehensive reference for binding source data to concepts. Covers all three data source types (`model.Table()`, `model.data(pandas.read_csv(...))`, `model.data(rows)`) and both binding targets (primitive properties and entity references).

### Snowflake Type Mapping

Always derive property types from `INFORMATION_SCHEMA.COLUMNS` (`DATA_TYPE`, `NUMERIC_SCALE`), not from column names, CSV samples, or other ontologies. The schema is the single source of truth.

| Snowflake type | RAI base type |
|---|---|
| VARCHAR, TEXT | `String` |
| NUMBER(p,s) where s > 0 | `Float` |
| NUMBER, INT (no scale) | `Integer` |
| FLOAT, DOUBLE | `Float` |
| DATE | `Date` |
| TIMESTAMP_NTZ, TIMESTAMP | `DateTime` |
| BOOLEAN | `Boolean` property, or unary `Relationship` for flag-style |

---

### Primitive Binding (Properties)

Primitives are scalar values (`String`, `Integer`, `Float`, `Date`, `DateTime`) bound to a concept via `model.Property()`.

#### Explicit column mapping

Works with all data source types. Use when column names differ from property names, or when you want precise control. Pass the identity keywords and the row's other scalar and foreign-key columns to the one `.new()` call, nullable ones included. This relies on `identify_by` on the concept: without it every keyword is part of the identity ([Optional vs Required Columns](#optional-vs-required-columns)).

```python
# model.Table()
src = model.Table("DB.SCHEMA.CUSTOMERS")
model.define(
    Customer.new(
        id=src.C_CUSTKEY,
        name=src.C_NAME,
        credit_limit=src.C_ACCTBAL,
    )
)

# model.data(pandas.read_csv(...))
from pandas import read_csv
csv_data = model.data(read_csv("customers.csv"))
model.define(
    Customer.new(
        id=csv_data.customer_id,
        name=csv_data.customer_name,
        credit_limit=csv_data.account_balance,
    )
)

# model.data(rows)
rows_data = model.data(customer_rows)
model.define(
    Customer.new(
        id=rows_data.id,
        name=rows_data.name,
        credit_limit=rows_data.credit_limit,
    )
)
```

#### Auto-mapping with `to_schema()`

Works with all data source types. Column/key names must match property names exactly.

```python
# model.Table()
schema = model.Table("DB.SCHEMA.PRODUCTS").to_schema(exclude=["internal_col"])
model.define(Product.new(schema))

# model.data(pandas.read_csv(...))
from pandas import read_csv
model.define(Product.new(model.data(read_csv("products.csv")).to_schema()))

# model.data(rows)
model.define(Product.new(model.data(product_rows).to_schema()))
```

#### Properties from another table: separate binding with `lookup`

When a property's column lives in a different table from the one that creates the entity, bind it in its own statement and match the entity with `lookup()` on its identity. Columns of the creating table belong in its `.new()` call instead: a nullable column does not need its own statement.

```python
scores = model.Table("DB.SCHEMA.CUSTOMER_SCORES")
model.define(Customer.lookup(id=scores.CUST_ID).credit_score(scores.SCORE))
```

---

### Entity Reference Binding (Relationships / FKs)

Entity references connect one concept to another: a functional FK (one target per entity) is a `model.Property()`, a many-to-many link a `model.Relationship()`. The source data contains a FK value (e.g., `REGION_ID`) that must be resolved to an existing entity.

#### Inline FK in `.new()`

Bind the FK as a keyword argument to `.new()` using `lookup()` on the target concept.

```python
src = model.Table("DB.SCHEMA.NATIONS")
model.define(Nation.new(
    id=src.N_NATIONKEY,
    name=src.N_NAME,
    region=Region.lookup(id=src.N_REGIONKEY),
))
```

#### `to_schema()` with FK kwargs

Auto-map scalar properties and bind FKs explicitly in the same `.new()` call. Exclude FK columns from `to_schema()` to avoid type errors.

```python
order_data = model.data(order_rows)
model.define(
    Order.new(
        order_data.to_schema(exclude=["customer_id", "product_id"]),
        customer=Customer.lookup(id=order_data.customer_id),
        product=Product.lookup(id=order_data.product_id),
    )
)
```

#### Chained `lookup`

When a table only links entities that other tables create (a link table of orders and their customers), resolve both from its row in one statement. No `where()` or `ref()` needed. An ID that no other table establishes creates no link.

```python
src = model.Table("DB.SCHEMA.ORDER_CUSTOMERS")
model.define(
    Order.lookup(id=src.ORDER_ID)
    .ordered_by(Customer.lookup(id=src.CUSTOMER_ID))
)
```

#### Multi-hop FK chain

Traverse multiple tables to establish a relationship between non-adjacent concepts.

```python
model.define(Demand.customer_site(Site)).where(
    Demand.id == demand_src.id,
    demand_src.customer_id == customer_src.id,
    Site.id == customer_src.site_id,
)
```

#### Self-referential relationship

Two lookups on the same concept bind the two ends of the link, so no `.ref()` is needed.

```python
model.define(Task.lookup(id=deps_data.task_id).depends_on(Task.lookup(id=deps_data.depends_on_id)))
```

---

### `to_schema()` Rules

| Behavior | Detail |
|---|---|
| **Auto-maps** | All columns/keys to concept properties with matching names |
| **Does NOT handle** | FK/Relationship columns — must be excluded and bound separately |
| **No rename** | Cannot remap column names to different property names; use explicit mapping instead |
| **`exclude` param** | `to_schema(exclude=["col1", "col2"])` skips listed columns |
| **Casing** | Snowflake normalizes unquoted identifiers to UPPERCASE; column names in schema dicts must match. Quoted case-sensitive identifiers are supported for tables and columns |
| **Combinable** | Can be mixed with explicit kwargs in the same `.new()` call |

---

### Boolean Columns from Source Data

A Boolean column that reads as a flag ("Order is urgent") maps to a unary Relationship or an entity subtype. Keep it a `Boolean` Property only when the value itself is data.

#### Unary flag from boolean source column

Set the flag in its own statement, filtered on `== True`. Do not pass the column as a `.new()` keyword (`Order.new(id=..., is_drink_order=order_src.IS_DRINK_ORDER)`): a unary flag holds no value, so that sets the flag on every row, `False` and NULL included.

```python
model.where(order_src.IS_DRINK_ORDER == True).define(
    Order.lookup(id=order_src.ORDER_ID).is_drink_order()
)
```

#### Unary flag from string/enum comparison

```python
model.where(Part.stock_status == "CRITICAL_SHORTAGE").define(
    Part.is_critical_shortage()
)
```

#### Unary flag from expression

```python
model.where(
    Date(LineItem.commit_date) < Date(LineItem.receipt_date),
).define(LineItem.is_late())
```

#### Entity subtype from boolean column

Use when the boolean distinguishes a meaningful domain category that carries its own properties or relationships.

```python
EnterpriseCustomer = model.Concept("EnterpriseCustomer", extends=[Customer])

model.where(customer_src.C_IS_ENTERPRISE == True).define(
    EnterpriseCustomer(Customer.lookup(id=customer_src.C_CUSTKEY))
)
```

---

### Date and DateTime Columns

`model.Table()` maps Snowflake `DATE` and `TIMESTAMP` columns automatically. For `model.data()`, the values must be properly typed Python objects — not strings. The snippets below assume `Order` and `Customer` declare `identify_by` (by `id` and by `name`) and the properties they load.

#### List of dicts

Use Python `date` and `datetime` objects directly in dict values.

```python
from datetime import date, datetime

rows = [
    {"id": 1, "order_date": date(2024, 6, 10), "created_at": datetime(2024, 6, 10, 9, 30, 0)},
    {"id": 2, "order_date": date(2024, 11, 3), "created_at": datetime(2024, 11, 3, 14, 0, 0)},
]
src = model.data(rows)
model.define(Order.new(id=src.id, order_date=src.order_date, created_at=src.created_at))
```

#### List of tuples with `columns=`

When data is naturally columnar (e.g., parameter grids), use tuples with explicit column names:

```python
src = model.data([("Alice", 30), ("Bob", 25)], columns=["name", "age"])
model.define(Customer.new(name=src.name, age=src.age))
```

Without `columns=`, integer labels are used (`col0`, `col1`, etc.).

#### pandas DataFrame

For `DateTime` properties, use `pd.to_datetime()` to ensure columns have `datetime64` dtype. For `Date` properties, keep Python `date` objects as-is — do **not** convert with `pd.to_datetime()`, which produces `datetime64` and causes a `TyperError`.

```python
from datetime import date, datetime
import pandas as pd

df = pd.DataFrame([
    {"id": 1, "order_date": date(2024, 6, 10), "created_at": datetime(2024, 6, 10, 9, 30, 0)},
    {"id": 2, "order_date": date(2024, 11, 3), "created_at": datetime(2024, 11, 3, 14, 0, 0)},
])
# DateTime columns: convert to datetime64 with pd.to_datetime()
df["created_at"] = pd.to_datetime(df["created_at"])
# Date columns: keep as Python date objects — do NOT use pd.to_datetime()

src = model.data(df)
model.define(Order.new(id=src.id, order_date=src.order_date, created_at=src.created_at))
```

**Common mistakes:**
- Passing date strings (e.g., `"2024-06-10"`) without conversion causes query errors or empty result sets. Always use typed Python objects.
- Using `pd.to_datetime()` on a `Date` property column converts it to `datetime64`, which mismatches the `Date` type and causes a `TyperError`.

---

### Optional vs Required Columns

With `identify_by`, only the identity keywords of `.new()` are required. A row whose identity values are present creates the entity; every other keyword is optional, and a NULL leaves just that property unset. So load a whole row in one `.new()` call, nullable columns included:

```python
Region = model.Concept("Region", identify_by={"id": Integer})
Region.name = model.Property(f"{Region} has {String:name}")
Region.comment = model.Property(f"{Region} has {String:comment}")
# Regions with a NULL name or comment are still created; those properties stay unset.
model.define(Region.new(id=src.R_REGIONKEY, name=src.R_NAME, comment=src.R_COMMENT))
```

Without `identify_by`, every keyword passed to `.new()` is part of the identity, so a NULL in any of them creates no entity for that row (`.new(src.to_schema())` instead identifies the entity by its source row). Declare `identify_by` on a concept loaded with explicit keywords; for a source with no key, identify the entity by its row (`identify_by={"row": src}`, then `.new(row=src, ...)`). Leaving out an identity keyword raises `[Missing identity]`; a NULL identity value creates no entity for that row.

A `.new()` can also be a keyword value, creating the referenced entity from the same row (`segment=Segment.new(name=src.SEGMENT)`) when the row establishes it; several tables can create the same entity this way. Pass `X.lookup(...)` instead to link only to entities established elsewhere in the model (a contract to a customer from the customers table), so that an unknown ID creates no entity. Two keyword cases need a different form:

- **Boolean columns into unary flags:** filter on `== True` in a separate statement ([Boolean Columns](#boolean-columns-from-source-data)).
- **`.new()` nested two levels deep:** a `.new()` inside a keyword of a nested `.new()` is created only on rows where that nested entity is. A business unit named on rows with no segment is lost below. Nest one level at most: create deeper entities at the top of the `define()` with `:=` and pass the variable.

```python
# LOSES business units that appear only on rows without a segment
model.define(Line.new(id=src.ID, segment=Segment.new(
    name=src.SEGMENT, business_unit=BusinessUnit.new(name=src.PARENT_SEGMENT))))

# KEEPS them: the business unit is created at the top of the define()
model.define(
    business_unit := BusinessUnit.new(name=src.PARENT_SEGMENT),
    Line.new(id=src.ID, segment=Segment.new(name=src.SEGMENT, business_unit=business_unit)),
)
```

---

### Multiarity Property Loading

Load multiarity properties (e.g., nutrient content per food) by iterating over the arity dimension. Here `nutrient_csv` is a pandas DataFrame of nutrient names and `food_data` has a `name` column plus one column per nutrient:

```python
for nu in nutrient_csv.name:
    model.define(Food.lookup(name=food_data.name).contains(Nutrient, getattr(food_data, nu))).where(Nutrient.name == nu)
```

---

### Common Data Loading Mistakes

These produce **silent failures** — no error is raised, but data is missing or queries return empty.

**A NULL in an identity column creates no entity for the row.** For a concept without `identify_by`, every `.new()` keyword is an identity column, so one NaN in any of them drops the row:

```python
d = model.data(read_csv("business.csv"))

# BROKEN: no identify_by, so a NaN in VALUE_TIER drops that business
Business = model.Concept("Business")
Business.id = model.Property(f"{Business} has {Integer:id}")
Business.name = model.Property(f"{Business} has {String:name}")
Business.value_tier = model.Property(f"{Business} has {String:value_tier}")
model.define(Business.new(id=d.ID, name=d.NAME, value_tier=d.VALUE_TIER))

# CORRECT: with identify_by, a NaN in VALUE_TIER leaves just that property unset
Business = model.Concept("Business", identify_by={"id": Integer})
Business.name = model.Property(f"{Business} has {String:name}")
Business.value_tier = model.Property(f"{Business} has {String:value_tier}")
model.define(Business.new(id=d.ID, name=d.NAME, value_tier=d.VALUE_TIER))
```

**`to_schema()` clobbers previously set properties (known bug).** A second `to_schema()` load of the same concept overwrites relationships and properties from the first `model.define()`. Work around by loading all properties in a single `.new()` call:

```python
# BROKEN — second define clobbers site from first
model.define(Business.new(id=d["ID"], site=Site.lookup(id=d["SITE_ID"])))
model.define(Business.new(model.data(subset[["id","score"]]).to_schema()))

# CORRECT — load all properties per batch in one .new()
model.define(
    Business.new(id=d["ID"], site=Site.lookup(id=d["SITE_ID"]), name=d["NAME"], score=d["SCORE"])
)
```

**NULL foreign keys skip relationship creation.** Rows with NULL FK columns won't create a relationship (expected behavior). In network models, this can cause unexpected gaps if NULLs aren't anticipated. Check counts before loading:

```python
print(df["SITE_ID"].isna().sum(), "rows with NULL SITE_ID")
# Filter if needed: df = df.dropna(subset=["SITE_ID"])
```

---

### Programmatic Entity Creation

Create entities from ranges, inline values, or derived data:

```python
model.define(Queen.new(row=std.common.range(n)))           # Range-based
model.define(Factory.new(name="steel_factory"))             # Inline
model.define(Node.new(v=Edge.i))                            # Derived from existing data
```

### Creating entities from a pandas DataFrame

To create entities from a DataFrame you computed in Python (e.g., a cross-product for a decision concept), pipe through `model.data()`:

```python
import pandas as pd

combos = pd.DataFrame([...])
data = model.data(combos)
model.define(MyConcept.new(data.to_schema()))
```

Passing Series as kwargs directly (`MyConcept.new(a=df["a"], b=df["b"])`) raises `NotImplementedError: Literal type not implemented for value type: pandas.core.series.Series`.
