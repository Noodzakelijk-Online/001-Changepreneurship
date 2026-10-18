# Component connections and downstream review

This implements the original common-record dependency requirement and the rule
that component changes should inform the venture's next actions. Connections
record the founder's understanding; they do not independently prove causation,
resolve a conflict, or authorize an external action.

## Meaning and direction

Each connection belongs to the current component and points to another component
in the same owner's venture:

| Relationship | Meaning |
| --- | --- |
| `depends_on` | This component relies on the target component. |
| `informed_by` | This component uses information or choices from the target. |
| `conflicts_with` | The founder reports a tension with the target that needs a decision. |

The third relationship is a **reported conflict**, not automatically detected
semantic contradiction. Acknowledging unchanged target facts does not resolve it.
Its review impact affects both sides and their dependent components, while the
declaration remains owned by its originating component; no reciprocal record is
silently created.
Dependency cycles are visible review conditions, not an excuse for infinite traversal or
automatic deletion of a founder's reported relationships.

## Persistence and authority

The dedicated owner-scoped `/api/v1/venture-builder/components/<id>/connections`
GET/PUT workflow stores typed entries alongside legacy dependencies. Legacy data
is preserved rather than automatically promoted into reviewed relationships.
Reads must not initialize records or change saved state. Writes require the
source component's optimistic base version; malformed requests are rejected
atomically. Generic component edits and recomposition must not bypass these rules.
Malformed dependency or history containers make connection writes unavailable
until an explicit repair; reading does not normalize or replace them. Invalid
outputs and private context remain byte-for-byte preserved by connection writes.

Each entry identifies a target, describes the reason for the connection, records
a review date where supplied, and identifies the reviewed target facts using a
scoped content fingerprint. Re-reviewing a target never silently changes a
component's inputs, conclusions, maturity, confidence or operating permissions.

Fingerprints exclude generated analysis, history, storage version counters and
connection acknowledgment metadata. Actual business facts and relationship
definitions remain relevant: acknowledging A's connection to B must not create
an endless acknowledgment loop, while changing that connection's meaning should
request review downstream.

Writes acknowledge a reviewed snapshot, not a transaction locking every target
component. Source writes use optimistic version protection; after saving, target
records are reloaded and the response is evaluated again. Later reads re-evaluate
freshness. A concurrent target change can therefore leave a newly saved connection
needing review; a successful save is not a promise that all targets stayed fixed.

## Safe user workflow

The editor is separate from analysis answers. Users can inspect incoming and
outgoing connections, edit the reported relationships, and explicitly review a
changed target. Failed reads and writes retain the current work. Connection
editing must not silently replace or rebase an unsaved analysis draft.

Record-version conflicts require review of the saved source component. A changed
target reference can be corrected and retried using the unchanged source base
version. Unknown conflict kinds remain fail-closed. Unavailable and malformed
records are disclosed, not silently discarded.

## Acceptance boundary

The release plan records the actual test results for this increment. Current
connections mean the reviewed facts and applicable review conditions are current;
they do not mean the venture is valid or ready. Broader semantic reasoning,
component-specific knowledge, full lifecycle and production/operator acceptance
remain separate requirements.
