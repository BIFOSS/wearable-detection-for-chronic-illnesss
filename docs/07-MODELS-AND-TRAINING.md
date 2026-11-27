# NammaNaadi — Models, Training, Fine-tuning and Plugging In Any Model

Code: [`platform/app/models.py`](../platform/app/models.py) · [`features.py`](../platform/app/features.py) · [`explain.py`](../platform/app/explain.py) · [`train.py`](../platform/train.py). Formulas: [05-FORMULAS-AND-STATISTICS.md](05-FORMULAS-AND-STATISTICS.md).

---

## 1. Three layers, each replaceable

| Layer | Decides | Default | Replace with |
|---|---|---|---|
| **Rules + statistics** | Safety alerts, baseline, drift, NEWS2, pathways | Built in (`engine.py`) | — (kept in every setup: safety never depends on a model) |
| **Anomaly model** | "Is this pattern unusual for this person?" | Isolation Forest, fine-tuned from a population model | **Any model behind an API** (`NN_MODEL=http`) |
| **AI review** | Second opinion on each assessment; can raise green to watch, never lowers | Off | **Gemini** (`NN_LLM=gemini`), fine-tunable on Vertex AI (§5) |
| **Explanation** | How the alert is worded for the family | Template | **Gemini** (`NN_LLM=gemini`) or **Claude** (`NN_LLM=claude`) |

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

## 5. Google Gemini: AI review, family messages and fine-tuning

### 5.1 Who decides what (hybrid design)
| Decision | Made by | Gemini's role |
|---|---|---|
| SOS: fall, SOS button | Band + numeric engine | None. Never waits for Gemini |
| Red: wandering, low oxygen, heart-strain / breathing / infection patterns | Numeric engine | Can disagree in the app, can never lower or cancel |
| Watch (yellow) | Numeric engine **or Gemini** | Can raise a green assessment to watch, when it sees a combination no single rule caught |
| Family message | Gemini (fallback: template) | Writes 2–3 calm sentences, checked for invented numbers |

A language model reading raw numbers can invent findings, so Gemini never gets the last word on safety. It gives a second opinion on numbers the engine has already checked.

### 5.2 How a review works ([`platform/app/ai_review.py`](../platform/app/ai_review.py))
1. **Input, de-identified.** Gemini gets the engine's own output and nothing that identifies the person:
   - the state, the findings and the z-scores against this person's usual values;
   - CUSUM drift, NEWS2, activity ratio and wandering counts;
   - the last 24 hourly medians;
   - age as a 10-year band and the known conditions.

   It gets no name, phone or coordinates.
2. **Structured output.** The answer must match a JSON schema:
   - `risk` green / yellow / red;
   - `confidence` 0–1;
   - `pathway`, one of 9;
   - up to 4 `reasons`, a `family_message`, and up to 3 `check_next` items.
3. **Grounding check.** Every number in a reason must appear in the input; rounding is allowed, as are 0–24 counts for hours, days and nights. A reason with an invented number is dropped. A review with no grounded reason cannot raise anything, and the app shows how many reasons were removed.
4. **Hybrid rule.** Gemini raises the assessment to watch only when all of these hold:
   - the engine said green;
   - the person has a baseline;
   - the review describes the current picture;
   - Gemini's risk is yellow or red with confidence ≥ `NN_GEMINI_MIN_CONFIDENCE` (0.7).

   Even then the result is watch, never red.
5. **Cost and timing.**
   - Gemini runs on its own threads, never on the alert path.
   - At most one request per person every 30 min, and only when the picture changes (state, findings, z rounded to 0.5), or every 6 h.
   - The 30-minute wait does not apply when the engine state gets worse.
6. **Failure.** No package, no key, a timeout, a quota limit, a blocked answer or invalid JSON all lead to the same result: engine only, plus the template message.

### 5.3 Turning it on

**OpenRouter (one key, many models; no extra package).** In `platform/.env`: `NN_LLM=openrouter`, `OPENROUTER_API_KEY=<your key>` and optionally `OPENROUTER_MODEL` (default `anthropic/claude-haiku-5.5`, any model with structured outputs). Requests ask OpenRouter to use only providers that do not store or train on the data. The review, grounding check and hybrid rule are the same as below.

**Google Gemini directly.**
```powershell
.venv\Scripts\python -m pip install -r requirements-gemini.txt
```
Then in `platform/.env` (never in code or git): `NN_LLM=gemini` and `GEMINI_API_KEY=<your key from Google AI Studio>`.

| Setting | Default | Meaning |
|---|---|---|
| `NN_GEMINI_MODEL` | `gemini-3.8-flash` | Stable model for reviews and messages |
| `NN_GEMINI_THINKING` | `low` | `minimal` / `low` / `medium` / `high` |
| `NN_GEMINI_REVIEW` | `1` | `0` = messages only, no second opinion |
| `NN_GEMINI_MIN_CONFIDENCE` | `0.7` | Needed before Gemini can raise to watch |

### 5.4 Fine-tuning
Two levels; the first works with only the API key.

**a) Per-person tuning with the API key (live).**
- Every request carries this person's past alerts and the family's verdict (useful or false alarm), plus their feedback sensitivity.
- Gemini is told to be more careful with patterns the family called false alarms, and more sensitive to ones they found useful.
- Each person's reviews adapt from their first piece of feedback, with no training job.

**b) Supervised fine-tuning of Gemini weights on Vertex AI.** Google offers weight tuning for Gemini on Vertex AI only, which needs a Google Cloud project with billing, not just an API key.
```powershell
.venv\Scripts\python train.py gemini-dataset
```
This writes `data/gemini_train.jsonl` and `data/gemini_val.jsonl` in the Vertex format (`systemInstruction` + `user` / `model` turns). The user turn is byte-for-byte the live review prompt, so a tuned model sees in production exactly what it saw in training.
- **Labels, real elders:** family feedback on alerts in the next 12 h (useful means watch or red; false alarm means green).
- **Labels, synthetic personas:** their known story.
- **Ambiguous windows are skipped:** after the change starts but before any evidence shows.
- Every target reason passes the same grounding check.
- 80/20 train/validation split.

Upload both files to a Cloud Storage bucket. Then set `NN_GEMINI_VERTEX=1`, `GOOGLE_CLOUD_PROJECT` and `GOOGLE_CLOUD_LOCATION`, and sign in with `gcloud auth application-default login`:
```powershell
.venv\Scripts\python train.py gemini-tune --train-uri gs://<bucket>/gemini_train.jsonl --val-uri gs://<bucket>/gemini_val.jsonl
```
```powershell
.venv\Scripts\python train.py gemini-status --job <job name>
```
When the job finishes, put the printed `NN_GEMINI_TUNED_MODEL=...` in `platform/.env`; reviews then use the tuned model. Base model: `NN_GEMINI_TUNE_BASE` (default `gemini-2.5-flash`). Check Google's current list of tunable models before you start.

Measure any model, base or tuned, on the held-out file:
```powershell
.venv\Scripts\python train.py gemini-eval
```
It reports the share of correct risk levels with a 95% Wilson interval, a confusion table and the grounding rate.

**Honest limits.**
- The demo dataset is about 160 examples from 3 synthetic personas. That is enough to check the pipeline end to end, not to claim clinical accuracy.
- Real tuning needs consented data from real elders, labelled by family feedback and clinicians (the Nitte pilot).

---

## 6. Claude for family-friendly explanations (optional alternative)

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

## 7. Roadmap for better models

| Stage | Model | Needs |
|---|---|---|
| Now | Rules + statistics + personal Isolation Forest + feedback | Works with no labels |
| Pilot (Nitte) | Supervised condition modules: HF worsening, COPD flare, infection | 100–200 elders, clinician-labelled events, person/time split |
| Care model | ECG AF classifier (on-device R-peaks, cloud classifier), cuffless BP trend | ECG data + home cuff calibration |
| Later | Multi-task model, one shared encoder with pathway heads (idea from Yu et al. 2022) | Larger labelled cohort; external validation |

Every new model goes through: model card, frozen test set, subgroup results, human review, staged rollout, and a kill switch (`NN_MODEL=builtin`).
