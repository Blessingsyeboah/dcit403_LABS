# Lab 8: Chop bar food delivery, architectural design

## 1. Functionalities and coupling

| Functionality | Menu | Stock | Orders | Riders |
|---|---|---|---|---|
| F1 Take order | R | | W | |
| F2 Check menu | R | | | |
| F3 Check stock | | R/W | | |
| F4 Estimate preparation time | R | | R | |
| F5 Assign rider | | | R | R/W |
| F6 Track delivery | | | R/W | R |
| F7 Handle complaint | | | R | |

## 2. Agent types

| Agent | Functionalities | Why they belong together |
|---|---|---|
| Order Agent | F1, F2, F3, F7 | All happen in the customer conversation and share the menu, stock and order record (high cohesion). |
| Kitchen Agent | F4 | Depends on kitchen workload, which nothing else uses (low coupling). |
| Dispatch Agent | F5, F6 | Both use the riders data and run after the order is accepted. |

Each functionality belongs to exactly one agent. The orders store is shared, so only the Order Agent changes an order's status; the others report back by message.

## 3. Architecture (system overview)

```mermaid
flowchart LR
  Customer([Customer])
  Staff([Kitchen staff])
  Rider([Rider])
  subgraph System
    OA[Order Agent]
    KA[Kitchen Agent]
    DA[Dispatch Agent]
  end
  T1{{check_menu and check_stock}}
  T2{{estimate_minutes, uses the model}}
  T3{{assign_rider and track_delivery}}
  Menu[(Menu)]
  Stock[(Stock)]
  Orders[(Orders)]
  Riders[(Riders)]

  Customer <-->|order, complaint, updates| OA
  OA <-->|request and inform| KA
  OA <-->|request, inform, failure| DA
  KA <-->|cooking ticket, food ready| Staff
  DA <-->|job offer, accept or refuse| Rider
  OA --- T1
  KA --- T2
  DA --- T3
  T1 --- Menu
  T1 --- Stock
  OA --- Orders
  DA --- Orders
  T3 --- Riders
```

## 4. Agent descriptors

| Field | Order Agent | Kitchen Agent | Dispatch Agent |
|---|---|---|---|
| Name | OrderAgent | KitchenAgent | DispatchAgent |
| Description | Takes and checks orders, updates the customer, records complaints | Estimates preparation time and tickets the kitchen | Finds a free rider and follows the delivery |
| Goals | Correct orders, informed customers | Realistic time estimates | Every ready order gets a rider |
| Percepts | Customer order and complaint, replies from other agents | Preparation request, food-ready notice | Dispatch request, rider accept or refuse, delivery status |
| Actions | Accept, refuse, propose an alternative, reserve stock, send updates | Estimate minutes, send cooking ticket | Offer job to rider, assign, report failure |
| Data used | Menu, stock, orders | Menu, orders, kitchen queue | Riders, orders |
| Interactions | Customer, Kitchen Agent, Dispatch Agent | Order Agent, kitchen staff | Order Agent, riders |
| Cardinality | 1 | 1 | 1 (could be 2 or more) |

## 5. Interaction diagrams (AUML, drawn in Mermaid)

### (a) Successful order, up to rider assignment

```mermaid
sequenceDiagram
  participant C as Customer
  participant O as OrderAgent
  participant K as KitchenAgent
  participant S as KitchenStaff
  participant D as DispatchAgent
  participant R as Rider
  C->>O: request: order items
  O-->>C: accept: order accepted and total
  O->>K: request: prepare items
  K->>S: request: cook items
  S-->>K: accept: ticket received
  K-->>O: inform: estimated minutes
  O-->>C: inform: estimated time
  S-->>K: inform: food ready
  K-->>O: inform: food ready
  O->>D: request: assign rider
  D->>R: propose: delivery job
  R-->>D: accept: job
  D-->>O: inform: rider assigned
  O-->>C: inform: rider name
```

### (b) Failure protocol: item unavailable or no free rider

```mermaid
sequenceDiagram
  participant C as Customer
  participant O as OrderAgent
  participant D as DispatchAgent
  participant R as Rider
  C->>O: request: order items
  alt item unavailable
    O-->>C: refuse: item not available
    opt another item is in stock
      O->>C: propose: alternative item
    end
  else item available
    O-->>C: accept: order accepted
    O->>D: request: assign rider
    loop up to 3 riders, until one accepts
      D->>R: request: can you deliver?
      R-->>D: refuse: busy
    end
    alt a rider accepted
      R-->>D: accept: job
      D-->>O: inform: rider assigned
    else no rider free
      D-->>O: failure: no rider after 3 tries
      O-->>C: inform: wait or cancel
    end
  end
```
Kitchen steps are left out of (b) because they are the same as in (a).

## 6. Generated diagram compared with diagram (a)

The generated diagram (`evidence/generated_sequence.md`) differs from the design:

| Difference | Which is right? |
|---|---|
| Kitchen staff never reply: there is no "ticket received" or "food ready" message. | The design. |
| The rider is requested straight after the time estimate, not when the food is ready. A rider could arrive too early. | The design. The code should wait for a "food ready" message. |
| The job is sent to the rider as `request`; the design says `propose`. The rider can refuse, so both work, but they should match. | Change one of them: `propose` describes an offer the rider may turn down. |
| Menu and stock checks do not appear. | Both are fine: they are function calls inside the Order Agent, not messages between agents. |
| Delivery tracking (F6) is not in the code. | A gap in the code. Diagram (a) stops at rider assignment, so it does not show it. |
