# Kitchen Protocol v2 - System Architecture

```mermaid
flowchart TB
    subgraph HUMAN["👨‍🍳 HUMAN (Iterator)"]
        direction LR
        H1[/"Review Options"/]
        H2[/"Choose A/B/C"/]
        H3[/"Record Why"/]
    end

    subgraph INTAKE["📥 INTAKE"]
        T1[New Request] --> T2{Route}
        T2 --> |"P0 FIRE"| P0[🔴 Drop Everything]
        T2 --> |"P1 Urgent"| P1[🟠 Next in Queue]
        T2 --> |"P2 Normal"| P2[🟡 Standard FIFO]
        T2 --> |"P3 Background"| P3[🟢 When Idle]
    end

    subgraph KITCHEN["🍳 THE KITCHEN"]
        direction TB

        subgraph STATIONS["Station Brigade"]
            direction LR
            EXP["🎯 Expeditor<br/>(Orchestration)"]
            GRILL["🔥 Grill<br/>(Core Dev)"]
            SAUCE["🥘 Saucier<br/>(Integration)"]
            GARDE["🥗 Garde Manger<br/>(Research)"]
            PASTRY["🧁 Pastry<br/>(Polish/UX)"]
        end

        subgraph WORKERS["⚡ Workers (Execute)"]
            W1["Worker 1<br/>💓"]
            W2["Worker 2<br/>💓"]
            W3["Worker 3<br/>💓"]
        end

        subgraph THINKERS["🧠 Thinkers (Deliberate)"]
            TH1["Proposer"]
            TH2["Critic"]
            TH3["Resolver"]
        end
    end

    subgraph WINDOW["📤 THE PASS (Cross-Station)"]
        PASS1["needs/have files"]
        PASS2["Dependency polling"]
    end

    subgraph OUTPUTS["🍽️ PLATES"]
        SUCCESS["✅ Success"]
        FAILED["❌ Failed"]
    end

    subgraph MONITORING["🔍 MONITORING"]
        direction LR
        DASH["📊 Dashboard<br/>(Live Status)"]
        HI["🔍 Health Inspector<br/>(Thresholds)"]
        HB["💓 Heartbeats<br/>(Worker Health)"]
    end

    subgraph LEARNING["📚 LEARNING LOOP"]
        direction TB
        DEC["📝 Decisions DB<br/>(Never Skip!)"]
        PAT["🧬 Patterns DB<br/>(Cross-Station)"]
        AUD["📋 Audit DB<br/>(Occurrences)"]
    end

    subgraph THRESHOLDS["⏱️ ABORT CONDITIONS"]
        direction LR
        TH_TIME["Time: 10min"]
        TH_COST["Cost: $0.50"]
        TH_TURN["Turns: 20"]
        TH_RETRY["Retries: 3"]
    end

    %% Main Flow
    T1 --> INTAKE
    P0 & P1 & P2 & P3 --> EXP
    EXP --> STATIONS

    %% Thinker-Human Loop (ITERATION BOUNDARY)
    THINKERS --> |"Options A,B,C"| H1
    H1 --> H2
    H2 --> H3
    H3 --> |"Decision Recorded"| DEC
    H2 --> |"Execute"| WORKERS

    %% Station Flow
    GRILL <--> WINDOW
    SAUCE <--> WINDOW
    GARDE <--> WINDOW
    PASTRY <--> WINDOW

    %% Output
    WORKERS --> |"Complete"| SUCCESS
    WORKERS --> |"Fail"| FAILED

    %% Monitoring connections
    WORKERS -.-> HB
    HB -.-> HI
    HI -.-> |"Violations"| FAILED
    DASH -.-> KITCHEN

    %% Learning connections
    SUCCESS --> PAT
    FAILED --> PAT
    PAT -.-> |"Relevant patterns"| THINKERS
    AUD -.-> |"2nd, 3rd occurrence"| HI

    %% Threshold checks
    THRESHOLDS -.-> HI

    %% Styling
    classDef human fill:#e1f5fe,stroke:#01579b,stroke-width:3px
    classDef station fill:#fff3e0,stroke:#e65100,stroke-width:2px
    classDef worker fill:#e8f5e9,stroke:#2e7d32,stroke-width:2px
    classDef thinker fill:#f3e5f5,stroke:#7b1fa2,stroke-width:2px
    classDef output fill:#fce4ec,stroke:#c2185b,stroke-width:2px
    classDef monitor fill:#e0f2f1,stroke:#00695c,stroke-width:2px
    classDef learning fill:#fff8e1,stroke:#f57f17,stroke-width:2px

    class H1,H2,H3 human
    class EXP,GRILL,SAUCE,GARDE,PASTRY station
    class W1,W2,W3 worker
    class TH1,TH2,TH3 thinker
    class SUCCESS,FAILED output
    class DASH,HI,HB monitor
    class DEC,PAT,AUD learning
```

## Key Flows

### 1️⃣ Request → Execution
```
Request → Route by Priority → Station → Thinkers propose → HUMAN CHOOSES → Workers execute → Plate
```

### 2️⃣ Iteration Boundary (NEVER SKIP)
```
Thinkers: "Here's A, B, C"
Human: "Let's discuss B vs C... Go with B because X"
System: Records decision with reasoning
Workers: Execute B
```

### 3️⃣ Cross-Station Collaboration
```
Grill needs research → writes passes/need-garde-manger-api-docs.md
Garde Manger picks up → writes passes/have-api-docs.md
Grill polls → finds have-* → continues
```

### 4️⃣ Health Inspector Loop
```
Every 30s: Check heartbeats, thresholds, deadlocks
Violation? → Warn or Abort
Stale worker? → Terminate
Deadlock? → Break tie (oldest wins)
```

### 5️⃣ Learning Loop
```
Decision recorded → Patterns extracted → Future thinkers query patterns → Better proposals
```

## Trust Ladder

| Level | Human Reviews | Trigger |
|-------|--------------|---------|
| 🔴 Level 0 | Everything | New system |
| 🟠 Level 1 | P1+ only | <5% failures |
| 🟡 Level 2 | P0 only | <2% failures |
| 🟢 Level 3 | Exceptions | <1% failures |

**Current: Level 0** - Human reviews all iteration boundaries.
