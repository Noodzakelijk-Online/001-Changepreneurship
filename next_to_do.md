# NEXT TO DO - CLAUDE HANDOFF

## Current Verdict

The app is no longer just an input-output chatbot/app.

The canonical venture ecosystem spine is now alive:

- VentureStateService is the main source of truth.
- VALIDATED_COMPLETE is the only real phase completion state.
- DRAFT_COMPLETE is not completion.
- Dashboard, progress, analytics overview, and Action Center now mostly read canonical VentureState.
- Evidence, blockers, missing required fields, next required action, draft phases, validated phases, and source_version exist.
- Value Zone and Mind Map are connected to the ecosystem, not just isolated outputs.

But this is not yet the full CEO-doc ecosystem.

The next major missing layer is:

> System proposes. User approves. Agents execute. System records. Venture moves forward.

Right now we mostly have:

> System diagnoses. System gates. System proposes internally. System records internal state.

Claude must now build the execution spine.

---

## Non-Negotiable Product Rule

Do not build another decorative dashboard layer.

Do not add another disconnected AI output.

Do not reintroduce legacy completion logic.

Everything below must use VentureState as the canonical source of truth.

If any old code uses Assessment.is_completed, progress percentage, response count, or raw form completion as product truth, that code must either be migrated, wrapped, or explicitly marked as legacy/non-canonical.

---

## Docker Rule

All work must be verified through Docker.

Use the existing Docker setup. Do not assume local node/python environment.

Run tests serially when they touch the same Docker services, especially backend/e2e flows. Avoid parallel compose runs that recreate the backend at the same time.

---

## Sprint 1 Goal: Execution Spine

Build the first end-to-end action lifecycle:

1. VentureState identifies the next required action.
2. Backend creates a proposed action from that state.
3. User can approve the action.
4. System executes the action through a controlled executor.
5. Execution creates an audit trail.
6. User/system records the outcome.
7. Outcome updates evidence/progress.
8. VentureState refreshes and produces the next action.

This can start with one narrow real or mocked executor, but the lifecycle must be real.

---

## Task 1 - Add Canonical Action Lifecycle Model

Create a canonical action model/service for state-driven execution.

Suggested backend concept:

- ProposedAction
- ActionExecution
- ActionOutcome

Required fields for ProposedAction:

- id
- user_id
- venture_id or assessment_id, depending on current schema naming
- source = "venture_state"
- source_version
- phase_id
- action_type
- title
- description
- rationale
- required_evidence_keys
- status
- created_at
- updated_at

Required statuses:

- PROPOSED
- APPROVED
- EXECUTING
- COMPLETED
- FAILED
- OUTCOME_RECORDED
- CANCELLED

Required fields for execution/audit:

- proposed_action_id
- executor_type
- executor_payload
- execution_status
- execution_started_at
- execution_finished_at
- error_message
- raw_result or result_summary

Required fields for outcome:

- proposed_action_id
- outcome_type
- outcome_status
- outcome_summary
- evidence_created
- user_notes
- recorded_at

Acceptance criteria:

- Action lifecycle is persisted.
- Each action is traceable to VentureState source_version.
- A stale action can be detected if VentureState source_version changes before approval/execution.
- No action should be treated as complete without either execution result or explicit user-recorded outcome.

---

## Task 2 - Convert VentureState Next Action Into ProposedAction

Add backend logic that creates/reuses a ProposedAction from VentureState.next_required_action.

Rules:

- Do not create duplicate open actions for the same user + phase + action_type + source_version.
- If the current VentureState source_version changes, old PROPOSED actions should become stale or no longer primary.
- If phase status is DRAFT_COMPLETE, proposed action should usually be VALIDATE_PHASE.
- If phase status is IN_PROGRESS, proposed action should usually be CONTINUE_PHASE or COMPLETE_REQUIRED_EVIDENCE.
- If blockers exist, proposed action should be RESOLVE_BLOCKER.

Required API behavior:

- GET current proposed actions for current user/venture.
- POST create/sync actions from current VentureState.
- POST approve action.
- POST cancel action.

Acceptance criteria:

- Action Center can request current canonical proposed actions.
- Proposed actions include phase_id, source_version, rationale, status, and evidence requirements.
- The endpoint response clearly says whether the action is fresh or stale.

---

## Task 3 - Build First Executor: Mentor/Validation Outreach

Implement one narrow executor that proves the ecosystem can act.

Pick one of these:

Option A:

- Mentor outreach request
- Generates a structured mentor request message from VentureState, Value Zone, and current phase evidence.

Option B:

- Validation interview request
- Generates a message asking a target customer/mentor for feedback.

Option C:

- MicroMentor profile/action stub
- Creates a ready-to-submit payload/checklist for MicroMentor, with mocked execution if real external integration is not available.

Recommended for this sprint:

- Use Option B first: validation interview request.

Executor requirements:

- Input must come from VentureState and canonical venture artifacts, not ad hoc frontend state.
- Executor must produce a concrete artifact, not generic advice.
- Save generated message/payload as execution result.
- Mark action COMPLETED only after executor completes.
- Do not pretend that an external message was sent unless the integration actually sends it.
- If execution is mocked, status/result must clearly say MOCK_EXECUTION.

Acceptance criteria:

- User can approve a validation outreach action.
- Backend executes it.
- Backend stores generated outreach artifact.
- Action status changes through APPROVED -> EXECUTING -> COMPLETED.
- Audit trail is visible through API.

---

## Task 4 - Add Outcome Recording

After execution, user must be able to record what happened.

Required outcome examples:

- SENT
- REPLIED_POSITIVE
- REPLIED_NEGATIVE
- NO_RESPONSE
- MEETING_BOOKED
- INSIGHT_COLLECTED
- INVALIDATED_ASSUMPTION

Outcome recording must:

- attach to ProposedAction
- create or update EvidenceLedgerEntry when appropriate
- trigger VentureState refresh/recompute
- affect next_required_action where possible

Acceptance criteria:

- User records outcome for completed action.
- Outcome is stored.
- Evidence ledger is updated if outcome contains validation evidence.
- VentureState after outcome is different when evidence changes.
- Action status becomes OUTCOME_RECORDED.

---

## Task 5 - Action Center UI Integration

Update Action Center to use the canonical action lifecycle.

Required UI states:

- proposed action waiting for approval
- stale proposed action
- approved action
- executing action
- completed action awaiting outcome
- outcome recorded
- failed action with retry/cancel path

Required controls:

- approve
- cancel
- execute after approval, or approve-and-execute if that matches existing UX
- record outcome
- retry failed execution

Rules:

- Do not show fake ecosystem activity.
- Do not mark action as done just because it was generated.
- Do not use frontend-only state as product truth.

Acceptance criteria:

- Refresh page after each action status change and UI still shows correct state from backend.
- User can complete the first action lifecycle without relying on browser memory.
- UI clearly distinguishes "generated artifact" from "external action actually sent/executed".

---

## Task 6 - Backend Guards Against Regression

Add tests/guards that prevent returning to input-output behavior.

Required guards:

- DRAFT_COMPLETE never counts as completed phase.
- Proposed actions must include source = venture_state.
- Proposed actions must include source_version.
- Approving stale action must fail or require explicit refresh.
- Completed action without outcome must not count as venture progress evidence unless execution itself created evidence.
- Dashboard/progress cannot count raw form completion as validated phase completion.

Acceptance criteria:

- Existing guard suite still passes.
- New action lifecycle guards pass.
- Tests run through Docker.

---

## Task 7 - Retire or Fence Legacy Completion Surfaces

Search the codebase for legacy completion truth.

Search terms:

- Assessment.is_completed
- is_completed
- completed_phases
- progress_percentage
- DRAFT_COMPLETE
- VALIDATED_COMPLETE
- responses.by_phase
- phase_progress

For every product-facing route/component:

- If it affects user-visible progress, next step, dashboard, action recommendation, analytics overview, or phase unlock: migrate it to VentureState.
- If it is only historical/admin/debug: label it as legacy or keep it clearly non-canonical.

Acceptance criteria:

- No primary product surface uses raw is_completed as phase truth.
- No primary product surface treats DRAFT_COMPLETE as validated completion.
- Legacy endpoints are documented or wrapped.

---

## Task 8 - Add Ecosystem Source-of-Truth Tests For Action Loop

Create or extend Playwright/API tests that prove this flow:

1. Seed or create a venture with an incomplete/draft phase.
2. Fetch VentureState.
3. Sync proposed action from VentureState.
4. Approve action.
5. Execute action.
6. Verify action completed.
7. Record outcome.
8. Verify evidence/progress/state refresh.
9. Verify next action changes or remains logically consistent.

Acceptance criteria:

- Test proves the app is not just answer generation.
- Test proves system state changes after action outcome.
- Test runs in Docker.

---

## Definition Of Done For This Sprint

This sprint is done only when all of the following are true:

- There is a persisted canonical action lifecycle.
- At least one state-derived proposed action can be approved.
- At least one executor runs and creates an audit trail.
- At least one outcome can be recorded.
- Outcome can create/update evidence.
- VentureState refreshes after outcome.
- Action Center reads canonical backend action state.
- Docker tests pass.
- Existing VentureState guards still pass.

Minimum commands to run:

```bash
docker compose up -d --build backend frontend
docker compose --profile e2e run --rm --no-deps playwright npx playwright test tests/guard.spec.js --config=landing.config.js --project=chromium
docker compose --profile e2e run --rm playwright npx playwright test tests/ecosystem-source-of-truth.spec.js --project=chromium
```

Add and run the new action lifecycle test command once created.

---

## Sprint 2 Goal: Outcome And Benchmark Intelligence

After the execution spine works, build the intelligence loop that learns from real outcomes.

The system must stop treating "generated output" as success.

Success must come from evidence and outcomes:

- Did the user send the outreach?
- Did anyone reply?
- Did the user get a validation insight?
- Did an assumption become stronger or weaker?
- Is this venture moving faster or slower than similar ventures?
- What should change because of the result?

### Task 2.1 - Normalize Outcome Data

Create a canonical outcome taxonomy.

Required outcome categories:

- outreach_sent
- reply_received
- positive_signal
- negative_signal
- no_response
- meeting_booked
- interview_completed
- insight_collected
- assumption_validated
- assumption_invalidated
- evidence_uploaded
- revenue_signal
- partnership_signal
- mentor_feedback_received

Each outcome must include:

- outcome_type
- strength
- confidence
- phase_id
- related_assumption_ids where available
- related_evidence_ids
- source_action_id
- created_at

Acceptance criteria:

- Outcomes are queryable by phase, venture, action, and assumption.
- Outcomes can be used by VentureState.
- Outcomes are not stored only as free text.

### Task 2.2 - Feed Outcomes Back Into VentureState

Update VentureStateService so outcomes affect:

- next_required_action
- blockers
- evidence_summary
- phase readiness
- risk flags
- validation confidence

Examples:

- no_response after outreach should suggest follow-up or alternate segment.
- negative signal should trigger assumption review.
- interview_completed with strong evidence should improve readiness.
- invalidated assumption should create blocker/regeneration action.

Acceptance criteria:

- Recording different outcomes produces different VentureState recommendations.
- VentureState explains why the next action changed.
- Tests prove at least three different outcome paths.

### Task 2.3 - Add Benchmark Model

Create a lightweight benchmark system.

Start simple.

Benchmark dimensions:

- current phase
- venture type
- days since start
- validated evidence count
- outreach attempts
- replies
- interviews
- mentor feedback
- completed actions
- unresolved blockers

Required outputs:

- velocity_status: slow / normal / fast
- evidence_status: weak / developing / strong
- risk_status: low / medium / high
- benchmark_notes
- recommended_intervention

Acceptance criteria:

- Benchmark data is generated from canonical state/outcomes/actions.
- Dashboard can show benchmark status without custom frontend calculation.
- No fake precision. Use broad labels and explainable notes.

### Task 2.4 - Add Outcome Dashboard Surface

Add a compact product-facing surface that shows:

- recent actions
- recorded outcomes
- evidence gained
- current benchmark status
- what changed in the venture path

Rules:

- This is not a marketing dashboard.
- This is not decorative analytics.
- It must help the user decide what to do next.

Acceptance criteria:

- User can see how actions changed state.
- User can see weak/strong evidence areas.
- User can see why the next action is recommended.

---

## Sprint 3 Goal: Real External Integrations

After mocked/controlled execution works, connect real external tools.

Start with one or two high-leverage integrations.

Recommended order:

1. Email/outreach sending
2. Calendar/meeting tracking
3. MicroMentor or mentor platform workflow
4. CRM-style contact tracking

### Task 3.1 - Add External Integration Boundary

Create a clean integration boundary.

Each integration must have:

- provider name
- capability list
- auth status
- action types supported
- dry-run mode
- real execution mode
- execution audit trail
- error handling

Acceptance criteria:

- Executors do not directly call provider APIs from random services/components.
- Provider-specific code is isolated.
- Dry-run and real execution are clearly separated.

### Task 3.2 - Email/Outreach Integration

Implement the first real external sending flow.

Required:

- user approval before sending
- generated message preview
- recipient/contact selection
- send action
- delivery result saved
- follow-up action created if no reply after configured time

Acceptance criteria:

- System never sends without explicit user approval.
- Sent message is stored.
- Send result is stored.
- Follow-up path exists.

### Task 3.3 - Contact And Conversation Memory

Add contact/conversation memory.

Required fields:

- contact name
- contact role
- organization
- source
- related venture/phase
- messages/actions
- replies/outcomes
- sentiment/signal
- next follow-up date

Acceptance criteria:

- Same person is not treated as a new random entity every time.
- Outcomes can be tied to people/conversations.
- VentureState can recommend follow-up or alternate contact.

---

## Sprint 4 Goal: Graduation And Readiness Engine

CEO doc requires that the app knows when a venture is operationally usable, not merely when forms are filled.

Build readiness criteria.

### Task 4.1 - Define Venture Readiness Levels

Create canonical readiness levels:

- IDEA_CAPTURED
- PROBLEM_FRAMED
- MARKET_HYPOTHESIS_READY
- VALIDATION_READY
- VALIDATION_IN_PROGRESS
- EVIDENCE_BACKED
- MENTOR_READY
- PILOT_READY
- LAUNCH_READY
- SCALE_READY

Acceptance criteria:

- Readiness is calculated from VentureState, evidence, outcomes, and phase gates.
- Readiness is not manually assigned by frontend.
- Each readiness level has explicit criteria.

### Task 4.2 - Venture-Type Specific Graduation Criteria

Different venture types need different criteria.

Examples:

- service business
- SaaS/product
- community/social venture
- education/coaching
- marketplace
- local business

For each type, define:

- required evidence
- minimum validation signals
- required assets
- key risks
- graduation blockers

Acceptance criteria:

- VentureState can explain what is missing for the next readiness level.
- Dashboard shows concrete missing criteria.
- Action Center proposes actions to close gaps.

### Task 4.3 - Staleness And Invalidation Lifecycle

Strengthen invalidation logic.

If user changes key answers/evidence:

- affected generated assets become stale
- related assumptions are rechecked
- related proposed actions become stale
- VentureState recomputes
- user gets regeneration/revalidation actions

Acceptance criteria:

- Changing a core answer invalidates dependent artifacts.
- Stale assets are not shown as fresh truth.
- User has a clear path to regenerate or revalidate.

---

## Sprint 5 Goal: Agent Swarm Layer

Once execution, outcomes, integrations, and readiness are stable, add specialized agents.

Do not build this before Sprint 1 and Sprint 2 foundations are stable.

### Task 5.1 - Define Agent Roles

Create specialized agents/services:

- Research Agent
- Validation Agent
- Outreach Agent
- Mentor Matching Agent
- Evidence Agent
- Benchmark Agent
- Venture Coach Agent
- Regeneration Agent

Each agent must:

- read canonical state
- propose actions
- execute only through approved action lifecycle
- write outcomes/evidence/audit trail

Acceptance criteria:

- Agents do not bypass VentureState.
- Agents do not write unstructured hidden truth.
- Agents produce traceable proposals/actions.

### Task 5.2 - Agent Orchestration

Add orchestration rules.

Required:

- which agent acts when
- priority rules
- conflict handling
- blocked action handling
- stale state handling
- user approval boundaries

Acceptance criteria:

- Multiple agents can propose actions without duplicate/conflicting noise.
- System chooses one clear next best action when needed.
- User remains in control of external execution.

---

## Sprint 6 Goal: Human Mentor And Support Loop

CEO doc ecosystem includes external people, not only software.

Add mentor/human feedback as first-class input.

### Task 6.1 - Mentor Feedback Model

Create structured mentor feedback:

- mentor/contact id
- phase_id
- feedback_type
- summary
- recommendations
- risks flagged
- evidence strength
- suggested next action
- confidence

Acceptance criteria:

- Mentor feedback can update evidence and blockers.
- Mentor feedback can change VentureState next action.
- Feedback is tied to venture memory.

### Task 6.2 - Mentor Review Flow

Add flow for sharing venture snapshot with mentor.

Required:

- generated venture snapshot
- evidence summary
- current blockers
- specific questions for mentor
- feedback capture

Acceptance criteria:

- User can create a mentor-ready snapshot.
- Mentor response can be entered/imported.
- System converts feedback into structured state changes.

---

## Long-Term Definition Of CEO-Doc Complete

The app approaches CEO-doc complete only when all of this is true:

- VentureState is the one canonical source of truth.
- User journey is evidence-based, not answer-count-based.
- Every phase has clear validated completion criteria.
- The system proposes real next actions.
- User approves external execution.
- Agents or integrations execute actions.
- Outcomes are recorded.
- Evidence and assumptions update from outcomes.
- Benchmarks detect slow/fast/risky ventures.
- Generated assets become stale when source truth changes.
- Mentor/human feedback enters the same state system.
- Dashboard explains what changed and why.
- Action Center drives real venture movement, not just content generation.

Until then, treat the product as an evolving venture operating system, not a finished ecosystem.

---

## Do Not Do

Do not build a new landing page.

Do not spend this sprint on visual polish.

Do not add a generic AI chat answer as the "executor".

Do not mark mocked external sending as real sending.

Do not bypass VentureState.

Do not count DRAFT_COMPLETE as complete.

Do not use frontend memory as source of truth.

Do not create duplicate action concepts if an existing action model can be safely extended.

---

## Product North Star

The user should feel:

> The platform knows where my venture is, proposes the next real move, helps me execute it, records what happened, and updates the venture path.

That is the next step from app to ecosystem.
