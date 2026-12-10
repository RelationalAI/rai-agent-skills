"""In each planning period, a technician can service machines of the types they are qualified for."""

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
machines_data = model.data([
    {"machine_id": "M1", "machine_type": "CNC", "machine_type_desc": "CNC machining center",
     "facility": "Plant-A", "location": "Chicago",
     "failure_probability": 0.12, "maintenance_duration_hours": 4},
    {"machine_id": "M2", "machine_type": "LTH", "machine_type_desc": "Lathe",
     "facility": "Plant-A", "location": "Chicago",
     "failure_probability": 0.08, "maintenance_duration_hours": 3},
    {"machine_id": "M3", "machine_type": "CNC", "machine_type_desc": "CNC machining center",
     "facility": "Plant-B", "location": "Detroit",
     "failure_probability": 0.15, "maintenance_duration_hours": 5},
])
model.define(Machine.new(
    machines_data.to_schema(exclude=["machine_type", "machine_type_desc", "location"]),
    machine_type=MachineType.new(code=machines_data.machine_type, description=machines_data.machine_type_desc),
    location=Location.new(name=machines_data.location),
))

# --- Technicians ---
technicians_data = model.data([
    {"technician_id": "T1", "base_location": "Chicago", "hourly_rate": 75.0, "max_weekly_hours": 40},
    {"technician_id": "T2", "base_location": "Detroit", "hourly_rate": 80.0, "max_weekly_hours": 40},
])
model.define(Technician.new(
    technicians_data.to_schema(exclude=["base_location"]),
    base_location=Location.new(name=technicians_data.base_location),
))

# --- Qualifications ---
qual_data = model.data([
    {"technician_id": "T1", "machine_type": "CNC"},
    {"technician_id": "T1", "machine_type": "LTH"},
    {"technician_id": "T2", "machine_type": "CNC"},
])
model.define(Qualification.new(
    technician=Technician.lookup(technician_id=qual_data.technician_id),
    machine_type=MachineType.new(code=qual_data.machine_type),
))

# --- Planning periods ---
model.define(Period.new(pid=model.data([{"pid": t} for t in range(1, 5)])["pid"]))

# --- Technician availability ---
avail_data = model.data([
    {"technician_id": "T1", "period": 1, "available": 1.0},
    {"technician_id": "T1", "period": 2, "available": 0.5},
    {"technician_id": "T2", "period": 1, "available": 1.0},
    {"technician_id": "T2", "period": 2, "available": 1.0},
])
model.define(TechnicianPeriod.new(
    technician=Technician.lookup(technician_id=avail_data.technician_id),
    period=Period.lookup(pid=avail_data.period),
    availability=avail_data.available,
))
