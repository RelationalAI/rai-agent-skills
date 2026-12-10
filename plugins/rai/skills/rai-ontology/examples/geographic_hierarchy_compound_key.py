"""Orders contain line items for parts sold by suppliers across trading regions."""

from datetime import date

from relationalai.semantics import Date, Float, Integer, Model, String

model = Model("TPC-H")

RegionId = model.Concept("RegionId", extends=[Integer])
Region = model.Concept("Region", identify_by={"id": RegionId})
Region.name = model.Property(f"{Region} has {String:name}")

NationId = model.Concept("NationId", extends=[Integer])
Nation = model.Concept("Nation", identify_by={"id": NationId})
Nation.name = model.Property(f"{Nation} has {String:name}")
Nation.region = model.Property(f"{Nation} is within {Region:region}")

PartId = model.Concept("PartId", extends=[Integer])
Part = model.Concept("Part", identify_by={"id": PartId})

SupplierId = model.Concept("SupplierId", extends=[Integer])
Supplier = model.Concept("Supplier", identify_by={"id": SupplierId})

OrderId = model.Concept("OrderId", extends=[Integer])
Order = model.Concept("Order", identify_by={"id": OrderId})

PartSupply = model.Concept("PartSupply", identify_by={"part": Part, "supplier": Supplier})
PartSupply.available_quantity = model.Property(f"{PartSupply} has {Integer:available_quantity}")
PartSupply.cost = model.Property(f"{PartSupply} has {Float:cost}")

LineItem = model.Concept("LineItem", identify_by={"order": Order, "line_number": Integer})
LineItem.part = model.Property(f"{LineItem} contains {Part:part}")
LineItem.supplier = model.Property(f"{LineItem} supplied by {Supplier:supplier}")
LineItem.quantity = model.Property(f"{LineItem} has {Float:quantity}")
LineItem.extended_price = model.Property(f"{LineItem} has {Float:extended_price}")
LineItem.discount = model.Property(f"{LineItem} has {Float:discount}")
LineItem.commit_date = model.Property(f"{LineItem} has {Date:commit_date}")
LineItem.receipt_date = model.Property(f"{LineItem} has {Date:receipt_date}")
LineItem.revenue = model.Property(f"{LineItem} has {Float:revenue}")
model.define(LineItem.revenue(LineItem.extended_price * (1 - LineItem.discount)))
LineItem.delivered_late = model.Relationship(f"{LineItem} was delivered late")
model.where(LineItem.commit_date < LineItem.receipt_date).define(LineItem.delivered_late())

# --- Regions ---
region_src = model.data([
    {"R_REGIONKEY": 0, "R_NAME": "AFRICA"},
    {"R_REGIONKEY": 1, "R_NAME": "AMERICA"},
])
model.define(Region.new(id=region_src.R_REGIONKEY, name=region_src.R_NAME))

# --- Nations ---
nation_src = model.data([
    {"N_NATIONKEY": 0, "N_NAME": "ALGERIA", "N_REGIONKEY": 0},
    {"N_NATIONKEY": 1, "N_NAME": "ARGENTINA", "N_REGIONKEY": 1},
])
model.define(Nation.new(
    id=nation_src.N_NATIONKEY,
    name=nation_src.N_NAME,
    region=Region.lookup(id=nation_src.N_REGIONKEY),
))

# --- Part supply ---
part_supply_src = model.data([
    {"PS_PARTKEY": 1, "PS_SUPPKEY": 10, "PS_AVAILQTY": 500, "PS_SUPPLYCOST": 12.50},
    {"PS_PARTKEY": 2, "PS_SUPPKEY": 10, "PS_AVAILQTY": 200, "PS_SUPPLYCOST": 8.75},
])
model.define(PartSupply.new(
    part=Part.new(id=part_supply_src.PS_PARTKEY),
    supplier=Supplier.new(id=part_supply_src.PS_SUPPKEY),
    available_quantity=part_supply_src.PS_AVAILQTY,
    cost=part_supply_src.PS_SUPPLYCOST,
))

# --- Line items ---
line_item_src = model.data([
    {"L_ORDERKEY": 1, "L_LINENUMBER": 1, "L_PARTKEY": 1, "L_SUPPKEY": 10,
     "L_QUANTITY": 17.0, "L_EXTENDEDPRICE": 212.50, "L_DISCOUNT": 0.04,
     "L_COMMITDATE": date(1996, 3, 13), "L_RECEIPTDATE": date(1996, 3, 22)},
    {"L_ORDERKEY": 1, "L_LINENUMBER": 2, "L_PARTKEY": 2, "L_SUPPKEY": 10,
     "L_QUANTITY": 36.0, "L_EXTENDEDPRICE": 315.00, "L_DISCOUNT": 0.09,
     "L_COMMITDATE": date(1996, 4, 12), "L_RECEIPTDATE": date(1996, 4, 1)},
])
model.define(LineItem.new(
    order=Order.new(id=line_item_src.L_ORDERKEY),
    line_number=line_item_src.L_LINENUMBER,
    part=Part.new(id=line_item_src.L_PARTKEY),
    supplier=Supplier.new(id=line_item_src.L_SUPPKEY),
    quantity=line_item_src.L_QUANTITY,
    extended_price=line_item_src.L_EXTENDEDPRICE,
    discount=line_item_src.L_DISCOUNT,
    commit_date=line_item_src.L_COMMITDATE,
    receipt_date=line_item_src.L_RECEIPTDATE,
))
