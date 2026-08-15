# Autonomy Boundary

## Agent may do without additional approval
- Read public/private project documentation and live read-only system state.
- Create local files, branches, worktrees, tests, backups, and reversible deployment packages.
- Deploy the custom component and companion after creating rollback artifacts.
- Reload only the new companion service or supported HA config-entry surfaces.

## Agent must ask before
- Creating or publishing a GitHub repository, release, HACS submission, issue, PR, or comment under the maintainer's identity.
- Restarting Home Assistant or an active Hermes gateway when a safer reload is unavailable.
- Deleting existing integrations/config entries or replacing production alarm behavior before live verification.
- Exposing a new service to the public internet.
