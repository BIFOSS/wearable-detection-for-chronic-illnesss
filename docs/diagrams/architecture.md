# System architecture

The parts of NammaNaadi and how they connect: band, server, family app.

```mermaid
flowchart LR
  subgraph Band["Wrist band (ESP32 / Uno)"]
    S[Sensors: pulse, SpO2, skin temp, motion, compass, GPS] --> F[Firmware rules: fall, SOS, safe zone, dead reckoning]
    F --> Q[Reading queue: boot id + seq]
  end
  F -- SMS / call --> Fam[Family phones]
  Q -- Wi-Fi batch / SIM800L / BenchTwin bridge --> API
  subgraph Server["NammaNaadi server (FastAPI)"]
    API[Ingest: validate, de-duplicate, rate limit] --> DB[(Sharded database: global + shards)]
    DB --> ENG[AI engine: baseline, CUSUM, NEWS2, Isolation Forest, pathways]
    ENG --> AL[Alerts with reasons]
  end
  AL --> APP[Family app: 8 languages, phone + laptop]
  AL -. optional .-> SMSGW[SMS / WhatsApp gateway]
```

Renders on GitHub. For the pitch deck, paste the code into mermaid.live and export PNG, or redraw it in draw.io.
