# What does a verified fix prove?

A scan identifies a line that a rule can safely replace. Before someone applies the patch, two questions matter. Is the proposed change still valid for this file? What did the second scan actually check?

## Review a proposed change

The following examples describe the review flow with fictional inputs. Expand a case to see the expected result.

<details>
<summary><strong>The file changed while the patch was waiting for approval.</strong></summary>

The planner recorded a digest of the original file. A mismatch in the private workspace stops the edit. Generate a fresh proposal against the current file before approving it.

</details>

<details>
<summary><strong>The original finding disappeared, but the rescan found another issue.</strong></summary>

The patch does not qualify as verified. The check requires the original finding to disappear and no new finding to appear. The developer still needs to run the application's tests after applying a reviewed patch.

</details>

<details>
<summary><strong>The package advisory service was unavailable during a scan.</strong></summary>

The report records incomplete package coverage. Local checks can still finish. Read the coverage note before interpreting the score and repeat the package check when the service is available.

</details>

## From approval to patch

```mermaid
flowchart TD
  A[Finding] --> B{Eligible for a patch?}
  B -->|No| C[Manual review]
  B -->|Yes| D[Review proposed diff]
  D -->|Approved| E[Copy to private workspace]
  E --> F{File digest matches?}
  F -->|No| C
  F -->|Yes| G[Apply edit and rescan]
  G --> H{Original gone and no new findings?}
  H -->|No| C
  H -->|Yes| I[Verified patch for review]
```

## Design limits

- **Scope.** A single-line change keeps review small. The planner refuses a line containing a secret. Secret findings need a separate response.
- **Coverage.** Static rules can miss logic errors. Package checks depend on exact versions and access to OSV. [Data sent to OSV](README.md#what-leaves-the-server) is documented separately.
- **Deployment.** The current service uses one API process for its in-memory queue and sign-in limits. More replicas would require shared coordination.

See the [scan and repair architecture](docs/ARCHITECTURE.md#fixes), [local test commands](README.md#tests) and [third-party attribution](NOTICE).

---

[Project overview](README.md) · [Workflow configuration](.github/workflows/ci.yml) · [More projects](https://github.com/Vishwa-manikandan)
