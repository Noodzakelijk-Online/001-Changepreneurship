# Physical places, resources and continuity

The `physical_footprint` component gives founders one progressive, owner-scoped
register for the physical operating context of a venture: broad operating
geography, types of places, work patterns, access and inclusion questions,
resource needs, utilities/materials context and physical continuity. It links
to the existing venture-component dependency register so the Brain can connect
this context without presenting specialist frameworks as founder homework.

Plans and reports are separate. A plan may describe assumptions without
claiming that a site, resource or safeguard is active. A reported observation or
change requires a date, reason/limits and current linked evidence; this remains
a founder-reported account, not independent verification. Review dates and
related component links support follow-up rather than automatic approval.

## Privacy and decision boundaries

- Prefer a broad geographic area or a neutral site reference. Do not enter an
  exact private home address, individual schedules, access codes or sensitive
  security details.
- The component does not choose an optimal location, evaluate a lease, produce
  a floor plan or determine occupancy, zoning, building safety or accessibility.
- It does not establish that a workspace, utility, supplier, resource or
  continuity fallback is available or fit for purpose.
- It does not calculate a physical, carbon or greenhouse-gas footprint; create
  a Scope 1/2/3 inventory; select emission factors; assess completeness; verify
  an environmental claim; or determine environmental or legal compliance.
- It does not replace qualified local facilities, accessibility, safety,
  environmental, legal or reporting review. The UI/API explicitly return
  calculation and verification flags as false.

The contextual source mapping is intentionally narrow. The [GHG Protocol
Corporate Suite update process](https://ghgprotocol.org/ghg-protocol-corporate-suite-standards-and-guidance-update-process)
provides corporate boundary context; the [Scope 2 Guidance](https://ghgprotocol.org/scope-2-guidance)
is relevant only to possible purchased/acquired electricity, steam, heat and
cooling inventory questions; the [Scope 3 Standard](https://ghgprotocol.org/corporate-value-chain-scope-3-standard)
provides corporate value-chain inventory context. The materials were checked
on 2026-10-14; standardization work was underway. These sources are prompts for
bounded internal interpretation, not current legal duties, a product-level
footprint method, a complete framework survey or an assurance claim.

## Implementation and verification boundary

The register is available through the versioned venture component API and the
English/Dutch progressive editor. Local focused tests cover registry enums,
plan/report separation, current evidence for reports, date checks, knowledge
mapping, owner-scoped draft round-trip and non-determination flags. These checks
do not establish production database, hosted CI, deployment, environmental
reporting or operator acceptance.
