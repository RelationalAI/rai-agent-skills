# Prescriptive Deploy Setup (PAT, EAI, grants)

> **Preview.** Snowflake only.

One-time setup so a **configured** Problem (`problem.configure(...)`, see
`rai-prescriptive-problem`) can run inside a deployed model's refresh. Without it,
`rai models deploy` fails at plan time:
`Configured Prescriptive Problems require deployment.pat_secret, deployment.pat_eai,
deployment.pat_user, and deployment.pat_warehouse; missing: ...`

Each refresh reads a programmatic access token (PAT) from a Snowflake secret, through a function
the deploy binds to an external access integration (EAI), and the solve runs as the token's
user, restricted to one role (`<PAT_ROLE>`).

## Setup

The SQL is on RelationalAI's Early Access page
[Set up model deployment](https://private.relational.ai/early-access/model-deploy-setup), which
opens without a login. Fetch it and run its scripts as written, most of them as ACCOUNTADMIN,
rather than writing your own. Through `snow sql` or SnowSQL, put each procedure body between
`AS $$` and `$$` and run each anonymous `BEGIN … END;` block as `EXECUTE IMMEDIATE $$ … $$;`.
Read each procedure's result: the model-role procedure reports a failed app grant as a
`WARNING` in it, not as an error.

**Restrict the PAT to the role that deploys the model** (`<MODEL_ROLE>`, also `deployment.role`
and the connection `role`). A different deploying role owns the refresh tasks and the token
function, so it also needs `USAGE` on the EAI and on the secret's database and schema, and `READ`
on the secret, granted again after every rotation. Any role holding `<PAT_ROLE>` can read the
plaintext token; give no other role `READ` on the secret.

Create the deployment schema and the internal schema as the deploying role, grant on the internal
schema, then deploy: those grants must be in before the first refresh (Internal schema, below). Create
only the schemas; the deploy creates its own tables and will not overwrite objects it did not
create.

**Network policy.** Snowflake accepts a PAT login only under a network policy, and the one that
applies to the PAT user must let in the solver's compute pools. Never open public IP access or
allow all compute pools to get past a failure, and never attach an authentication policy that
lets PAT logins skip the network policy.

## Config

```yaml
deployment:
  role:          <MODEL_ROLE>
  public_schema: <DEPLOYMENT_DB>.<DEPLOYMENT_SCHEMA>
  identity:
    internal_schema: <DEPLOYMENT_DB>.<DEPLOYMENT_SCHEMA>_INTERNAL   # required
  pat_secret:    <DB>.<SCHEMA>.<SECRET>        # fully qualified, unquoted
  pat_eai:       <EAI>
  pat_user:      <PAT_USER>                    # the token's owner, not whoever runs the CLI
  pat_warehouse: <PAT_WAREHOUSE>
```

PyRel checks only that the fields are present, paired (`pat_secret` with `pat_eai`, `pat_user`
with `pat_warehouse`) and well-formed, never the token or its grants. A role-restricted session
ignores secondary roles, so `<PAT_WAREHOUSE>` must be usable by `<PAT_ROLE>` itself.

## Rotation

Rotate by re-running the page's token procedure with the same arguments, as the same identity.
It recreates the secret, which drops every other grant on it, so re-grant `READ` to a deploying
role other than `<PAT_ROLE>` after each run. No redeploy is needed: each refresh reads the secret.
Rotation keeps the old token valid for a grace period, so if it may have leaked, first remove it
and its rotated copy (`SHOW USER PROGRAMMATIC ACCESS TOKENS FOR USER <PAT_USER>`, then
`ALTER USER <PAT_USER> REMOVE PROGRAMMATIC ACCESS TOKEN <name>`).

## Troubleshooting

| Symptom | Check |
|---|---|
| `deployment.pat_secret must be fully qualified as <database>.<schema>.<secret_name>`, or `deployment.pat_eai must be an unquoted Snowflake identifier` | Three unquoted identifier parts for `pat_secret`, one for `pat_eai` |
| `Secret '<name>' does not exist or operation not authorized` at deploy, or `002001 ... Object '<secret>' does not exist or not authorized` in a refresh | The deploying role lacks `READ` on the secret, typically after a rotation. Check as that role with `USE SECONDARY ROLES NONE`; default secondary roles can hide the gap |
| `[Unknown Table] Failed to fetch schema for table '<...>'` | The deploying role lacks `USAGE` on the source database or schema, or `SELECT` on the table |
| `Unknown user-defined function <app>.API.USE_INDEX` | The model role lacks the app's `RAI_USER` application role: its setup procedure returned a `WARNING`, for example for an app installed under another name |
| `Prescriptive reasoner already exists but does not match requested configuration` | A reasoner with that name exists at another size or settings; match `reasoners.prescriptive.size`, or name another |
| The solve fails with `connector.snowflake.sql_error: operation=execute Snowflake SELECT table=Variables snowflake_code=002003 sqlstate=02000: Object does not exist or not authorized.` (or another input table) | Check the app's caller grants and `<PAT_ROLE>`'s privileges on `<internal_schema>` (Internal schema, below), and that the object exists. Snowflake's own message is in the PAT user's query history (next row) |
| The solve fails with a generic `connector.other` | The error alone does not separate a PAT, network-policy or grant cause. Look in the PAT user's query history (`INFORMATION_SCHEMA.QUERY_HISTORY_BY_USER(USER_NAME => '<PAT_USER>')`, as ACCOUNTADMIN) for a grant `<PAT_ROLE>` or the app lacks (`USAGE` on `<PAT_WAREHOUSE>` or on `<internal_schema>`), in login history for a failed PAT login, and on a development-mode app in the service log for its owner role lacking the app's caller grants (the page's development-mode note) |
| Refresh fails at the solver with `job could not be created (RAIERR:1000)` | Seen when the PAT was removed or expired: check `SHOW USER PROGRAMMATIC ACCESS TOKENS FOR USER <PAT_USER>`, then rotate and refresh; no redeploy |
| A PAT login fails with `390432 Network policy is required` | No network policy applies to the PAT user |

## Internal schema

- A Problem's own tables (variables, constraints, solver results, `solve_info`) live in
  `<internal_schema>`, the schema `deployment.identity.internal_schema` names (`<target>_META`
  when `rai models deploy --schema` targets another model; see `rai-deployment`). The solve
  reads and writes them through the app as `<PAT_ROLE>`, so both need grants there.
- Before the first deploy, create `<internal_schema>` as the deploying role and apply steps 3 and
  4 of the page's [Additional setup for the prescriptive reasoner](https://private.relational.ai/early-access/model-deploy-setup#additional-setup-for-the-prescriptive-reasoner):
  `<PAT_ROLE>`'s ordinary privileges and the app's caller grants on that schema. The
  `INHERITED CALLER` grants there also cover tables a later deploy or a new Problem adds, so no
  grant step follows the deploy. Re-apply both steps if the schema is dropped and recreated or
  the config names another one.
- Those grants let the app, and a `<PAT_ROLE>` other than the deploying role, insert, delete and
  truncate in every table of the schema, the deployment's own `_INTERNAL_PLAN` included, whose
  SQL each refresh runs with the deploying role's full privileges. So grant such a `<PAT_ROLE>`
  only to users trusted with the deploying role, and keep any other data out of the internal
  schema.
- Upgrading from 1.x: set `identity.internal_schema` to the deployment's existing metadata
  schema (`<DEPLOYMENT_SCHEMA>_META`, or the name its `meta_schema` set; see `rai-deployment`),
  apply steps 3 and 4 to that schema, then redeploy and refresh.
- A deploying role without account-level `EXECUTE TASK` fails the deploy with `Could not start
  the model's refresh tasks`: grant it, or make every schedule manual-only, then deploy again.
- `rai models deploy` blocks until the first refresh ends (`--no-wait` returns first; `--wait`
  is deprecated).
