# packaging/

**Purpose:** Repositories, package names, supported version paths and minimum source versions for PS, PXC and PXB 8.0 to 8.4. MARMOT uses this to tell a DBA whether their current version can upgrade directly and which packages to install.

**Owner:** Unassigned (intended: build/release). Until an owner is confirmed, changes are reviewed by the default owner in CODEOWNERS.

## Rules

- Every entry carries a source URL from Percona documentation, verified with percona-dk (`search_percona_docs`). Where Percona docs defer to the upstream MySQL manual, cite the MySQL doc and label it `upstream`.
- Every entry carries a status: `verified` (with date) or `unverified`.
- No internal build infrastructure details, credentials or confidential release plans.

## Planned content

- Supported upgrade paths and minimum source versions (tracked in a GitHub Issue).
- Repository setup and package names per product and platform.
