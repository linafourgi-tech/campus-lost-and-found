# Campus Lost and Found Backend Design

## 5.7 Software Design

The Flask blueprint handles HTTP requests and delegates workflow decisions to `CampusLostAndFound`. The service verifies roles and controls claim review and handover.

### Class diagram

```mermaid
classDiagram
    class CampusLostAndFound {
        +suggest_matches(student_id, lost_report_id)
        +submit_claim(student_id, found_report_id, detail)
        +review_claim(staff_id, claim_id, verified)
        +record_handover(staff_id, claim_id)
    }
    class ReportRepository {
        +find_lost_report(student_id, report_id)
        +match_candidates(lost)
        +available_items()
    }
    class SQLiteConnection
    CampusLostAndFound *-- ReportRepository
    CampusLostAndFound --> SQLiteConnection : claim and handover operations
    ReportRepository --> SQLiteConnection : report queries
```

### Claim state machine

```mermaid
stateDiagram-v2
    [*] --> Pending : Student submits claim
    Pending --> Approved : Staff verifies ownership
    Pending --> Rejected : Staff rejects claim
    Approved --> Returned : Staff records handover
    Rejected --> [*]
    Returned --> [*]
```

The diagram follows the claim that results in a return. SQLite stores `pending`, `approved`, and `rejected` on the claim. The handover row records the return separately.

### Implemented design patterns

| Pattern | Implementation | Why |
|---|---|---|
| Repository | `ReportRepository` supplies lost reports, candidate matches, and available items. | Flask and the matching service reuse report queries through named methods. |
| Strategy | `CampusLostAndFound` accepts a ranking function. The default prioritizes location, then date distance, then item ID. | The team can change candidate ranking without changing the Flask route or report queries. |

### Component diagram

```mermaid
flowchart TD
    UI["Student and staff screens"] --> API["Flask JSON routes"]
    API --> Service["CampusLostAndFound service"]
    API --> Repo["ReportRepository"]
    Service --> Repo
    Service --> DB["SQLite"]
    Repo --> DB
```

### Deployment diagram

```mermaid
flowchart LR
    Browser["Student or staff browser"] -->|HTTP for local demo| Host["Computer running Flask"]
    Host -->|Local file access| File["SQLite database on the same computer"]
```

## 5.8 Technical Architecture

The application uses three layers. The planned browser screens display forms and results. Flask validates session identity, roles, and JSON and invokes the Python workflow. SQLite persists reports, claims, and handovers using foreign keys and transactional writes. Python and Flask provide a small web stack the team can run locally. SQLite avoids a separate database server for the single-instance demo.

### Architecture diagram

```mermaid
flowchart TD
    Presentation["Presentation layer browser screens"] -->|HTTP and JSON| Application["Application layer Flask and Python workflow"]
    Application -->|SQL| Data["Data layer SQLite"]
```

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

The sequence shows the implemented backend routes and their planned use by the student and staff screens.

## Flask route contracts

| Method and path | Owner of consuming screen | Behavior |
|---|---|---|
| POST /reports | Reporting | Planned integration owned by the reporting teammate. Create a report from kind, title, category, location, and date. |
| GET /reports/found | Student interface | List available found items with public item fields. |
| GET /reports/lost/<report_id>/matches | Student interface | List candidates for the signed-in student's own lost report. |
| POST /reports/found/<report_id>/claims | Student interface | Create a pending claim using a private identifying detail. |
| GET /staff/claims | Staff interface | List claims for review. |
| GET /staff/claims/<claim_id> | Staff interface | Show claim detail to authorized staff. |
| POST /staff/claims/<claim_id>/review | Staff interface | Approve or reject a pending claim after staff verification. |
| POST /staff/claims/<claim_id>/handover | Staff interface | Record the return for an approved claim when the item remains available. |

The login integration should derive the actor's ID from the signed-in session. Check role and report ownership on the server. Keep private claim details out of public listings. Agree on common category and location values and use YYYY-MM-DD dates so matching works across all screens.

## Prototype verification

Run python lost_found_backend.py. The current demo checks match ordering, staff-only claim review, rejection and pending-claim handling, handover, duplicate prevention, and removal of returned items from suggestions.

## Security and data privacy

The implemented endpoints get the user ID from the session and check the database role. Students can request matches only for their own lost reports. Public item responses contain item fields only. Authorized staff can read identifying details on individual claims. The login integration must set the session only after authenticating the user and configure a secret key.

For the class demo, use fictional users and item details. For real campus use, the university would need to define the purpose, access permissions, and retention period for personal data and review the handling of ownership details under KVKK before launch.
