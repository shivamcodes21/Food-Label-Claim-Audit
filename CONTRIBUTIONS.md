# Contributions — Food Label Claims Auditor

- **Repository:** https://github.com/shivamcodes21/Food-Label-Claim-Audit
- **Repository Owner:** Shivam (`shivamcodes21`)
- **Contributor:** Atharva Raut (`rautatharva706-create`)
- **Role:** Collaborator — AI, OCR, NLP, and Machine Learning
-**Contributor:**  Reshma Dattatray Khomane
-**Role:** Backend Architecture, ML Scoring & Database
-**Technologies:**  FastAPI, Scikit-learn, MongoDB, ReportLab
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


## Reshma Dattatray Khomane — Individual Contribution
### Development & Contribution Timeline

| Date | Milestone / Activity | Suggested Commit Message | Files |
| :--- | :--- | :--- | :--- |
| **17 October 2026** | FastAPI backend architecture and application configuration | `Set up FastAPI backend architecture` | `backend/app/main.py`, `backend/app/config.py` |
| **20 October 2026** | MongoDB database connection and configuration | `Configure MongoDB database integration` | `backend/app/database.py` |
| **23 October 2026** | Authentication and security API integration | `Implement backend authentication and security` | `backend/app/security.py`, `backend/app/routes/auth.py` |
| **29 October 2026** | User management API development | `Develop user management API endpoints` | `backend/app/routes/users.py` |
| **3 November 2026** | Product management API integration | `Implement product management backend APIs` | `backend/app/routes/products.py` |
| **7 November 2026** | Food-label scan processing API integration | `Integrate food label scanning API` | `backend/app/routes/scans.py` |
| **13 November 2026** | Nutritional analysis and risk-scoring service integration | `Integrate nutrition and risk scoring services` | `backend/app/services/nutrition_service.py`, `backend/app/services/risk_service.py` |
| **18 November 2026** | Scikit-learn ML scoring service integration | `Develop backend ML scoring integration` | `backend/app/services/ml_service.py` |
| **21 November 2026** | PDF report generation using ReportLab | `Implement audit report generation` | `backend/app/services/pdf_service.py` |
| **24 November 2026** | Backend API and service integration review | `Integrate and review backend services` | `backend/app/main.py`, `backend/app/database.py` |
| **10 December 2026** | Final backend integration and testing of FastAPI endpoints, MongoDB connectivity, ML scoring workflow, and ReportLab PDF generation | `Test and finalize backend, ML scoring and report integration` | `backend/app/main.py`, `backend/app/database.py`, `backend/app/services/ml_service.py`, `backend/app/services/pdf_service.py` |
