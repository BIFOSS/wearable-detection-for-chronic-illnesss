# User workflow

What a son, daughter or carer does in the app.

```mermaid
flowchart TD
  R[Create account] --> A{Have an invite code?}
  A -- no --> B[Add elder: name, conditions, home, safe zone]
  B --> C[Get device key, pair the band]
  A -- yes --> D[Join with code]
  C --> E[Dashboard]
  D --> E
  E --> F{Alert?}
  F -- SOS --> G[Call elder / 112, see map]
  F -- Red / Watch --> H[Read reasons, call doctor if it lasts]
  H --> I[Mark Useful / False alarm]
  F -- OK --> J[Check trends weekly]
```

Renders on GitHub. For the pitch deck, paste the code into mermaid.live and export PNG, or redraw it in draw.io.
