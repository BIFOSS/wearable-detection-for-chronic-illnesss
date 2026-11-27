# Data flow

What happens to one reading, from the band to an alert, including the duplicate check.

```mermaid
flowchart LR
  A[Reading on the band] --> B[NN2 line + queue]
  B --> C[POST /api/ingest]
  C --> D{Seen boot+seq?}
  D -- yes --> E[Ignore, still confirm]
  D -- no --> F[Range-check values, store, update hourly rollup]
  F --> G[Engine: baseline + drift + AI]
  G --> H{Lasting change or event?}
  H -- no --> I[Green on dashboard]
  H -- yes --> J[Alert with reason]
  J --> K[App toast + notification]
  E --> L[Band deletes confirmed readings]
  F --> L
```

Renders on GitHub. For the pitch deck, paste the code into mermaid.live and export PNG, or redraw it in draw.io.
