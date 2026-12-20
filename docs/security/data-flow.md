# Data flow

```mermaid
flowchart LR
  subgraph your machine
    AG[agent] <-- stdio --> LB[leafbaton]
    LB <--> ST[(state)]
    LB <--> VA[(vault)]
  end
  AG <-- network --> MP[model provider]
```

Leafbaton talks only to the local agent process and local files. The network link belongs to the agent. Anything Leafbaton returns (context, search results, notes) becomes part of what the agent may send to its provider.
