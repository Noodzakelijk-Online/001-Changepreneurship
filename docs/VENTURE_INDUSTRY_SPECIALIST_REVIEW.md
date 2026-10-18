# Industry context and specialist review

The `industry_modules` component is a bilingual, founder-facing routing
register. It captures the venture's industry or sector, geography, activity,
specialist question, reference source, accountable venture role, specialist
role and review date. Founder-reported specialist reviews have their own date,
finding, explanation and current linked evidence.

The register can connect to other venture components. Possible legal duties
belong in `legal_compliance`; material uncertainty belongs in
`risk_control_audit`. A relation is a founder-declared connection, not an
inferred legal consequence.

This increment deliberately supplies no industry rulebook, regulatory
classification, safety assessment, compliance determination, advice or
authorization to operate. Free-text source references are not verified. Any
substantive industry guidance must be based on current authoritative sources
and reviewed by an appropriately qualified human before being added. The
register does not claim that the available sector coverage is complete.

The component now has its own schema, localized progressive editor, typed
review contract, report/source checks, relation path and backend API tests.
These are local code paths only. PostgreSQL, hosted CI, deployment, real-API
browser behavior and specialist/operator acceptance remain separate release
gates.

The Brain's source-specific human-rights concept is selected privately only
when the founder explicitly mentions “human rights” in the sector, activity or
specialist-question text. It adds no legal determination or safety assessment;
generic questions do not trigger the concept. Focused contract and API tests
verify the exact trigger and that framework identifiers remain absent from the
founder-facing response.
