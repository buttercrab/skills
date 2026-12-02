> Legacy Agent Mail gateway runtime documentation. This is not the native-subagent responsive coordinator. Any `$front-agent-orchestration` examples describe the retired entrypoint; use `../OPERATIONS.md` and the preserved CLI for maintenance. Align helpers are in `../../../legacy/align-work/` relative to this reference directory.

# Examples

A `text transcript` block is one command followed by what it prints. `"$FRONT_AGENT"` stands for the launcher path and `/repo` for the project root. `TestStartupExamplesAreCLIOutput` runs every transcript in order against the in-process mailbox and fails when the output differs or an identity is one the Agent Mail server cannot generate.

## Good Main Startup

```text transcript
"$FRONT_AGENT" main --root "/repo"
Detached pairing waiter PID: 48213
Pairing waiter log: /repo/.front-agent/steady-path-4f1c9a2e.wait-ready.log
Main identity: steady-path-4f1c9a2e

Open the gateway session and say:

$front-agent-orchestration gateway steady-path-4f1c9a2e --root "/repo"

Pairing waiter is detached; gateway should pair without another main-side command.
Check until pairing_state is paired:
"$FRONT_AGENT" state --identity steady-path-4f1c9a2e --root "/repo"
Then main should run:
"$FRONT_AGENT" listen --identity steady-path-4f1c9a2e --root "/repo"
```

Good because main starts the waiter, gives gateway the tokenless command, and listens as soon as `state` reports the pairing.

## Good Gateway Startup

```text transcript
"$FRONT_AGENT" gateway steady-path-4f1c9a2e --root "/repo"
Main pairing waiter PID: 48213
Gateway identity: clear-river-0b7d3e65
Waiting for main acknowledgement...
Paired with main identity: steady-path-4f1c9a2e
Gateway is paired and ready for human input.
At the start of each human-facing turn, drain pending main messages with:
"$FRONT_AGENT" listen --timeout 0 --identity clear-river-0b7d3e65 --root "/repo"
```

Gateway should return to the human after pairing.

## Good Gateway Work Message

```yaml
method: work
from_role: gateway
to_role: main
summary: "Add in-app failure notifications."
human_confirmed: true
original_request: "Add in-app failure notifications and persist them until dismissed."
work_authority:
  schema_version: work_authority/v2
  work_id: 11111111-1111-4111-8111-111111111111
  sequence: 0
  original_request_sha256: c79a225b1c79d4b598fbe5cd581073a8bce176236d733cbabb25035ba9abe59c
  alignment_mode: none
  gateway_classification: none
  repository_root: /repo
  packet_binding: null
requirements:
  - "Show an in-app notification when a background job fails."
  - "Persist unread notifications until dismissed."
constraints:
  - "Do not add email or mobile push."
acceptance_criteria:
  - "Focused tests cover failure notifications."
```

Good because the human-approved task is explicit, scoped, and carries enough repo-aware context for main to orchestrate work.

## Good Main Question

```yaml
method: question
from_role: main
to_role: gateway
summary: "Choose invalid input behavior."
question: "Should invalid input be rejected inline or accepted with a warning?"
```

Good because main asks the human through gateway instead of asking directly in the main session.

There is no automatic timeout decision. Gateway must obtain an explicit human answer.

## Good Gateway Answer

```yaml
method: answer
from_role: gateway
to_role: main
summary: "Invalid input decision confirmed."
human_confirmed: true
answer: "Reject invalid input inline."
```

Send with `--responds-to <question-id>`. Good because the answer is approved by the human and tied to exactly one main question.

## Good Main Update

```yaml
method: update
from_role: main
to_role: gateway
summary: "Implementation complete."
status: complete
work_authority:
  schema_version: work_authority/v2
  work_id: 11111111-1111-4111-8111-111111111111
  sequence: 3
  original_request_sha256: c79a225b1c79d4b598fbe5cd581073a8bce176236d733cbabb25035ba9abe59c
  alignment_mode: none
  gateway_classification: none
  repository_root: /repo
  packet_binding: null
result: "Added failure notifications and focused tests."
tests:
  - "npm test -- notification-panel"
```

Good because gateway can relay the useful result without exposing raw implementation chatter.

`complete`, `failed`, and `cancelled` are terminal statuses. `accepted`, `progress`, and `blocked` are nonterminal.

## Bad Competing Listener

```text
"$FRONT_AGENT" listen --identity steady-path-4f1c9a2e --root "/repo"
"$FRONT_AGENT" listen --identity steady-path-4f1c9a2e --root "/repo"
```

Bad because each identity has a single listener owner. The second command should fail clearly.

## Bad Gateway Work Without Approval

```yaml
method: work
from_role: gateway
to_role: main
summary: "Start work."
requirements:
  - "Do the thing."
```

Bad because gateway-originated messages require `human_confirmed: true`.

## Bad Forged None Mode

```yaml
method: work
from_role: gateway
to_role: main
summary: "Run the existing approved packet."
human_confirmed: true
original_request: "Use $align-work and resume .planning/release."
work_authority:
  schema_version: work_authority/v2
  work_id: 22222222-2222-4222-8222-222222222222
  sequence: 0
  original_request_sha256: 451cd2d24ed42fdc4841517151d0e5163694d5fdcc96b1aae3c4a6d5b7891014
  alignment_mode: none
  gateway_classification: none
  repository_root: /repo
  packet_binding: null
```

Bad because Main's independent classification detects explicit Align activation or an existing packet and rejects the disagreement before work begins.
