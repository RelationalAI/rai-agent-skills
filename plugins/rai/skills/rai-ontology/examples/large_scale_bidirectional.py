"""Network operations connect customers, contracts and facilities with transactions and incidents."""

from relationalai.semantics import Date, DateTime, Float, Integer, Model, String

model = Model("Multi-Entity Network")

Location = model.Concept("Location", identify_by={"postal_code": Integer})
Location.region = model.Property(f"{Location} has {String:region}")
Location.flood_risk_index = model.Property(f"{Location} has {Float:flood_risk_index}")
Location.population_density = model.Property(f"{Location} has {Integer:population_density}")

Part = model.Concept("Part", identify_by={"id": String})
Part.name = model.Property(f"{Part} has {String:name}")
Part.quantity_on_hand = model.Property(f"{Part} has {Integer:quantity_on_hand}")
Part.unit_cost = model.Property(f"{Part} has {Float:unit_cost}")
Part.stock_status = model.Property(f"{Part} has {String:stock_status}")
Part.is_critical_shortage = model.Relationship(f"{Part} is critical shortage")
model.define(Part.is_critical_shortage()).where(Part.stock_status == "CRITICAL_SHORTAGE")

Customer = model.Concept("Customer", identify_by={"id": String})
Customer.segment = model.Property(f"{Customer} has {String:segment}")
Customer.lifetime_value = model.Property(f"{Customer} has {Float:lifetime_value}")
Customer.churn_risk_score = model.Property(f"{Customer} has {Float:churn_risk_score}")
Customer.located_in = model.Property(f"{Customer} located in {Location:located_in}")
Location.has_customer = Customer.located_in.alt(f"{Location:located_in} has customer {Customer}")

Contract = model.Concept("Contract", identify_by={"id": String})
Contract.monthly_rate = model.Property(f"{Contract} has {Float:monthly_rate}")
Contract.for_customer = model.Property(f"{Contract} for customer {Customer:for_customer}")
Contract.is_auto_renew = model.Relationship(f"{Contract} is auto renew")

Facility = model.Concept("Facility", identify_by={"id": String})
Facility.capacity_gbps = model.Property(f"{Facility} has {Integer:capacity_gbps}")
Facility.located_in = model.Property(f"{Facility} located in {Location:located_in}")

Transaction = model.Concept("Transaction", identify_by={"id": String})
Transaction.duration_seconds = model.Property(f"{Transaction} has {Integer:duration_seconds}")
Transaction.source = model.Property(f"{Transaction} has source {Customer:source}")
Customer.sent_transaction = Transaction.source.alt(f"{Customer:source} sent transaction {Transaction}")
Transaction.target = model.Property(f"{Transaction} has target {Customer:target}")
Customer.received_transaction = Transaction.target.alt(f"{Customer:target} received transaction {Transaction}")
Transaction.routed_through = model.Property(f"{Transaction} routed through {Facility:routed_through}")
Transaction.is_failed = model.Relationship(f"{Transaction} is failed")

Incident = model.Concept("Incident", identify_by={"id": String})
Incident.severity = model.Property(f"{Incident} has {String:severity}")
Incident.is_outage = model.Relationship(f"{Incident} is outage")

# --- Locations ---
regional_risk = model.Table("OPS_DB.RAW.REGIONAL_RISK")
model.define(Location.new(
    postal_code=regional_risk.POSTAL_CODE,
    region=regional_risk.REGION,
    flood_risk_index=regional_risk.FLOOD_RISK_INDEX,
    population_density=regional_risk.POPULATION_DENSITY,
))

# --- Parts ---
parts_inventory = model.Table("OPS_DB.RAW.PARTS_INVENTORY")
model.define(Part.new(
    id=parts_inventory.PART_ID,
    name=parts_inventory.PART_NAME,
    quantity_on_hand=parts_inventory.QUANTITY_ON_HAND,
    unit_cost=parts_inventory.UNIT_COST_USD,
    stock_status=parts_inventory.STOCK_STATUS,
))

# --- Customers ---
customers = model.Table("OPS_DB.RAW.CUSTOMERS")
model.define(Customer.new(
    id=customers.CUST_ID,
    segment=customers.SEGMENT,
    lifetime_value=customers.LIFETIME_VALUE_USD,
    churn_risk_score=customers.CHURN_RISK_SCORE,
    located_in=Location.new(postal_code=customers.POSTAL_CODE),
))

# --- Contracts ---
plans_contracts = model.Table("OPS_DB.RAW.PLANS_CONTRACTS")
model.define(Contract.new(
    id=plans_contracts.CONTRACT_ID,
    monthly_rate=plans_contracts.MONTHLY_RATE,
    for_customer=Customer.lookup(id=plans_contracts.CUST_ID),
))
# The contract feed records renewal as text.
model.where(plans_contracts.AUTO_RENEW == "True").define(
    Contract.lookup(id=plans_contracts.CONTRACT_ID).is_auto_renew()
)

# --- Facilities ---
facilities = model.Table("OPS_DB.RAW.FACILITIES")
model.define(Facility.new(
    id=facilities.FACILITY_ID,
    capacity_gbps=facilities.CAPACITY_GBPS,
    located_in=Location.new(postal_code=facilities.POSTAL_CODE),
))

# --- Transactions ---
transactions = model.Table("OPS_DB.RAW.TRANSACTIONS")
model.define(Transaction.new(
    id=transactions.TXN_ID,
    duration_seconds=transactions.DURATION_SECONDS,
    source=Customer.lookup(id=transactions.SOURCE_CUST_ID),
    target=Customer.lookup(id=transactions.TARGET_CUST_ID),
    routed_through=Facility.lookup(id=transactions.FACILITY_ID),
))
model.where(transactions.STATUS == "FAILED").define(
    Transaction.lookup(id=transactions.TXN_ID).is_failed()
)

# --- Incidents ---
incidents = model.Table("OPS_DB.RAW.INCIDENTS")
model.define(Incident.new(
    id=incidents.EVENT_ID,
    severity=incidents.SEVERITY,
))
model.where(incidents.EVENT_TYPE == "OUTAGE").define(
    Incident.lookup(id=incidents.EVENT_ID).is_outage()
)
