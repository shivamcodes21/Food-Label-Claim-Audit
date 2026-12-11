# Contributions — Food Label Claims Auditor

- **Repository:** https://github.com/shivamcodes21/Food-Label-Claim-Audit
- **Repository Owner:** Shivam (`shivamcodes21`)
- **Contributor:** Atharva Raut (`rautatharva706-create`)
- **Role:** Collaborator — AI, OCR, NLP, and Machine Learning

---

## Development & Contribution Timeline

| Date | Milestone / Activity | Commit Message | Files |
| :--- | :--- | :--- | :--- |
| **16 October 2026** | Image preprocessing pipeline (EXIF rotation, resize, Laplacian blur check, LAB CLAHE) | `Implement image preprocessing pipeline` | `backend/app/services/image_service.py` |
| **27 October 2026** | Structured Gemini Vision extraction and multi-photo label merging | `Add Gemini Vision food label extraction` | `backend/app/services/vision_service.py` |
| **31 October 2026** | OpenAI-compatible Gemini API client with ordered multi-model fallback | `Integrate Gemini API client with model fallback` | `backend/app/services/llm_client.py` |
| **10 November 2026** | Multilingual 3-line AI "Quick take" summaries (`en`, `hi`, `mr`) + rule fallback | `Implement multilingual AI summaries` | `backend/app/services/summary_service.py` |
| **26 November 2026** | Contextual "Ask AI" shopping assistant grounded in profile, report, and chat memory | `Implement contextual Ask AI assistant` | `backend/app/services/assistant_service.py` |
| **5 December 2026** | Gradient Boosting ML training pipeline (`18,000` synthetic samples, `24` features) | `Add Gradient Boosting training pipeline` | `backend/app/ml/train_model.py` |
| **10 December 2026** | Runtime ML health scoring service with drink-aware scaling and formula fallback | `Integrate ML health scoring service` | `backend/app/services/ml_service.py` |
| **11 December 2026** | Trained `GradientBoostingRegressor` model binary and evaluation metadata (`Test R² = 0.9942`) | `Add trained model and metadata` | `backend/app/ml/models/health_score_model.pkl`, `backend/app/ml/models/model_metadata.json` |

---

## Repository Attribution

- **Base Commit (`f5c5183001384220c3319c650751edc5560ca3ca`, 10 November 2026):** Shivam Bulbule (`shivamcodes21`) — `frontend/` and `.gitignore` (preserved intact).
- **Collaborator Commits (16 October 2026 – 11 December 2026):** Atharva Raut (`rautatharva706-create`) — `9` source/model files across AI, OCR, NLP, and Machine Learning, plus `CONTRIBUTIONS.md`.
