# Starter Ontology Examples

Each example starts with the domain vocabulary and groups the data-loading rules by concept. The examples cover foreign keys, compound identities, derived facts and portable source paths. See [Step 6 of the skill](../SKILL.md) for file organization and the [worked models](../examples/) for more patterns.

## Example 1: Snowflake tables with FK chains + junction concept

In this TPC-H model, orders belong to customers, customers to nations and nations to regions. A part and a supplier together identify a supply record with its own cost and available quantity.

**Source:** `SNOWFLAKE_SAMPLE_DATA.TPCH_SF1` (available on every Snowflake account)

```python
from relationalai.semantics import Model, Date, Float, Integer, String

model = Model("TPC-H Supply Chain")

Region = model.Concept("Region", identify_by={"id": Integer})
Region.name = model.Property(f"{Region} has {String:name}")

Nation = model.Concept("Nation", identify_by={"id": Integer})
Nation.name = model.Property(f"{Nation} has {String:name}")
Nation.region = model.Property(f"{Nation} is within {Region:region}")

Customer = model.Concept("Customer", identify_by={"id": Integer})
Customer.name = model.Property(f"{Customer} has {String:name}")
Customer.account_balance = model.Property(f"{Customer} has {Float:account_balance}")
Customer.nation = model.Property(f"{Customer} is in {Nation:nation}")

Order = model.Concept("Order", identify_by={"id": Integer})
Order.total_price = model.Property(f"{Order} has {Float:total_price}")
Order.order_date = model.Property(f"{Order} has {Date:order_date}")
Order.customer = model.Property(f"{Order} is placed by {Customer:customer}")

PartSupply = model.Concept("PartSupply", identify_by={"part_id": Integer, "supplier_id": Integer})
PartSupply.available_quantity = model.Property(f"{PartSupply} has {Integer:available_quantity}")
PartSupply.cost = model.Property(f"{PartSupply} has {Float:cost}")

# --- Regions ---
region = model.Table("SNOWFLAKE_SAMPLE_DATA.TPCH_SF1.REGION")
model.define(Region.new(id=region.R_REGIONKEY, name=region.R_NAME))

# --- Nations ---
nation = model.Table("SNOWFLAKE_SAMPLE_DATA.TPCH_SF1.NATION")
model.define(Nation.new(
    id=nation.N_NATIONKEY,
    name=nation.N_NAME,
    region=Region.lookup(id=nation.N_REGIONKEY),
))

# --- Customers ---
customer = model.Table("SNOWFLAKE_SAMPLE_DATA.TPCH_SF1.CUSTOMER")
model.define(Customer.new(
    id=customer.C_CUSTKEY,
    name=customer.C_NAME,
    account_balance=customer.C_ACCTBAL,
    nation=Nation.lookup(id=customer.C_NATIONKEY),
))

# --- Orders ---
orders = model.Table("SNOWFLAKE_SAMPLE_DATA.TPCH_SF1.ORDERS")
model.define(Order.new(
    id=orders.O_ORDERKEY,
    total_price=orders.O_TOTALPRICE,
    order_date=orders.O_ORDERDATE,
    customer=Customer.lookup(id=orders.O_CUSTKEY),
))

# --- Part supply ---
partsupp = model.Table("SNOWFLAKE_SAMPLE_DATA.TPCH_SF1.PARTSUPP")
model.define(PartSupply.new(
    part_id=partsupp.PS_PARTKEY,
    supplier_id=partsupp.PS_SUPPKEY,
    available_quantity=partsupp.PS_AVAILQTY,
    cost=partsupp.PS_SUPPLYCOST,
))
```

**Patterns demonstrated:**

- Functional properties for order totals, customer names and the links from orders to regions through customers and nations
- `lookup()` for FK binding (maps FK column to referenced entity's identity)
- One `.new()` per source row, binding every mapped scalar and FK column inline, nullable ones included (each concept declares `identify_by`)
- Compound identity for junction table (PartSupply)
- Domain names such as `Order` for the records in `ORDERS`

---

## Example 2: Derived concepts from column values + bridge entity

Deriving new concepts from distinct column values (no dedicated source table), and creating a bridge entity that pairs two concepts through a third. Illustrated with piecewise-linear return curves: Channel and Country are created from allocation columns, each Segment belongs to a curve (PWL), and AllocationSegment pairs each allocation with the segments of its curve.

**Source:** `OPS_DB.PUBLIC`

```python
from relationalai.semantics import Float, Integer, Model, String

model = Model("Allocation Curves")

# Each segment of a piecewise-linear return curve covers a span of spending at one marginal return.
PWL = model.Concept("PWL", identify_by={"pwl_id": String})

Segment = model.Concept("Segment", identify_by={"pwl": PWL, "number": Integer})
Segment.length = model.Property(f"{Segment} has {Float:length}")
Segment.marginal_return = model.Property(f"{Segment} has {Float:marginal_return}")

Channel = model.Concept("Channel", identify_by={"name": String})
Country = model.Concept("Country", identify_by={"name": String})

Allocation = model.Concept("Allocation", identify_by={"aid": String})
Allocation.min_budget = model.Property(f"{Allocation} has {Float:min_budget}")
Allocation.max_budget = model.Property(f"{Allocation} has {Float:max_budget}")
Allocation.channel = model.Property(f"{Allocation} runs on {Channel:channel}")
Allocation.country = model.Property(f"{Allocation} is in {Country:country}")
Allocation.pwl = model.Property(f"{Allocation} earns returns along {PWL:pwl}")

AllocationSegment = model.Concept("AllocationSegment", identify_by={"allocation": Allocation, "segment": Segment})
Allocation.segments = AllocationSegment.allocation.alt(f"{Allocation:allocation} has segment {AllocationSegment}")
model.define(AllocationSegment.new(allocation=Allocation, segment=Segment)).where(Allocation.pwl == Segment.pwl)

# --- Return curves ---
segments = model.Table("OPS_DB.PUBLIC.ALLOCATION_PWL_SEGMENTS")
model.define(Segment.new(
    pwl=PWL.new(pwl_id=segments.pwl_id),
    number=segments.segment,
    length=segments.segment_length,
    marginal_return=segments.marginal_return,
))

# --- Allocations ---
allocations = model.Table("OPS_DB.PUBLIC.ALLOCATIONS")
model.define(Allocation.new(
    aid=allocations.allocation_id,
    min_budget=allocations.min_budget,
    max_budget=allocations.max_budget,
    channel=Channel.new(name=allocations.channel),
    country=Country.new(name=allocations.country),
    pwl=PWL.lookup(pwl_id=allocations.pwl_id),
))
```

**Patterns demonstrated:**

- Derived concepts from column values (not their own table), created inline: `channel=Channel.new(name=...)`
- A concept identified by another concept plus a number (`Segment` by its curve and number), created with its curve in one `.new()`
- One `.new()` per source row: scalar columns and concept links as keywords; `lookup()` to link to entities established elsewhere (`pwl=PWL.lookup(...)`)
- Bridge entity joining two concepts through a third, matched on concepts rather than source columns (`Allocation.pwl == Segment.pwl`)
- `.alt()` for the inverse, so it needs no loading statement

---

## Example 3: CSV loading + cross-product decision concepts

For each planning period, a technician can service machines of the types they are qualified to maintain. Availability determines capacity in hours. The inputs are pandas DataFrames named `machines_df`, `technicians_df`, `qualifications_df` and `availability_df`, read from the corresponding CSV files.

**Source:** Local CSV files

```python
from relationalai.semantics import Float, Integer, Model, String

model = Model("Machine Maintenance")

# Qualifications list machine types by code. The machine catalog also names each type.
MachineType = model.Concept("MachineType", identify_by={"code": String})
MachineType.description = model.Property(f"{MachineType} has {String:description}")

Location = model.Concept("Location", identify_by={"name": String})

Machine = model.Concept("Machine", identify_by={"machine_id": String})
Machine.machine_type = model.Property(f"{Machine} has type {MachineType:machine_type}")
Machine.facility = model.Property(f"{Machine} at {String:facility}")
Machine.location = model.Property(f"{Machine} in {Location:location}")
Machine.failure_probability = model.Property(f"{Machine} has failure probability {Float:failure_probability}")
Machine.maintenance_duration_hours = model.Property(f"{Machine} requires {Integer:maintenance_duration_hours} hours")

Technician = model.Concept("Technician", identify_by={"technician_id": String})
Technician.base_location = model.Property(f"{Technician} based in {Location:base_location}")
Technician.hourly_rate = model.Property(f"{Technician} has hourly rate {Float:hourly_rate}")
Technician.max_weekly_hours = model.Property(f"{Technician} has max weekly hours {Integer:max_weekly_hours}")

Qualification = model.Concept("Qualification", identify_by={"technician": Technician, "machine_type": MachineType})

Period = model.Concept("Period", identify_by={"pid": Integer})

TechnicianPeriod = model.Concept("TechnicianPeriod", identify_by={"technician": Technician, "period": Period})
TechnicianPeriod.availability = model.Property(f"{TechnicianPeriod} has availability {Float:availability}")
TechnicianPeriod.capacity_hours = model.Property(f"{TechnicianPeriod} has available hours {Float:capacity_hours}")
model.define(TechnicianPeriod.capacity_hours(TechnicianPeriod.availability * TechnicianPeriod.technician.max_weekly_hours))

TechnicianMachinePeriod = model.Concept("TechnicianMachinePeriod", identify_by={"technician": Technician, "machine": Machine, "period": Period})
TechnicianMachinePeriod.same_location = model.Property(f"{TechnicianMachinePeriod} same location flag {Integer:same_location}")
model.define(TechnicianMachinePeriod.new(technician=Technician, machine=Machine, period=Period)).where(
    Qualification.technician(Technician),
    Qualification.machine_type(Machine.machine_type),
)
model.where(
    TechnicianMachinePeriod.technician.base_location == TechnicianMachinePeriod.machine.location,
).define(TechnicianMachinePeriod.same_location(1))
model.where(
    TechnicianMachinePeriod.technician.base_location != TechnicianMachinePeriod.machine.location,
).define(TechnicianMachinePeriod.same_location(0))

# --- Machines ---
machines_data = model.data(machines_df)
model.define(Machine.new(
    machines_data.to_schema(exclude=["machine_type", "machine_type_desc", "location"]),
    machine_type=MachineType.new(code=machines_data["machine_type"], description=machines_data["machine_type_desc"]),
    location=Location.new(name=machines_data["location"]),
))

# --- Technicians ---
technicians_data = model.data(technicians_df)
model.define(Technician.new(
    technicians_data.to_schema(exclude=["base_location"]),
    base_location=Location.new(name=technicians_data["base_location"]),
))

# --- Qualifications ---
qual_data = model.data(qualifications_df)
model.define(Qualification.new(
    technician=Technician.lookup(technician_id=qual_data["technician_id"]),
    machine_type=MachineType.new(code=qual_data["machine_type"]),
))

# --- Planning periods ---
model.define(Period.new(pid=model.data([{"pid": t} for t in range(1, 5)])["pid"]))

# --- Technician availability ---
avail_data = model.data(availability_df)
model.define(TechnicianPeriod.new(
    technician=Technician.lookup(technician_id=avail_data["technician_id"]),
    period=Period.lookup(pid=avail_data["period"]),
    availability=avail_data["available"],
))
```

**Patterns demonstrated:**

- Loading DataFrames with `model.data(df)` and matching column names with `to_schema()`
- Enumeration concepts created inline from each row that names a value: MachineType from a machine's code + description pair or a qualification's code, Location from machines and technicians
- Generated concepts (Period) with no source table
- Compound identity for junction concepts (Qualification)
- Cross-product decision concepts (TechnicianMachinePeriod)
- **Constrained** cross-product (`.where()` restricts to qualified pairs — avoids full cartesian)
- Derived properties computed from joined data (capacity_hours, same_location)

---

## Example 4: Many concepts + self-referential hierarchy

Scaling to many concepts with a self-referential relationship (entity → entity of the same type). Shows individual `Property` declarations per scalar, `Relationship` for multi-valued concept-to-concept links, and identity fields limited to true natural keys. Illustrated with a supply chain where SKUs point to SKUs via a bill-of-materials pattern. The example loads each entity's ID and each bill's input and output SKUs; its other properties are declared but not loaded.

**Source:** `SUPPLY_CHAIN.PUBLIC`

```python
from relationalai.semantics import Model, Date, Float, Integer, String

model = Model("Supply Chain Network")

StockKeepingUnit = model.Concept("StockKeepingUnit", identify_by={"id": String})
StockKeepingUnit.name = model.Property(f"{StockKeepingUnit} has {String:name}")
StockKeepingUnit.sku_type = model.Property(f"{StockKeepingUnit} has {String:sku_type}")
StockKeepingUnit.category = model.Property(f"{StockKeepingUnit} has {String:category}")
StockKeepingUnit.unit_cost = model.Property(f"{StockKeepingUnit} has {Float:unit_cost}")
StockKeepingUnit.lead_time_days = model.Property(f"{StockKeepingUnit} has {Integer:lead_time_days}")
StockKeepingUnit.unit_of_measure = model.Property(f"{StockKeepingUnit} has {String:unit_of_measure}")
StockKeepingUnit.unit_price = model.Property(f"{StockKeepingUnit} has {Float:unit_price}")

Site = model.Concept("Site", identify_by={"id": String})
Site.name = model.Property(f"{Site} has {String:name}")
Site.site_type = model.Property(f"{Site} has {String:site_type}")
Site.city = model.Property(f"{Site} has {String:city}")
Site.region = model.Property(f"{Site} has {String:region}")
Site.country = model.Property(f"{Site} has {String:country}")
Site.produces_sku = model.Relationship(f"{Site} produces {StockKeepingUnit}")

Business = model.Concept("Business", identify_by={"id": String})
Business.name = model.Property(f"{Business} has {String:name}")
Business.contact_email = model.Property(f"{Business} has {String:contact_email}")
Business.business_type = model.Property(f"{Business} has {String:business_type}")
Business.value_tier = model.Property(f"{Business} has {String:value_tier}")
Business.reliability_score = model.Property(f"{Business} has {Float:reliability_score}")
Business.operates_site = model.Relationship(f"{Business} operates {Site}")

Operation = model.Concept("Operation", identify_by={"id": String})
Operation.operation_type = model.Property(f"{Operation} has {String:operation_type}")
Operation.transformation = model.Relationship(f"{Operation} transforms at {Site}")

Demand = model.Concept("Demand", identify_by={"id": String})
Demand.quantity = model.Property(f"{Demand} has {Integer:quantity}")
Demand.due_date = model.Property(f"{Demand} has {Date:due_date}")
Demand.priority = model.Property(f"{Demand} has {String:priority}")

BillOfMaterials = model.Concept("BillOfMaterials", identify_by={"id": String})
BillOfMaterials.input_quantity = model.Property(f"{BillOfMaterials} has {Integer:input_quantity}")
BillOfMaterials.output_sku = model.Property(f"{BillOfMaterials} outputs {StockKeepingUnit:output_sku}")
BillOfMaterials.input_sku = model.Property(f"{BillOfMaterials} inputs {StockKeepingUnit:input_sku}")
BillOfMaterials.at_site = model.Property(f"{BillOfMaterials} at {Site:at_site}")
StockKeepingUnit.bom_components = model.Relationship(f"{StockKeepingUnit} requires {StockKeepingUnit:component} for assembly")
model.define(BillOfMaterials.output_sku.bom_components(BillOfMaterials.input_sku))

Shipment = model.Concept("Shipment", identify_by={"id": String})
Shipment.quantity = model.Property(f"{Shipment} has {Integer:quantity}")
Shipment.status = model.Property(f"{Shipment} has {String:status}")

# --- Stock keeping units ---
sku = model.Table("SUPPLY_CHAIN.PUBLIC.SKU")
model.define(StockKeepingUnit.new(id=sku["ID"]))

# --- Sites ---
site = model.Table("SUPPLY_CHAIN.PUBLIC.SITE")
model.define(Site.new(id=site["ID"]))

# --- Businesses ---
business = model.Table("SUPPLY_CHAIN.PUBLIC.BUSINESS")
model.define(Business.new(id=business["ID"]))

# --- Operations ---
operation = model.Table("SUPPLY_CHAIN.PUBLIC.OPERATION")
model.define(Operation.new(id=operation["ID"]))

# --- Demand ---
demand = model.Table("SUPPLY_CHAIN.PUBLIC.DEMAND")
model.define(Demand.new(id=demand["ID"]))

# --- Bills of materials ---
bill_of_materials = model.Table("SUPPLY_CHAIN.PUBLIC.BILL_OF_MATERIALS")
model.define(BillOfMaterials.new(
    id=bill_of_materials["ID"],
    output_sku=StockKeepingUnit.lookup(id=bill_of_materials["OUTPUT_SKU_ID"]),
    input_sku=StockKeepingUnit.lookup(id=bill_of_materials["INPUT_SKU_ID"]),
))

# --- Shipments ---
shipment = model.Table("SUPPLY_CHAIN.PUBLIC.SHIPMENT")
model.define(Shipment.new(id=shipment["ID"]))
```

**Patterns demonstrated:**

- Identity limited to true natural key (`{"id": String}`) — other attributes as Properties
- Individual `Property` for each scalar attribute (not bundled)
- `Relationship` for multi-valued concept-to-concept links; `Property` for a bill's single output SKU, input SKU and site
- Self-referential relationship (SKU → SKU for BOM assembly)
- Bracket syntax for column access (`site["ID"]`)
- Categorical columns (`Shipment.status`, `Demand.priority`, `StockKeepingUnit.category`) kept as `String` here: each sits on one table and is display-only in this build. Make one an enumeration concept once it is shared across tables, grouped or filtered on, or has attributes of its own (SKILL.md § Categorical values)

---

## Example 5: Large-scale model with bidirectional inverses, unary flags, and role-named relationships

Transactions connect customers in two roles, sender and recipient. The model also describes the facilities that route transactions, the customers' contracts, inventory shortages, incidents and revenue forecasts.

**Source:** `OPS_DB.RAW`

```python
from relationalai.semantics import Date, DateTime, Float, Integer, Model, String

model = Model("Multi-Entity Network")

Location = model.Concept("Location", identify_by={"postal_code": Integer})
Location.region = model.Property(f"{Location} has {String:region}")
Location.flood_risk_index = model.Property(f"{Location} has {Float:flood_risk_index}")
Location.population_density = model.Property(f"{Location} has {Integer:population_density}")

Part = model.Concept("Part", identify_by={"id": String})
Part.name = model.Property(f"{Part} has {String:name}")
Part.quantity_on_hand = model.Property(f"{Part} has {Integer:quantity_on_hand}")
Part.reorder_point = model.Property(f"{Part} has {Integer:reorder_point}")
Part.unit_cost = model.Property(f"{Part} has {Float:unit_cost}")
Part.stock_status = model.Property(f"{Part} has {String:stock_status}")
Part.is_critical_shortage = model.Relationship(f"{Part} is critical shortage")
model.define(Part.is_critical_shortage()).where(
    Part.stock_status == "CRITICAL_SHORTAGE",
)

Customer = model.Concept("Customer", identify_by={"id": String})
Customer.segment = model.Property(f"{Customer} has {String:segment}")
Customer.lifetime_value = model.Property(f"{Customer} has {Float:lifetime_value}")
Customer.churn_risk_score = model.Property(f"{Customer} has {Float:churn_risk_score}")
Customer.status = model.Property(f"{Customer} has {String:status}")
Customer.located_in = model.Property(f"{Customer} located in {Location:located_in}")
Location.has_customer = Customer.located_in.alt(f"{Location:located_in} has customer {Customer}")

Contract = model.Concept("Contract", identify_by={"id": String})
Contract.monthly_rate = model.Property(f"{Contract} has {Float:monthly_rate}")
Contract.term_months = model.Property(f"{Contract} has {Integer:term_months}")
Contract.for_customer = model.Property(f"{Contract} for customer {Customer:for_customer}")
Contract.is_auto_renew = model.Relationship(f"{Contract} is auto renew")

Facility = model.Concept("Facility", identify_by={"id": String})
Facility.capacity = model.Property(f"{Facility} has {Integer:capacity}")
Facility.located_in = model.Property(f"{Facility} located in {Location:located_in}")

Equipment = model.Concept("Equipment", identify_by={"id": String})
Equipment.equipment_type = model.Property(f"{Equipment} has {String:equipment_type}")
Equipment.installed_at = model.Property(f"{Equipment} installed at {Facility:installed_at}")
Facility.has_equipment = Equipment.installed_at.alt(f"{Facility:installed_at} has equipment {Equipment}")
Equipment.has_outdated_firmware = model.Relationship(f"{Equipment} has outdated firmware")

Transaction = model.Concept("Transaction", identify_by={"id": String})
Transaction.duration_seconds = model.Property(f"{Transaction} has {Integer:duration_seconds}")
Transaction.quality_score = model.Property(f"{Transaction} has {Float:quality_score}")
Transaction.source = model.Property(f"{Transaction} has source {Customer:source}")
Customer.sent_transaction = Transaction.source.alt(f"{Customer:source} sent transaction {Transaction}")
Transaction.target = model.Property(f"{Transaction} has target {Customer:target}")
Customer.received_transaction = Transaction.target.alt(f"{Customer:target} received transaction {Transaction}")
Transaction.routed_through = model.Property(f"{Transaction} routed through {Facility:routed_through}")
Transaction.is_dropped = model.Relationship(f"{Transaction} is dropped")

Incident = model.Concept("Incident", identify_by={"id": String})
Incident.severity = model.Property(f"{Incident} has {String:severity}")
Incident.duration_minutes = model.Property(f"{Incident} has {Integer:duration_minutes}")
Incident.is_outage = model.Relationship(f"{Incident} is outage")

RevenueForecast = model.Concept("RevenueForecast", identify_by={"id": String})
RevenueForecast.forecast_revenue = model.Property(f"{RevenueForecast} has {Float:forecast_revenue}")
RevenueForecast.actual_revenue = model.Property(f"{RevenueForecast} has {Float:actual_revenue}")
RevenueForecast.is_on_target = model.Relationship(f"{RevenueForecast} is on target")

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
    reorder_point=parts_inventory.REORDER_POINT,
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
    status=customers.STATUS,
    located_in=Location.new(postal_code=customers.POSTAL_CODE),
))

# --- Contracts ---
plans_contracts = model.Table("OPS_DB.RAW.PLANS_CONTRACTS")
model.define(Contract.new(
    id=plans_contracts.CONTRACT_ID,
    monthly_rate=plans_contracts.MONTHLY_RATE_USD,
    term_months=plans_contracts.TERM_MONTHS,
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
    capacity=facilities.CAPACITY,
    located_in=Location.new(postal_code=facilities.POSTAL_CODE),
))

# --- Equipment ---
equipment = model.Table("OPS_DB.RAW.EQUIPMENT")
model.define(Equipment.new(
    id=equipment.EQUIPMENT_ID,
    equipment_type=equipment.EQUIPMENT_TYPE,
    installed_at=Facility.lookup(id=equipment.FACILITY_ID),
))
model.where(equipment.FIRMWARE_STATUS == "OUTDATED").define(
    Equipment.lookup(id=equipment.EQUIPMENT_ID).has_outdated_firmware()
)

# --- Transactions ---
transactions = model.Table("OPS_DB.RAW.TRANSACTIONS")
model.define(Transaction.new(
    id=transactions.TXN_ID,
    duration_seconds=transactions.DURATION_SECONDS,
    quality_score=transactions.QUALITY_SCORE,
    source=Customer.lookup(id=transactions.SOURCE_CUST_ID),
    target=Customer.lookup(id=transactions.TARGET_CUST_ID),
    routed_through=Facility.lookup(id=transactions.FACILITY_ID),
))
model.where(transactions.TXN_STATUS == "DROPPED").define(
    Transaction.lookup(id=transactions.TXN_ID).is_dropped()
)

# --- Incidents ---
incidents = model.Table("OPS_DB.RAW.INCIDENTS")
model.define(Incident.new(
    id=incidents.EVENT_ID,
    severity=incidents.SEVERITY,
    duration_minutes=incidents.DURATION_MINUTES,
))
model.where(incidents.EVENT_TYPE == "OUTAGE").define(
    Incident.lookup(id=incidents.EVENT_ID).is_outage()
)

# --- Revenue forecasts ---
revenue_forecast = model.Table("OPS_DB.RAW.REVENUE_FORECAST")
model.define(RevenueForecast.new(
    id=revenue_forecast.FORECAST_ID,
    forecast_revenue=revenue_forecast.FORECAST_REVENUE_USD,
    actual_revenue=revenue_forecast.ACTUAL_REVENUE_USD,
))
model.where(revenue_forecast.STATUS == "ON_TARGET").define(
    RevenueForecast.lookup(id=revenue_forecast.FORECAST_ID).is_on_target()
)
```

**Patterns demonstrated:**

- Large-scale model: 9 source tables loaded into 9 concepts
- One `.new()` per source row: scalar columns and functional FKs (`for_customer=Customer.lookup(...)`) as keywords; a location is created from every table that names its postal code
- A shortage flag defined by the part's stock status, and flags loaded from contract, transaction, incident, equipment and forecast records
- Text-valued stock and customer statuses
- Bidirectional relationships: each inverse is the forward property read backwards with `.alt()`, so it needs no loading statement of its own
- Role-named properties: a transaction's source and target are both customers, so each property is named for its role
- Standalone analytics entities (RevenueForecast) with no FK to other concepts

---

## Example 6: Multi-schema sources with cross-system entity linking

Modeling across multiple source schemas where the same business entity lives in different systems (e.g., a user identified by one ID in one system and a different user ID in another). Shows prefixed concept names to avoid collisions, individual `Property` per scalar, boolean flags as unary `Relationship`, and linking patterns that bridge identity systems. The example loads each entity's ID, each user's email and each work item's project; its other properties are declared but not loaded.

**Source:** `OPS_DB.SYSTEM_A`, `OPS_DB.SYSTEM_B`

```python
from relationalai.semantics import Model, Boolean, Date, DateTime, Float, Integer, String

model = Model("Cross-System Analytics")

# --- System B ---
SystemBUser = model.Concept("SystemBUser", identify_by={"id": String})
SystemBUser.email = model.Property(f"{SystemBUser} has {String:email}")

SystemBProject = model.Concept("SystemBProject", identify_by={"id": Integer})

SystemBIteration = model.Concept("SystemBIteration", identify_by={"id": Integer})
SystemBIteration.start_date = model.Property(f"{SystemBIteration} has {Integer:start_date}")
SystemBIteration.end_date = model.Property(f"{SystemBIteration} has {Integer:end_date}")
SystemBIteration.state = model.Property(f"{SystemBIteration} has {String:state}")

SystemBTask = model.Concept("SystemBTask", identify_by={"id": Integer})
SystemBTask.summary = model.Property(f"{SystemBTask} has {String:summary}")
SystemBTask.original_estimate = model.Property(f"{SystemBTask} has {Float:original_estimate}")
SystemBTask.remaining_estimate = model.Property(f"{SystemBTask} has {Float:remaining_estimate}")
SystemBTask.time_spent = model.Property(f"{SystemBTask} has {Float:time_spent}")
SystemBTask.assigned_to = model.Property(f"{SystemBTask} assigned to {SystemBUser:assigned_to}")
SystemBTask.in_iteration = model.Property(f"{SystemBTask} is in {SystemBIteration:in_iteration}")
SystemBTask.belongs_to_project = model.Property(f"{SystemBTask} belongs to {SystemBProject:belongs_to_project}")

# --- System A ---
SystemAActivity = model.Concept("SystemAActivity", identify_by={"sha": String})
SystemAActivity.message = model.Property(f"{SystemAActivity} has {String:message}")
SystemAActivity.timestamp = model.Property(f"{SystemAActivity} has {Integer:timestamp}")
SystemAActivity.author_name = model.Property(f"{SystemAActivity} has {String:author_name}")

SystemAProject = model.Concept("SystemAProject", identify_by={"id": Integer})
SystemAProject.name = model.Property(f"{SystemAProject} has {String:name}")
SystemAProject.full_name = model.Property(f"{SystemAProject} has {String:full_name}")
SystemAProject.description = model.Property(f"{SystemAProject} has {String:description}")
SystemAProject.primary_language = model.Property(f"{SystemAProject} has {String:primary_language}")
SystemAProject.fork_count = model.Property(f"{SystemAProject} has {Integer:fork_count}")
SystemAProject.is_private = model.Relationship(f"{SystemAProject} is private")
SystemAProject.is_archived = model.Relationship(f"{SystemAProject} is archived")

SystemAWorkItem = model.Concept("SystemAWorkItem", identify_by={"id": Integer})
SystemAWorkItem.project = model.Property(f"{SystemAWorkItem} belongs to {SystemAProject:project}")
SystemAProject.contains_work_item = SystemAWorkItem.project.alt(f"{SystemAProject:project} contains {SystemAWorkItem}")
SystemAWorkItem.created_at = model.Property(f"{SystemAWorkItem} has {Integer:created_at}")
SystemAWorkItem.closed_at = model.Property(f"{SystemAWorkItem} has {Integer:closed_at}")
SystemAWorkItem.head_ref = model.Property(f"{SystemAWorkItem} has {String:head_ref}")
SystemAWorkItem.base_ref = model.Property(f"{SystemAWorkItem} has {String:base_ref}")
SystemAWorkItem.is_draft = model.Relationship(f"{SystemAWorkItem} is draft")
SystemAWorkItem.implements_task = model.Relationship(f"{SystemAWorkItem} implements {SystemBTask}")
SystemAWorkItem.contains_activity = model.Relationship(f"{SystemAWorkItem} contains {SystemAActivity}")

SystemAUser = model.Concept("SystemAUser", identify_by={"id": Integer})
SystemAUser.login = model.Property(f"{SystemAUser} has {String:login}")
SystemAUser.name = model.Property(f"{SystemAUser} has {String:name}")
SystemAUser.email = model.Property(f"{SystemAUser} has {String:email}")
SystemAUser.company = model.Property(f"{SystemAUser} has {String:company}")
SystemAUser.location = model.Property(f"{SystemAUser} has {String:location}")
SystemAUser.created_at = model.Property(f"{SystemAUser} has {Integer:created_at}")
SystemAUser.is_site_admin = model.Relationship(f"{SystemAUser} is site admin")
# The two systems give users different IDs but share their email addresses.
SystemAUser.system_b_user_mapping = model.Relationship(f"{SystemAUser} links to {SystemBUser}")
model.where(SystemAUser.email == SystemBUser.email).define(SystemAUser.system_b_user_mapping(SystemBUser))
SystemAUser.created_work_item = model.Relationship(f"{SystemAUser} created {SystemAWorkItem}")

# --- Users ---
system_a_user = model.Table("OPS_DB.SYSTEM_A.USER")
model.define(SystemAUser.new(id=system_a_user.id, email=system_a_user.email))

system_b_user = model.Table("OPS_DB.SYSTEM_B.USER")
model.define(SystemBUser.new(id=system_b_user.id, email=system_b_user.email))

# --- Projects ---
system_a_project = model.Table("OPS_DB.SYSTEM_A.PROJECT")
model.define(SystemAProject.new(id=system_a_project.id))

system_b_project = model.Table("OPS_DB.SYSTEM_B.PROJECT")
model.define(SystemBProject.new(id=system_b_project.id))

# --- Work items ---
system_a_work_item = model.Table("OPS_DB.SYSTEM_A.WORK_ITEM")
model.define(SystemAWorkItem.new(
    id=system_a_work_item.id,
    project=SystemAProject.lookup(id=system_a_work_item.project_id),
))

# --- Activity ---
system_a_activity = model.Table("OPS_DB.SYSTEM_A.ACTIVITY")
model.define(SystemAActivity.new(sha=system_a_activity.sha))

# --- Tasks ---
system_b_task = model.Table("OPS_DB.SYSTEM_B.TASK")
model.define(SystemBTask.new(id=system_b_task.id))

# --- Iterations ---
system_b_iteration = model.Table("OPS_DB.SYSTEM_B.ITERATION")
model.define(SystemBIteration.new(id=system_b_iteration.id))
```

**Patterns demonstrated:**

- Multi-schema sources: 2 schemas across different organizational domains
- Eight concepts with a single identifying field each
- Individual `Property` for each scalar attribute (not bundled)
- Boolean flags as unary `Relationship` (`is_site_admin`, `is_private`, `is_archived`, `is_draft`)
- Users matched across the two systems by a rule comparing their email addresses, as a `Relationship` since two accounts can share an email
- A work item's project as a `Property`, with `.alt()` for the project's work items
- A `Relationship` for the tasks a work item implements in the other system
- Prefixed concept names (SystemA*, SystemB*) to avoid collisions across domains
- Properties for a task's iteration and project

---

## Example 7: Pairwise Value Matrix (long-form relation table, two binding patterns)

Many source datasets encode pairwise quantities as a long-form `(entity_i, entity_j, value)` table — e.g., a distance or similarity matrix between entities. This example shows the two ways to bind such data and when each is preferred.

**Source:** `DEMO.PUBLIC.INTERACTIONS` contains `LEFT_ID`, `RIGHT_ID` and `STRENGTH`. Both IDs reference items in `DEMO.PUBLIC.ITEMS`.

### Pattern A: Junction concept with compound identity

Use when pairs may carry multiple attributes, need explicit Relationships to both endpoints for downstream traversal, or feed a graph reasoner via `edge_concept`.

```python
from relationalai.semantics import Float, Integer, Model, String

model = Model("Pairwise Demo")

Item = model.Concept("Item", identify_by={"id": Integer})
Item.name = model.Property(f"{Item} has {String:name}")

ItemPair = model.Concept("ItemPair", identify_by={"left_id": Integer, "right_id": Integer})
ItemPair.strength = model.Property(f"{ItemPair} has {Float:strength}")
ItemPair.left = model.Property(f"{ItemPair} has left {Item:left}")
ItemPair.right = model.Property(f"{ItemPair} has right {Item:right}")

# --- Items ---
items = model.Table("DEMO.PUBLIC.ITEMS")
model.define(Item.new(id=items.ITEM_ID, name=items.NAME))

# --- Item pairs ---
interactions = model.Table("DEMO.PUBLIC.INTERACTIONS")
model.define(ItemPair.new(
    left_id=interactions.LEFT_ID,
    right_id=interactions.RIGHT_ID,
    strength=interactions.STRENGTH,
    left=Item.lookup(id=interactions.LEFT_ID),
    right=Item.lookup(id=interactions.RIGHT_ID),
))
```

### Pattern B: Same-type ternary Property

Use when pairs carry exactly one numeric value and no additional attributes. More compact; retains full queryability via `Item.ref()` for same-type joins.

```python
from relationalai.semantics import Float, Integer, Model, String

model = Model("Pairwise Demo")

Item = model.Concept("Item", identify_by={"id": Integer})
Item.name = model.Property(f"{Item} has {String:name}")
Item.interaction = model.Property(f"{Item:left} and {Item:right} have {Float:strength}")

# --- Items ---
items = model.Table("DEMO.PUBLIC.ITEMS")
model.define(Item.new(id=items.ITEM_ID, name=items.NAME))

# --- Interactions ---
interactions = model.Table("DEMO.PUBLIC.INTERACTIONS")
model.define(Item.lookup(id=interactions.LEFT_ID).interaction(
    Item.lookup(id=interactions.RIGHT_ID), interactions.STRENGTH))
```

### Choosing between them

| Signal | Pattern A (junction concept) | Pattern B (ternary Property) |
|--------|------------------------------|------------------------------|
| Pair has multiple attributes (e.g., cost + time + capacity) | Required | Not applicable |
| Pair has exactly one numeric value | Either works | Preferred — more compact |
| Need explicit named Relationships to both endpoints | Direct | Via `.ref()` |
| Pair feeds a Graph reasoner's `edge_concept` | Required | Not applicable |
| Pair is symmetric and source lists both `(i,j)` and `(j,i)` | Add `left_id < right_id` filter during binding | Add `.where(interactions.LEFT_ID < interactions.RIGHT_ID)` to the binding |

**Patterns demonstrated:**

- Compound identity for pair-keyed entities
- Same-type ternary `Property` for single-value pairwise data
- Role-named properties for the left and right items

**Related guidance:** see [SKILL.md](../SKILL.md) § Model Gap Identification (same-type multiarity detection) for the corresponding design-principle discussion.

---

## Example 8: Portable source paths (hoist database name to a constant)

Shared Snowflake databases are often imported under different account-local names (e.g., a publisher's share appears as `SHARED_A` on one consumer and `SHARED_B` on another). Ontologies that hardcode `DATABASE.SCHEMA.TABLE` in every `model.Table()` call break when the local alias differs from the publisher's.

Set the database and schema names once beside the source tables. To use a different local alias, change `DATABASE`.

```python
from relationalai.semantics import Model

model = Model("my_domain")

DATABASE = "PUBLISHER_NAME"
SCHEMA = "RAW"

entity_a = model.Table(f"{DATABASE}.{SCHEMA}.ENTITY_A")
entity_b = model.Table(f"{DATABASE}.{SCHEMA}.ENTITY_B")
```

Applies equally to env-split retargeting (`DEV` vs `PROD`). When the DB name varies per deployment, parameterize via an environment variable or `raiconfig` value.

**Patterns demonstrated:**

- One database constant shared by both table paths
- Schema and table names composed with f-strings
