"""A supply network tracks which components go into each assembled stock keeping unit.
It loads only IDs and each bill's input and output SKUs; the other properties are declared but not loaded.
"""

from relationalai.semantics import Model, Date, DateTime, Float, Integer, String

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
model.define(StockKeepingUnit.new(id=sku.ID))

# --- Sites ---
site = model.Table("SUPPLY_CHAIN.PUBLIC.SITE")
model.define(Site.new(id=site.ID))

# --- Businesses ---
business = model.Table("SUPPLY_CHAIN.PUBLIC.BUSINESS")
model.define(Business.new(id=business.ID))

# --- Operations ---
operation = model.Table("SUPPLY_CHAIN.PUBLIC.OPERATION")
model.define(Operation.new(id=operation.ID))

# --- Demand ---
demand = model.Table("SUPPLY_CHAIN.PUBLIC.DEMAND")
model.define(Demand.new(id=demand.ID))

# --- Bills of materials ---
bill_of_materials = model.Table("SUPPLY_CHAIN.PUBLIC.BILL_OF_MATERIALS")
model.define(BillOfMaterials.new(
    id=bill_of_materials.ID,
    output_sku=StockKeepingUnit.lookup(id=bill_of_materials.OUTPUT_SKU_ID),
    input_sku=StockKeepingUnit.lookup(id=bill_of_materials.INPUT_SKU_ID),
))

# --- Shipments ---
shipment = model.Table("SUPPLY_CHAIN.PUBLIC.SHIPMENT")
model.define(Shipment.new(id=shipment.ID))
