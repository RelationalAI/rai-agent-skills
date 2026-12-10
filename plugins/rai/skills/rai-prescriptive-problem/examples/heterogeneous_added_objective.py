# Pattern: add cost totals from different concept scopes
# Key ideas: aggregate each concept's costs separately, then add the totals;
# default each empty total to zero so the objective always has a value.
# Entity keys preserve contributions even when decision values coincide.

from relationalai.semantics import Float, Integer, Model, String, sum
from relationalai.semantics.reasoners.prescriptive import Problem

model = Model("heterogeneous_added_objective")

# --- Ontology ---
Warehouse = model.Concept("Warehouse", identify_by={"name": String})
Warehouse.capacity = model.Property(f"{Warehouse} has {Integer:capacity}")
Warehouse.fixed_cost = model.Property(f"{Warehouse} has {Float:fixed_cost}")

Transport = model.Concept("Transport", identify_by={"origin": String, "dest": String})
Transport.cost_per_unit = model.Property(f"{Transport} has {Float:cost_per_unit}")
Transport.demand = model.Property(f"{Transport} has {Integer:demand}")
Transport.warehouse = model.Property(f"{Transport} comes from {Warehouse}")

# --- Data ---
wh_data = model.data(
    [("W1", 100, 500.0), ("W2", 80, 300.0), ("W3", 80, 200.0)],
    columns=["name", "capacity", "fixed_cost"],
)
model.define(Warehouse.new(wh_data.to_schema()))

tr_data = model.data(
    [
        ("W1", "CustA", 4.0, 40),
        ("W1", "CustB", 6.0, 30),
        ("W2", "CustA", 5.0, 40),
        ("W2", "CustB", 3.0, 30),
        ("W3", "CustA", 7.0, 40),
        ("W3", "CustB", 2.0, 30),
    ],
    columns=["origin", "dest", "cost_per_unit", "demand"],
)
model.define(Transport.new(tr_data.to_schema()))
model.define(Transport.warehouse(Warehouse)).where(Transport.origin == Warehouse.name)

# --- Decision variables ---
Warehouse.x_open = model.Property(f"{Warehouse} has {Float:x_open}")
Transport.x_ship = model.Property(f"{Transport} has {Float:x_ship}")

problem = Problem(model, Float)
x_open = Float.ref()
x_ship = Float.ref()

problem.solve_for(Warehouse.x_open(x_open), type="bin", name=["open", Warehouse.name])
problem.solve_for(Transport.x_ship(x_ship), lower=0, name=["ship", Transport.origin, Transport.dest])

# --- Constraints ---
# Demand satisfaction: each route must ship exactly its demand
problem.satisfy(model.require(x_ship == Transport.demand).where(Transport.x_ship(x_ship)))

# Capacity: total shipped from a warehouse cannot exceed its capacity (if open)
problem.satisfy(
    model.where(
        Transport.x_ship(x_ship),
        Transport.warehouse(Warehouse),
        Warehouse.x_open(x_open),
    ).require(sum(Transport, x_ship).per(Warehouse) <= Warehouse.capacity * x_open)
)

# --- Objective: add totals from two concept scopes ---
warehouse_cost = sum(Warehouse.fixed_cost * x_open).where(Warehouse.x_open(x_open))
transport_cost = sum(Transport.cost_per_unit * x_ship).where(Transport.x_ship(x_ship))

problem.minimize((warehouse_cost | 0.0) + (transport_cost | 0.0))

# --- Solve ---
problem.display()
problem.solve("highs", time_limit_sec=60)
model.require(problem.termination_status() == "OPTIMAL")
si = problem.solve_info()
si.display()
print(f"Status: {si.termination_status}, Total cost: ${si.objective_value:.2f}")

# --- Results ---
print("\nWarehouse decisions:")
model.select(Warehouse.name, Warehouse.x_open).inspect()
print("\nShipments:")
model.select(Transport.origin, Transport.dest, Transport.x_ship).inspect()
