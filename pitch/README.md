# Pitch

Put the final files here before 12:00 PM, Sat 28 Nov:

| File | What |
|---|---|
| [`Swasya_B4ARC_Pitch_Deck.pptx`](Swasya_B4ARC_Pitch_Deck.pptx) | ✅ 13 slides, including prototype parts and the final band concept on the Build4Karnataka template, team B4ARC, speaker notes with timing on every slide |
| [`architecture.png`](architecture.png) | Architecture diagram used on slide 7 |
| `demo-video.md` | Link to the backup demo video (YouTube unlisted or Google Drive) |

## Deck outline (10 minutes)
1. **Problem:** elderly people with chronic illness and dementia in Karnataka. The early signs are missed, and a fall or a night-time wander is found too late.
2. **Who uses it, who pays:**
   - users: the elder and their family;
   - buyers: families, CSR programmes, hospital discharge kits.
3. **Solution:** a phone-free band and a family app, with an AI early warning that says why.
4. **Live demo:** follow [`../docs/09-SUBMISSION.md` §3](../docs/09-SUBMISSION.md#3-demo-script-under-5-minutes).
5. **How the AI works and why:** baseline → lasting change → Isolation Forest ([§4](../docs/09-SUBMISSION.md#4-why-these-ai-methods-jury-question-why-that-model)).
6. **Architecture and data flow:** [`../docs/diagrams/`](../docs/diagrams/).
7. **Hardware:** ESP32 prototype, then the screenless band ([`../hardware/`](../hardware/README.md)).
8. **Cost and viability:** Lite ≈ ₹4,999 + ₹99/month; Care ≈ ₹6,999 ([`../docs/02-FINAL-PRODUCT.md`](../docs/02-FINAL-PRODUCT.md)).
9. **What is real and what is simulated:** [§5](../docs/09-SUBMISSION.md#5-what-is-real-and-what-is-mocked-say-this-to-the-jury).
10. **Next steps:** clinical pilot with Nitte, the 4G eSIM band, and regulatory approvals.

Every claim on a slide should appear in the demo. Know where each number comes from: the costs are estimates in [`02-FINAL-PRODUCT.md`](../docs/02-FINAL-PRODUCT.md), and the detection results are from synthetic personas (`python platform/train.py evaluate`).
