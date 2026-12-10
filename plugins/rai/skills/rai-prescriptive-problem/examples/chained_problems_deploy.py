# Pattern: two chained Problems in one deployed model (deploy mode, Snowflake only).
# Key ideas: `production` decides Factory.x_produce; `shipping`'s supply constraint reads it,
# so the refresh plan solves shipping after production whatever the file order. The supply
# constraint is grounded over Factory: when production returns no point, each row has no
# value and cannot hold, so shipping reports INFEASIBLE rather than a plan without supply
# limits. ShipmentPlan publishes shipping's plan only when both solves are OPTIMAL.
# Model file only (no queries): deploy with `rai models deploy --path <this file>` from a
# directory whose raiconfig.yaml has a `deployment` section, after the setup in rai-setup >
# prescriptive-deploy-setup.md (PAT fields, and internal-schema grants before the first deploy).

from relationalai.semantics import Float, Model, String, sum
from relationalai.semantics.reasoners.prescriptive import Problem

model = Model("chained_problems_deploy")
Concept, Property = model.Concept, model.Property

Factory = Concept("Factory", identify_by={"id": String})
Factory.capacity = Property(f"{Factory} has {Float:capacity}")
Factory.unit_cost = Property(f"{Factory} has {Float:unit_cost}")
Factory.x_produce = Property(f"{Factory} produces {Float:x_produce}")

Store = Concept("Store", identify_by={"id": String})
Store.demand = Property(f"{Store} has {Float:demand}")

Lane = Concept("Lane", identify_by={"id": String})
Lane.factory = Property(f"{Lane} from {Factory}")
Lane.store = Property(f"{Lane} to {Store}")
Lane.cost = Property(f"{Lane} has {Float:cost}")
Lane.x_ship = Property(f"{Lane} ships {Float:x_ship}")

# --- Inline data ---
model.define(
    Factory.new(
        model.data(
            [
                {"id": "F1", "capacity": 100.0, "unit_cost": 3.0},
                {"id": "F2", "capacity": 100.0, "unit_cost": 4.0},
            ]
        ).to_schema()
    )
)
model.define(Store.new(model.data([{"id": "S1", "demand": 60.0}, {"id": "S2", "demand": 70.0}]).to_schema()))
lanes = model.data(
    [
        {"id": "F1-S1", "factory_id": "F1", "store_id": "S1", "cost": 1.0},
        {"id": "F1-S2", "factory_id": "F1", "store_id": "S2", "cost": 2.0},
        {"id": "F2-S1", "factory_id": "F2", "store_id": "S1", "cost": 2.0},
        {"id": "F2-S2", "factory_id": "F2", "store_id": "S2", "cost": 1.0},
    ]
)
model.define(
    Lane.new(
        id=lanes.id,
        cost=lanes.cost,
        factory=Factory.lookup(id=lanes.factory_id),
        store=Store.lookup(id=lanes.store_id),
    )
)

# --- Upstream: how much each factory makes ---
production = Problem(model, Float, name="production")
production.solve_for(Factory.x_produce, name=["produce", Factory.id], lower=0.0, upper=Factory.capacity)
production.satisfy(model.require(sum(Factory.x_produce) >= sum(Store.demand)), name="meet_demand")
production.minimize(sum(Factory.unit_cost * Factory.x_produce))
production.configure("highs", time_limit_sec=60)
production.install_solve_info()  # the production_solve_info view

# --- Downstream: ship what production made ---
shipping = Problem(model, Float, name="shipping")
shipping.solve_for(Lane.x_ship, name=["ship", Lane.id], lower=0.0)
# One row per Factory, with or without an x_produce value: never filter these rows on the
# upstream value or status, which would drop the factory's limit instead.
shipping.satisfy(
    model.where(Factory).require(
        (sum(Lane.x_ship).where(Lane.factory == Factory).per(Factory) | 0.0) <= Factory.x_produce
    ),
    name=["supply", Factory.id],
)
shipping.satisfy(
    model.where(Store).require((sum(Lane.x_ship).where(Lane.store == Store).per(Store) | 0.0) >= Store.demand),
    name=["demand", Store.id],
)
shipping.minimize(sum(Lane.cost * Lane.x_ship))
shipping.configure("highs", time_limit_sec=60)
shipping.install_solve_info()  # the shipping_solve_info view

# --- Published output: shipping's plan, only when both solves are OPTIMAL ---
ShipmentPlan = model.Relationship(f"lane {String:lane} ships {Float:qty}")
model.where(
    Lane,
    production.termination_status() == "OPTIMAL",
    shipping.termination_status() == "OPTIMAL",
).define(ShipmentPlan(Lane.id, Lane.x_ship))
