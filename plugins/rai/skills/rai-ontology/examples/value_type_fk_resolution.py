"""Customers place orders, and a product costs the sum of the supply items that compose it."""

from relationalai.semantics import Float, Integer, Model, String, sum

model = Model("value_type_fk_resolution")

CustomerValueSegment = model.Concept("CustomerValueSegment", identify_by={"name": String})
model.define(CustomerValueSegment.new(name="VIP"), CustomerValueSegment.new(name="High"))

CustomerId = model.Concept("CustomerId", extends=[String])
Customer = model.Concept("Customer", identify_by={"id": CustomerId})
Customer.name = model.Property(f"{Customer} has {String:name}")
Customer.lifetime_spend = model.Property(f"{Customer} has {Float:lifetime_spend}")
Customer.value_segment = model.Property(f"{Customer} has value segment {CustomerValueSegment:value_segment}")
model.where(Customer.lifetime_spend >= 300).define(
    Customer.value_segment(CustomerValueSegment.lookup(name="VIP"))
)
model.where(
    Customer.lifetime_spend >= 150,
    Customer.lifetime_spend < 300,
).define(Customer.value_segment(CustomerValueSegment.lookup(name="High")))

OrderId = model.Concept("OrderId", extends=[String])
Order = model.Concept("Order", identify_by={"id": OrderId})
Order.total = model.Property(f"{Order} has {Float:total}")
Order.ordered_by = model.Property(f"{Order} ordered by {Customer:ordered_by}")
Customer.placed_order = Order.ordered_by.alt(f"{Customer:ordered_by} placed order {Order}")
Order.is_drink_order = model.Relationship(f"{Order} is drink order")

ProductId = model.Concept("ProductId", extends=[String])
Product = model.Concept("Product", identify_by={"id": ProductId})

SupplyItemId = model.Concept("SupplyItemId", extends=[String])
SupplyItem = model.Concept("SupplyItem", identify_by={"id": SupplyItemId})
SupplyItem.cost = model.Property(f"{SupplyItem} has {Float:cost}")
SupplyItem.composes_product = model.Property(f"{SupplyItem} composes {Product:composes_product}")

Product.cost = model.Property(f"{Product} has {Float:cost}")
model.where(SupplyItem.composes_product(Product)).define(
    Product.cost(sum(SupplyItem.cost).per(Product))
)

# --- Customers ---
customer_source = model.data([
    {"CUSTOMER_ID": "C1", "CUSTOMER_NAME": "Alice", "LIFETIME_SPEND": 350.0},
    {"CUSTOMER_ID": "C2", "CUSTOMER_NAME": "Bob", "LIFETIME_SPEND": 200.0},
])
model.define(Customer.new(
    id=customer_source.CUSTOMER_ID,
    name=customer_source.CUSTOMER_NAME,
    lifetime_spend=customer_source.LIFETIME_SPEND,
))

# --- Orders ---
order_source = model.data([
    {"ORDER_ID": "O1", "CUSTOMER_ID": "C1", "ORDER_TOTAL": 42.0, "IS_DRINK_ORDER": True},
    {"ORDER_ID": "O2", "CUSTOMER_ID": "C2", "ORDER_TOTAL": 95.0, "IS_DRINK_ORDER": False},
    {"ORDER_ID": "O3", "CUSTOMER_ID": "C1", "ORDER_TOTAL": 18.5, "IS_DRINK_ORDER": True},
])
model.define(Order.new(
    id=order_source.ORDER_ID,
    total=order_source.ORDER_TOTAL,
    ordered_by=Customer.lookup(id=order_source.CUSTOMER_ID),
))
model.where(order_source.IS_DRINK_ORDER == True).define(
    Order.lookup(id=order_source.ORDER_ID).is_drink_order()
)

# --- Supply items ---
supply_source = model.data([
    {"ITEM_ID": "SI1", "PRODUCT_ID": "P1", "ITEM_COST": 3.50},
    {"ITEM_ID": "SI2", "PRODUCT_ID": "P1", "ITEM_COST": 1.25},
    {"ITEM_ID": "SI3", "PRODUCT_ID": "P2", "ITEM_COST": 7.00},
])
model.define(SupplyItem.new(
    id=supply_source.ITEM_ID,
    cost=supply_source.ITEM_COST,
    composes_product=Product.new(id=supply_source.PRODUCT_ID),
))
