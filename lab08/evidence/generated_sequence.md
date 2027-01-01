```mermaid
sequenceDiagram
    participant Customer as Customer
    participant OrderAgent as OrderAgent
    participant KitchenAgent as KitchenAgent
    participant KitchenStaff as KitchenStaff
    participant DispatchAgent as DispatchAgent
    participant Rider as Rider
    Customer->>OrderAgent: request: Order 2 x jollof rice
    OrderAgent-->>Customer: accept: Order accepted, total GHS 70
    OrderAgent->>KitchenAgent: request: Prepare 2 x jollof rice
    KitchenAgent->>KitchenStaff: request: Cook 2 x jollof rice
    KitchenAgent-->>OrderAgent: inform: Ready in 20 minutes
    OrderAgent-->>Customer: inform: Your food will be ready in about 20 minutes
    OrderAgent->>DispatchAgent: request: Assign a rider
    DispatchAgent->>Rider: request: Kojo, can you deliver?
    Rider-->>DispatchAgent: accept: Kojo accepts
    DispatchAgent-->>OrderAgent: inform: Kojo assigned
    OrderAgent-->>Customer: inform: Kojo will deliver your order
```
