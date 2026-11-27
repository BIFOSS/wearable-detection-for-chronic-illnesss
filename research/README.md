# Research and credits

The papers and reference projects we read are cited below with links. Their files are not stored in this repository because of copyright.

## Papers
| Source | What we used |
|---|---|
| Arpaia P. et al. (2022). Soft Transducer for Patient's Vitals Telemonitoring with Deep Learning-Based Personalized Anomaly Detection. *Sensors* 22(2):536. [doi:10.3390/s22020536](https://doi.org/10.3390/s22020536) | Personal, unsupervised anomaly detection on HR / SpO2 / BP with a cloud database (accuracy 0.93, TPR 0.94, AUC 0.81; 5 people, 30 days) |
| Jafleh E. A. et al. (2024). The Role of Wearable Devices in Chronic Disease Monitoring and Patient Care. *Cureus* 16(9): e68921. [doi:10.7759/cureus.68921](https://doi.org/10.7759/cureus.68921) | AF notification concordance, SpO2 telemonitoring adherence, seizure-detection sensitivity |
| Yu S. et al. (2022). Wearable Sensor-Based Chronic Condition Severity Assessment: An Adversarial Attention-Based Deep Multisource Multitask Learning Approach. *MIS Quarterly* 46(3). [doi:10.25300/MISQ/2022/15763](https://doi.org/10.25300/MISQ/2022/15763) | One shared feature set with separate condition "heads" |
| Shi X. et al. (2025). Wearable smart sensors integration with AI and machine learning for tracking human health. *Biosensors and Bioelectronics: X* 27:100711 | Future sweat / glucose sensing roadmap |
| Khan A. J. M. O. R. et al. Real-Time Predictive Health Monitoring Using AI-Driven Wearable Sensors. *IJFMR* | Reported accuracies (cited with caution: lower-tier journal) |
| Royal College of Physicians (2017). National Early Warning Score (NEWS) 2 | Simplified early-warning score (pulse + SpO2) |
| Liu F. T., Ting K. M., Zhou Z.-H. (2008). Isolation Forest. *ICDM* | Anomaly model |

## Reference projects (ideas only, no code copied)
| Project | Licence | Idea we used |
|---|---|---|
| [AnomalyDetect](https://github.com/gireeshkbogu/AnomalyDetect) | MIT | Resting pulse = pulse with < 2 steps in 12 min; lagged baseline; green / yellow / red alert levels |
| [H-Watch (ETH PBL)](https://github.com/ETH-PBL/H-Watch) | GPL-3.0 | Multi-sensor wrist architecture, cellular to cloud, memory LCD |
| [Weizhena/Deep-Research-skills](https://github.com/Weizhena/Deep-Research-skills) | MIT | Research structure: outline, fields per item, report |
| [hardikpandya/stop-slop](https://github.com/hardikpandya/stop-slop) | — | Writing rules for the app text |

## Event material
Build4Karnataka Mangaluru Ed. 02, PS 2 "Wearable-Based Early Warning System" (partner: Nitte Pharma Innovation Centre), and the Build guide (tips for PS 2, judging criteria, submission checklist).

## Open-source software used
FastAPI, Uvicorn, Pydantic, NumPy, scikit-learn, joblib, Chart.js, Leaflet + OpenStreetMap, Plus Jakarta Sans and Noto fonts (Google Fonts), Arduino libraries (MPU6050_light, TinyGPSPlus, OneWire, DallasTemperature, U8g2, AltSoftSerial), BenchTwin simulator, optional Anthropic Claude API.
