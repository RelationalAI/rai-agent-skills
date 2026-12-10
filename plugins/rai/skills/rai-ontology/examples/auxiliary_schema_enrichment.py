"""Warehouse inventory records stock levels and holding costs for each product."""

from relationalai.semantics import Model, Date, Float, Integer, String

model = Model("Enrichment Mapping Example")

Warehouse = model.Concept("Warehouse", identify_by={"id": String})
Warehouse.name = model.Property(f"{Warehouse} has {String:name}")

Product = model.Concept("Product", identify_by={"id": String})
Product.name = model.Property(f"{Product} has {String:name}")

Inventory = model.Concept("Inventory", identify_by={"warehouse_id": String, "product_id": String})
Inventory.warehouse = model.Property(f"{Inventory} at {Warehouse:warehouse}")
Inventory.product = model.Property(f"{Inventory} of {Product:product}")
Inventory.quantity_on_hand = model.Property(f"{Inventory} has {Integer:quantity_on_hand}")
Inventory.reorder_point = model.Property(f"{Inventory} has {Integer:reorder_point}")
Inventory.holding_cost = model.Property(f"{Inventory} has {Float:holding_cost}")

# --- Warehouses ---
core_wh = model.Table("MYDB.CORE.WAREHOUSE")
model.define(Warehouse.new(id=core_wh.id, name=core_wh.name))

# --- Products ---
core_prod = model.Table("MYDB.CORE.PRODUCT")
model.define(Product.new(id=core_prod.id, name=core_prod.name))

# --- Inventory ---
enrich_inv = model.Table("MYDB.ENRICHMENT.INVENTORY")
model.define(Inventory.new(
    warehouse_id=enrich_inv.warehouse_id,
    product_id=enrich_inv.product_id,
    warehouse=Warehouse.lookup(id=enrich_inv.warehouse_id),
    product=Product.lookup(id=enrich_inv.product_id),
    quantity_on_hand=enrich_inv.quantity_on_hand,
    reorder_point=enrich_inv.reorder_point,
    holding_cost=enrich_inv.holding_cost,
))
