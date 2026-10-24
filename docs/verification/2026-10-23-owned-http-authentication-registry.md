# Internal HTTP authentication and outer-registry integration — 2026-10-23

Status: implementation under verification, not public activation or production
acceptance. Parent: `ef4b6cc384d587f14ce34f868f52cd73b6c28db2`; draft PR #136
targets `inspection`. Main promotion, deployment and cleanup remain excluded.

## Implementation

The fixed internal `InsightsHTTPRunner` now prewarms independent primary/sealer
control processes outside admission, in its original startup budget. It records
the generated operation identity before forwarding the bounded HTTP request.
Only the child binding crosses to the HTTP worker, never the exit capability.

After the shared missing-credential and cookie/origin policies, but before quota
SQL, the marked worker selects credentials with the existing header/cookie
precedence. The parent independently compares that exact token/source, operation
and request incarnation, and requests one atomic scalar-authentication/binding
operation. Candidate Session ID/owner scalars are rechecked after canonical User
then Session locking. Current consent and pending-execution policy gate binding.
Expiry is checked again after binding SQL waits; expiry rolls back prospective
binding. Full User/Session/consent entities are not hydrated by this operation.
Only a successful commit permits the exact operation/nonce-bound parent ACK.
Lost ACK does not justify replay, a new charge, or a speculative refund.

The HTTP quota and route pin subsequent scalar checks to that acknowledged
Session ID, owner and actual selected credential, not a stale identity-map row.
Full entity hydration and founder collection require a still-current binding.
Authenticated consent-denial retains the existing per-user quota but grants no
binding permission; GET's method-only rejection remains scalar-only and does
not require AI consent. A later consent regrant cannot invent a prior bind ACK.
OPTIONS still bypasses authentication/quota work.

The private binding propagates through actual charge, registered context,
controller, SDK registry prepare/admit and final disclosure checks. It is not
part of the quote/cache request identity and is never a public receipt. SDK,
financial and outer HTTP lifetimes remain independent. Outer exit cannot clear
unknown SDK/provider or unresolved financial evidence.

Response acceptance still retains the original SQL transaction through private
ready/ACK, response close and financial resolution. The HTTP response is returned
only after native HTTP cleanup, observed original-handle exit, independent
durable outer exit ACK and control-process cleanup. A substituted native handle
cannot authorize killing/closing the replacement. The total absolute request
budget is unchanged; cleanup now includes the outer sealer. No TTL, PID lookup,
child-reported exit, reconnect or direct SDK fallback supplies missing proof.

## Verification and preserved intermediate results

Runs use the existing immutable disposable PG18.6/Python3.15.1/Redis8.10.2 image,
network disabled, nonroot, read-only, one fixture at a time. The small profile
remains512MiB with716800KiB host free RAM; actual nested HTTP/SDK requires768MiB
and1.5GiB host free RAM. Startup10s, request15s and selected-node120s limits are
not increased. Adding native cases required splitting selections, not extending
the module limit. Three unchanged dependency inputs are normalized against the
verified image; this does not verify pending dependency updates.

The `auth3` frozen archive
`baf74af29115d5798d127aba2ca9852e24dff4b5f0cdb8c6c9d14179a166e11a`
passes78 tests:52 outer policy/migration/scalar-auth cases,20 native control and6
native authentication RPC cases. Real lock waits cover session invalidation,
remapping, deletion and expiry; held outer-row waits cover expiry after binding
SQL, and a post-commit exception proves no positive identity is returned after
lost commit acknowledgement. Entity-load instrumentation checks scalar-only
authentication. All three subprocesses exit0, no skips/errors/failures, no cgroup
OOM, and PostgreSQL is gracefully stopped.

Intermediate `auth1` had two test setup errors (no fresh handoff after pending
consent writes), then a native module exceeded120s after six additional process
cases. `auth2` split that module and passed the20+6 native cases, but one policy
test had rolled back instead of persisting its intended revocation. `auth3`
corrected the test setup; no production consent check was weakened.

The first full HTTP archive
`2112e6519e6eaa5b6b045ed738e726a11ca609e2f42a44b9583eb3c603b5bc27`
passes all13 owned HTTP policy/quota/stall/denial tests, including the actual
locked-session-table wait in its unchanged2s request budget. The9-case actual
registered module then exceeded120s without a final JUnit; partial successes and
failures are not complete acceptance. Individual replays must diagnose those
failures. Full-chain relaunches were also refused by the existing RAM floor.

The `light2` frozen archive
`1ca6796a68697e4f768ef48bd8b3b9dce7075a7c6e89cefd8d2b85a5b9b3648e`
passes183 checks:64 protocol/auth-ACK/credential-source/handle-substitution
adapter controls,40 shared API policy,16 existing authentication,21 method
rejection,3 quota,39 registered SDK/report/claim cases. All six subprocesses
exit0 with complete JUnit, zero skips/errors/failures, no OOM and graceful PG
shutdown. These plus the78 above are261 distinct scoped checks, not a full
candidate gate. The39 SDK service cases are not actual HTTP outer integration.

Subsequent bounded individual selections complete the actual HTTP replays:
`http2` archive
`b18e66c38624f378b19334ffc11d34918c266cc67b820ab30202dcb02adda48a`
passes the five missing-ACK/backend-loss/raw-rebegin/close-mutation/resolution-
ACK-loss cases, plus64 overlapping protocol controls. `http3` archive
`0206187f940e41cc04798e86f653de716ea98e21b125151ec83219acb2eb7da5`
passes success, Redis-lease-loss, invalid-quote, all13 owned HTTP controls,
and all three original actual-erasure phases. It also has one failing
settlement-ACK-loss case; container exit1 is preserved, not called green.
The total is285 distinct passing checks, with that separate case still red.
Both selections have complete JUnit, no skips/errors/OOM, and graceful PG stop.

Repeated isolated settlement replays fail before the intended settlement fault.
Latest `fault3` archive
`3e19dc9a98313ad99524a597d2f2a2e969b45b088ec32ec31035e9beedc259c9`
reports native `UNKNOWN/DEADLINE`, input attempted, confirmed SDK registry and
cleanup, zero observed loopback POSTs, and no settlement marker. The HTTP
response is503/pending without report or usage receipt. This diagnoses deadline
exhaustion before settlement, not a demonstrated settlement-ACK failure. Earlier
replay also stopped PREPARED/EXIT_CONFIRMED/NOT_DISPATCHED. No OOM occurred.
The fixture imports HTTPX before native ready, unlike the production worker;
the separate contribution of fixture import, cold registry/SDK startup and
scheduling has not yet been measured. Do not infer a production-only cause.

The nested deadlines currently reserve2.25s outer cleanup,4s financial/disclosure,
2s inner registry completion and1s native cleanup within the same15s total.
Cold control/import work competes with the remaining SDK window. A bounded
prewarm/phase-budget design still needs proof; increasing limits or spending
unproved safety tails merely to make this test green is not acceptance.
The final two test files add only safe typed diagnostic observations after the
passing selections; all production Python bytes are unchanged from those runs.

The initial `light1` protocol addition had five test setup failures: a bare
Flask app returned a streaming default HTML error, whereas the production
factory installs shared JSON error handling. Those tests now install the
actual shared policy and prove mismatched auth ACKs never enter the view.
An additional control preserves the existing invalid-token IP quota. No
production error handling or authorization was relaxed to make them pass.

## Open gates

The original actual-erasure invariant remains mandatory: no completed erasure
while the original HTTP owner is alive. With this integration the intermediate
SDK-exited case must now report outer `ai_execution_stop_pending` with
`local_stop_pending=true`, not only the old independent financial pending state.
That assertion change strengthens the local-lifetime contract; it does not
remove the original final `deletion_complete is False` invariant. The actual
three-phase diagnostic now passes3/3 against the `http3` frozen candidate:
preparation, SDK-exited and post-resolution. Each keeps the original HTTP owner
alive and observes pending local stop, never completed deletion. This closes
that original scoped reproducer, not complete deletion or production acceptance.

Also open: the settlement-path deadline failure, full supported-runtime/Windows and
release matrices, retained-data migration/recovery, durable approval/idempotent
retry authority, pre-Flask interception/body ownership, post-fork pool lifecycle,
preview/cache-only assurance, complete billing/recovery variants, bilingual
waiting UX/save/reload/errors and independent operator acceptance. No deployed
schema or retained database was changed. Full recovered product scope remains
active, not replaced by this privacy/security increment. Version maintenance
stays paused and account billing restrictions are not bypassed.
