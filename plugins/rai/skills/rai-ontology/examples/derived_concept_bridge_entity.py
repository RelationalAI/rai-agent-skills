"""An allocation earns returns along a piecewise-linear curve."""

from relationalai.semantics import Float, Integer, Model, String

model = Model("Resource Allocation")

# Each segment of a piecewise-linear return curve covers a span of spending at one marginal return.
PWL = model.Concept("PWL", identify_by={"pwl_id": String})

Segment = model.Concept("Segment", identify_by={"pwl": PWL, "number": Integer})
Segment.length = model.Property(f"{Segment} has {Float:length}")
Segment.marginal_return = model.Property(f"{Segment} has {Float:marginal_return}")

Channel = model.Concept("Channel", identify_by={"name": String})
Project = model.Concept("Project", identify_by={"name": String})
Country = model.Concept("Country", identify_by={"name": String})

Allocation = model.Concept("Allocation", identify_by={"pid": String})
Allocation.min_budget = model.Property(f"{Allocation} has {Float:min_budget}")
Allocation.max_budget = model.Property(f"{Allocation} has {Float:max_budget}")
Allocation.channel = model.Property(f"{Allocation} runs on {Channel:channel}")
Allocation.project = model.Property(f"{Allocation} belongs to {Project:project}")
Allocation.country = model.Property(f"{Allocation} is in {Country:country}")
Allocation.pwl = model.Property(f"{Allocation} earns returns along {PWL:pwl}")

AllocationSegment = model.Concept("AllocationSegment", identify_by={"allocation": Allocation, "segment": Segment})
Allocation.segments = AllocationSegment.allocation.alt(f"{Allocation:allocation} has segment {AllocationSegment}")
model.define(AllocationSegment.new(allocation=Allocation, segment=Segment)).where(Allocation.pwl == Segment.pwl)

# --- Return curves ---
segments = model.Table("RESOURCE_ALLOCATION.PUBLIC.ALLOCATION_PWL_SEGMENTS")
model.define(Segment.new(
    pwl=PWL.new(pwl_id=segments.pwl_id),
    number=segments.segment,
    length=segments.segment_length,
    marginal_return=segments.marginal_return,
))

# --- Allocations ---
allocations = model.Table("RESOURCE_ALLOCATION.PUBLIC.ALLOCATIONS")
model.define(Allocation.new(
    pid=allocations.allocation_id,
    min_budget=allocations.min_budget,
    max_budget=allocations.max_budget,
    channel=Channel.new(name=allocations.channel),
    project=Project.new(name=allocations.project),
    country=Country.new(name=allocations.country),
    pwl=PWL.lookup(pwl_id=allocations.pwl_id),
))
