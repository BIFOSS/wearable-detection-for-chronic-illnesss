# NammaNaadi — Models, Training, Fine-tuning and Plugging In Any Model

Code: [`platform/app/models.py`](../platform/app/models.py) · [`features.py`](../platform/app/features.py) · [`explain.py`](../platform/app/explain.py) · [`train.py`](../platform/train.py). Formulas: [05-FORMULAS-AND-STATISTICS.md](05-FORMULAS-AND-STATISTICS.md).

---

## 1. Three layers, each replaceable

| Layer | Decides | Default | Replace with |
|---|---|---|---|
| **Rules + statistics** | Safety alerts, baseline, drift, NEWS2, pathways | Built in (`engine.py`) | — (kept in every setup: safety never depends on a model) |
| **Anomaly model** | "Is this pattern unusual for this person?" | Isolation Forest, fine-tuned from a population model | **Any model behind an API** (`NN_MODEL=http`) |
| **Explanation** | How the alert is worded for the family | Template | **Claude** (`NN_LLM=claude`) in English or Kannada |

---

## 2. Data pipeline

```text
device upload ─► readings (shard) ─► hourly rollups
                     │
                     ▼
   features.build():  person-normalised features (7 columns, docs/05 B6)
                     │
      ┌──────────────┼───────────────────────────┐
      ▼              ▼                           ▼
 engine (live)   train.py population        train.py export
 per elder       one model for everyone     de-identified CSV for any
                                            external training job
```

Feature set version: `nn-features-1`. A saved model with another version is ignored (no silent mismatch).

---

## 3. Training and fine-tuning the built-in model

| Step | Command / mechanism | What happens |
|---|---|---|
| 1. Population model | `python train.py population` (add `--real-only` in deployment) | Isolation Forest, 200 trees, on the baseline windows of all elders (person-normalised). Saved to `platform/models/population.joblib` with its feature version, row and elder counts |
| 2. Personal fine-tune | Automatic on the next engine run | Copy the population model and **add 50 trees trained on this person's own baseline** (`warm_start`). The flag threshold is re-fitted on that person, so 3 % of *their* normal is the cut-off |
| 3. Daily refresh | Automatic | Personal model rebuilt each day (new baseline window) or as soon as a new population model file appears |
| 4. Feedback tuning | Family taps 👍 Useful / 👎 False alarm on an alert | `sensitivity = clip((useful+2)/(false+2), 0.5, 2)` shifts the AI threshold and yellow-level thresholds. SOS and red rules are never relaxed |
| 5. Evaluate | `python train.py evaluate` | Replays the engine day by day; reports false-alert days per person-week (Wilson 95 % CI) and detection delay against known changes |

The app shows which path ran, e.g. `builtin-isolation-forest+population-finetuned` (Overview ⇒ AI panel).

### Why Isolation Forest for the default
- **No labels needed**: we have very few labelled deteriorations (true for every early-warning project at the start).
- Trains in under a second on a CPU; no GPU or edge AI.
- Handles 7 mixed features and works per person; adding trees is a natural fine-tuning step.
- Supervised models (gradient boosting, temporal CNN/LSTM) come later, once clinician-labelled events exist — plug them in through the API below.

---

## 4. Plug in any model through an API

Set:

```powershell
$env:NN_MODEL = "http"
```

```powershell
$env:NN_MODEL_URL = "https://your-model-host/score"
```

```powershell
$env:NN_MODEL_KEY = "your-secret"
```

Optional: `NN_MODEL_TIMEOUT` (seconds, default 3).

### Request (POST, JSON)
```json
{
  "api_version": "nn-1",
  "feature_version": "nn-features-1",
  "feature_names": ["hr_dev_z", "spo2_dev_z", "temp_dev_z", "log_steps", "log_dist_over_radius", "hour_sin", "hour_cos"],
  "subject": "3f2a9c1d7e0b4a55",
  "sensitivity": 1.0,
  "baseline": [[0.12, -0.3, 0.05, 3.9, 0.01, 0.5, 0.87], "... up to 500 rows of this person's normal"],
  "recent":   [[2.8, -2.6, 0.4, 0.0, 0.0, -0.26, 0.97], "... rows to score"]
}
```
Header: `Authorization: Bearer <NN_MODEL_KEY>`.

### Response
```json
{ "scores": [0.12, 0.81], "flags": [false, true], "model": "my-lstm-ae@2026-12-01" }
```
- `scores`: 0–1, higher = more unusual; one per `recent` row.
- `flags`: true = unusual for this person.
- `model`: name shown in the app.

### Guarantees
| Rule | Why |
|---|---|
| Only person-normalised numbers + a keyed hash ID are sent; no name, phone, location or raw vitals | Privacy (DPDP) |
| Timeout or any error ⇒ the built-in model answers and the app shows "(external API failed: …)" | Safety does not depend on a third party |
| Length check on the response | A broken model can't misalign alerts |
| Rules, NEWS2 and SOS logic stay in the engine | The model can add "unusual" findings, never remove a safety alert |

### Training your own model on our data
```powershell
python train.py export --out dataset.csv --real-only --salt "<secret>"
```
Columns: `subject` (salted hash), `ts`, the 7 features, `device_status`, `label_useful_alert_72h`, `label_false_alarm_72h` (from family feedback). Train anything (LSTM autoencoder as in Arpaia 2022, gradient boosting, temporal CNN), serve it with the contract above, switch `NN_MODEL=http`. **Split by person and time** when you test it (docs/05 C3).

---

## 5. Claude for family-friendly explanations (optional)

| Item | Setting |
|---|---|
| Turn on | `pip install -r requirements-claude.txt`, then `NN_LLM=claude` and Anthropic credentials (`ANTHROPIC_API_KEY`, or `ant auth login`) |
| Model | `NN_LLM_MODEL`, default `claude-opus-5-5` |
| Call | Official `anthropic` Python SDK, Messages API; `effort: low` (short wording task); server-side refusal fallback enabled (`fallbacks: "default"`) |
| Input | Only the findings' titles and numbers, e.g. "[red] Heart-strain pattern: resting pulse +10 bpm…" — no name, location or phone |
| Output | 2–3 calm sentences in English or Kannada: what changed, what to do; call + 112 first for emergencies; never a diagnosis or medicine advice |
| When | Only for yellow / red / SOS states; cached by finding content, so the same alert is never sent twice |
| Failure | Network error, rate limit, refusal or no credentials ⇒ the built-in template message |

The numeric engine makes every decision; Claude only words it. Each Claude call is billed to your Anthropic account — keep it off for demos without a key.

---

## 6. Roadmap for better models

| Stage | Model | Needs |
|---|---|---|
| Now | Rules + statistics + personal Isolation Forest + feedback | Works with no labels |
| Pilot (Nitte) | Supervised condition modules: HF worsening, COPD flare, infection | 100–200 elders, clinician-labelled events, person/time split |
| Care model | ECG AF classifier (on-device R-peaks, cloud classifier), cuffless BP trend | ECG data + home cuff calibration |
| Later | Multi-task model, one shared encoder with pathway heads (idea from Yu et al. 2022) | Larger labelled cohort; external validation |

Every new model goes through: model card, frozen test set, subgroup results, human review, staged rollout, and a kill switch (`NN_MODEL=builtin`).
