"""Two systems record projects, tasks and users under different IDs; users are matched across them by email.
Most of its properties are declared but not loaded.
"""

from relationalai.semantics import Model, Date, DateTime, Float, Integer, String

model = Model("Cross-System Integration")

# --- System B ---
SystemBUser = model.Concept("SystemBUser", identify_by={"id": String})
SystemBUser.email = model.Property(f"{SystemBUser} has {String:email}")

SystemBProject = model.Concept("SystemBProject", identify_by={"id": Integer})

SystemBIteration = model.Concept("SystemBIteration", identify_by={"id": Integer})
SystemBIteration.start_date = model.Property(f"{SystemBIteration} has {Integer:start_date}")
SystemBIteration.end_date = model.Property(f"{SystemBIteration} has {Integer:end_date}")
SystemBIteration.complete_date = model.Property(f"{SystemBIteration} has {Integer:complete_date}")
SystemBIteration.state = model.Property(f"{SystemBIteration} has {String:state}")

SystemBTask = model.Concept("SystemBTask", identify_by={"id": Integer})
SystemBTask.summary = model.Property(f"{SystemBTask} has {String:summary}")
SystemBTask.description = model.Property(f"{SystemBTask} has {String:description}")
SystemBTask.original_estimate = model.Property(f"{SystemBTask} has {Float:original_estimate}")
SystemBTask.remaining_estimate = model.Property(f"{SystemBTask} has {Float:remaining_estimate}")
SystemBTask.time_spent = model.Property(f"{SystemBTask} has {Float:time_spent}")
SystemBTask.assigned_to = model.Property(f"{SystemBTask} assigned to {SystemBUser:assigned_to}")
SystemBTask.in_iteration = model.Property(f"{SystemBTask} is in {SystemBIteration:in_iteration}")
SystemBTask.belongs_to_project = model.Property(f"{SystemBTask} belongs to {SystemBProject:belongs_to_project}")

SystemBEpic = model.Concept("SystemBEpic", identify_by={"id": Integer})
SystemBEpic.contains_task = model.Relationship(f"{SystemBEpic} contains {SystemBTask}")

# --- System A ---
SystemAActivity = model.Concept("SystemAActivity", identify_by={"sha": String})
SystemAActivity.message = model.Property(f"{SystemAActivity} has {String:message}")
SystemAActivity.timestamp = model.Property(f"{SystemAActivity} has {Integer:timestamp}")
SystemAActivity.committer_name = model.Property(f"{SystemAActivity} has {String:committer_name}")
SystemAActivity.author_name = model.Property(f"{SystemAActivity} has {String:author_name}")

SystemAProject = model.Concept("SystemAProject", identify_by={"id": Integer})
SystemAProject.name = model.Property(f"{SystemAProject} has {String:name}")
SystemAProject.full_name = model.Property(f"{SystemAProject} has {String:full_name}")
SystemAProject.is_private = model.Relationship(f"{SystemAProject} is private")
SystemAProject.description = model.Property(f"{SystemAProject} has {String:description}")
SystemAProject.primary_language = model.Property(f"{SystemAProject} has {String:primary_language}")
SystemAProject.fork_count = model.Property(f"{SystemAProject} has {Integer:fork_count}")
SystemAProject.watcher_count = model.Property(f"{SystemAProject} has {Integer:watcher_count}")
SystemAProject.is_archived = model.Relationship(f"{SystemAProject} is archived")
SystemAProject.default_branch = model.Property(f"{SystemAProject} has {String:default_branch}")

SystemAWorkItem = model.Concept("SystemAWorkItem", identify_by={"id": Integer})
SystemAWorkItem.project = model.Property(f"{SystemAWorkItem} belongs to {SystemAProject:project}")
SystemAProject.contains_work_item = SystemAWorkItem.project.alt(f"{SystemAProject:project} contains {SystemAWorkItem}")
SystemAWorkItem.created_at = model.Property(f"{SystemAWorkItem} has {Integer:created_at}")
SystemAWorkItem.updated_at = model.Property(f"{SystemAWorkItem} has {Integer:updated_at}")
SystemAWorkItem.closed_at = model.Property(f"{SystemAWorkItem} has {Integer:closed_at}")
SystemAWorkItem.merge_ref = model.Property(f"{SystemAWorkItem} has {String:merge_ref}")
SystemAWorkItem.is_draft = model.Relationship(f"{SystemAWorkItem} is draft")
SystemAWorkItem.source_ref = model.Property(f"{SystemAWorkItem} has {String:source_ref}")
SystemAWorkItem.target_ref = model.Property(f"{SystemAWorkItem} has {String:target_ref}")
SystemAWorkItem.implements_task = model.Relationship(f"{SystemAWorkItem} implements {SystemBTask}")
SystemAWorkItem.contains_activity = model.Relationship(f"{SystemAWorkItem} contains {SystemAActivity}")

SystemAWorkflow = model.Concept("SystemAWorkflow", identify_by={"id": Integer})

SystemAJob = model.Concept("SystemAJob", identify_by={"job_id": Integer})

SystemATeam = model.Concept("SystemATeam", identify_by={"id": Integer})

SystemAUser = model.Concept("SystemAUser", identify_by={"id": Integer})
SystemAUser.login = model.Property(f"{SystemAUser} has {String:login}")
SystemAUser.name = model.Property(f"{SystemAUser} has {String:name}")
SystemAUser.email = model.Property(f"{SystemAUser} has {String:email}")
SystemAUser.company = model.Property(f"{SystemAUser} has {String:company}")
SystemAUser.bio = model.Property(f"{SystemAUser} has {String:bio}")
SystemAUser.location = model.Property(f"{SystemAUser} has {String:location}")
SystemAUser.is_site_admin = model.Relationship(f"{SystemAUser} is site admin")
SystemAUser.created_at = model.Property(f"{SystemAUser} has {Integer:created_at}")
# The two systems give users different IDs but share their email addresses.
SystemAUser.system_b_user_mapping = model.Relationship(f"{SystemAUser} links to {SystemBUser}")
model.where(SystemAUser.email == SystemBUser.email).define(SystemAUser.system_b_user_mapping(SystemBUser))
SystemAUser.created_work_item = model.Relationship(f"{SystemAUser} created {SystemAWorkItem}")
SystemAUser.belongs_to_team = model.Relationship(f"{SystemAUser} belongs to {SystemATeam}")

# --- Tasks and iterations ---
system_b_task = model.Table("OPS_DB.SYSTEM_B.TASK")
model.define(SystemBTask.new(id=system_b_task.id))

system_b_iteration = model.Table("OPS_DB.SYSTEM_B.ITERATION")
model.define(SystemBIteration.new(id=system_b_iteration.id))

# --- Projects and epics ---
system_b_project = model.Table("OPS_DB.SYSTEM_B.PROJECT")
model.define(SystemBProject.new(id=system_b_project.id))

system_b_epic = model.Table("OPS_DB.SYSTEM_B.EPIC")
model.define(SystemBEpic.new(id=system_b_epic.id))

# --- Projects ---
system_a_project = model.Table("OPS_DB.SYSTEM_A.PROJECT")
model.define(SystemAProject.new(id=system_a_project.id))

# --- Work items ---
system_a_work_item = model.Table("OPS_DB.SYSTEM_A.WORK_ITEM")
model.define(SystemAWorkItem.new(
    id=system_a_work_item.id,
    project=SystemAProject.lookup(id=system_a_work_item.project_id),
))

# --- Activity ---
system_a_activity = model.Table("OPS_DB.SYSTEM_A.ACTIVITY")
model.define(SystemAActivity.new(sha=system_a_activity.sha))

# --- Workflows and jobs ---
system_a_workflow = model.Table("OPS_DB.SYSTEM_A.WORKFLOW")
model.define(SystemAWorkflow.new(id=system_a_workflow.id))

system_a_jobs = model.Table("OPS_DB.SYSTEM_A.JOBS")
model.define(SystemAJob.new(job_id=system_a_jobs.job_id))

# --- Teams ---
system_a_team = model.Table("OPS_DB.SYSTEM_A.TEAM")
model.define(SystemATeam.new(id=system_a_team.id))

# --- Users ---
system_b_user = model.Table("OPS_DB.SYSTEM_B.USER")
model.define(SystemBUser.new(id=system_b_user.id, email=system_b_user.email))

system_a_user = model.Table("OPS_DB.SYSTEM_A.USER")
model.define(SystemAUser.new(
    id=system_a_user.id,
    login=system_a_user.login,
    name=system_a_user.name,
    email=system_a_user.email,
))
model.where(system_a_user.site_admin == True).define(
    SystemAUser.lookup(id=system_a_user.id).is_site_admin()
)
