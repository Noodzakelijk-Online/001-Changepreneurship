# Uniform usage pricing and organization verification

**Commercial policy: one usage rate for founders and institutions.** The
current [Changepreneurship business plan](https://docs.google.com/document/d/11IDYXsJEbr3uaI7Mmz6pYQop78KOH9JnDmhc3M0uZ50/edit)
and [financial model](https://docs.google.com/spreadsheets/d/1kpK6Ii_Ad5xGXZMnyGUjQeA9Bv5aLjVXbRMRxC4ZJfI/edit)
specify attributable provider cost × 2.5 for both channels and no institutional
discount. At €0.40 provider cost, that is 10 credits (one credit represents
€0.10 of billed value). The same rate applies whether or not an organization
has completed verification.

This owner-approved source supersedes the older 1.75× discount request in
GitHub issue #43. Organization verification remains a human-reviewed
classification workflow; it does not change pricing or grant a special usage
rate. No recurring subscription or feature-tier pricing is implied. The
business plan describes prepaid wallet balance as a payment method, but does
not define named package sizes; do not invent a package selector or amounts
from the current source material (issue #44).

Universities, incubators, and nonprofits can submit an organization name, type,
and official HTTPS website through `POST /api/v1/credits/institutional-verification`
or the Organization verification section on the Billing screen. No identity
documents or evidence uploads are accepted or retained by this flow. Reviewers
check the public organization site and record a short decision note.

Review access is configured with the optional environment variable
`INSTITUTIONAL_VERIFICATION_REVIEWER_USER_IDS`, a comma-separated list of
positive platform user IDs. The default is empty: review routes then fail closed
with `503`. Workspace membership or owner roles do not grant platform review
authority. Keep the list empty until the operator has independently confirmed
the identity and responsibility of each reviewer. A reviewer cannot approve
their own request. Rejection and revocation require a reason.

Each credit-ledger charge stores the multiplier used when it was reserved. New
quotes and charges always use 2.5×; an already-reserved historical quote keeps
its stored multiplier through settlement, even if organization verification
changes. The migration backfills existing rows without a recorded multiplier
to the standard 2.5× rate.

The operating flow is manual. Automated organization verification, document
collection, production reviewer assignment, and customer-facing reviewer
management UI are not included in this change.
