# Campus Lost and Found Backend Design

This draft describes the existing Python and SQLite prototype and proposes the Flask interfaces for the shared app. Use it to coordinate Sections 5.7 and 5.8 with the reporting, student interface, and staff interface owners.

## Database design

```mermaid
erDiagram
    USERS ||--o{ REPORTS : submits
    USERS ||--o{ CLAIMS : files
    USERS o|--o{ CLAIMS : reviews
    USERS ||--o{ HANDOVERS : records
    REPORTS ||--o{ CLAIMS : receives
    REPORTS ||--o| HANDOVERS : has
    CLAIMS ||--o| HANDOVERS : authorizes
```

| Table | Keys and data |
|---|---|
| users | id (primary key), role (student or staff) |
| reports | id (primary key), reporter_id (user), kind (lost or found), title, category, location, item_date |
| claims | id (primary key), found_report_id (report), student_id (user), identifying_detail, status (pending, approved or rejected), optional reviewed_by (staff user) |
| handovers | found_report_id (primary key and report reference), claim_id (unique claim reference), staff_id (staff user), returned_at |

A returned item is identified by the existence of its handover row. The backend inserts that row only for an approved claim, taking the item ID from the claim itself. The primary key on found_report_id enforces one handover per item, including when two staff requests arrive close together.

## Claim and handover sequence

```mermaid
sequenceDiagram
    actor Student
    participant App as Flask app
    participant DB as SQLite
    actor Staff
    Student->>App: Request matches for own lost report
    App->>DB: Find available items by category, location and date
    App-->>Student: Show candidate items
    Student->>App: Submit claim with private identifying detail
    App->>DB: Create pending claim
    Staff->>App: Open claim for review
    App-->>Staff: Show identifying detail
    Staff->>App: Record approval or rejection after verification
    App->>DB: Update pending claim
    alt Claim approved and item unreturned
        Staff->>App: Confirm physical handover
        App->>DB: Insert handover with unique found report ID
        App-->>Staff: Confirm return
    end
```

The sequence diagram shows the planned Flask integration. The database operations are exercised by the current standalone prototype.

## Proposed Flask route contracts

| Method and path | Owner of consuming screen | Behavior |
|---|---|---|
| POST /reports | Reporting | Create a lost or found report from kind, title, category, location, and date. |
| GET /reports/found | Student interface | List available found items with public item fields. |
| GET /reports/lost/<report_id>/matches | Student interface | List candidates for the signed-in student's own lost report. |
| POST /reports/found/<report_id>/claims | Student interface | Create a pending claim using a private identifying detail. |
| GET /staff/claims | Staff interface | List claims for review. |
| GET /staff/claims/<claim_id> | Staff interface | Show claim detail to authorized staff. |
| POST /staff/claims/<claim_id>/review | Staff interface | Approve or reject a pending claim after staff verification. |
| POST /staff/claims/<claim_id>/handover | Staff interface | Record the return for an approved claim when the item remains available. |

For the Flask integration, derive the actor's ID from the signed-in session. Check role and report ownership on the server. Keep private claim details out of public listings. Agree on common category and location values and use YYYY-MM-DD dates so matching works across all screens.

## Prototype verification

Run python lost_found_backend.py. The current demo checks match ordering, staff-only claim review, rejection and pending-claim handling, handover, duplicate prevention, and removal of returned items from suggestions.
