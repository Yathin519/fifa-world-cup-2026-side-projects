# Resume Bullets

## Software Engineer / Full-Stack

- Built a full-stack football prediction platform (Express/TypeScript, React, PostgreSQL) with a prediction state machine (DRAFT→LOCKED→REVEALED→SCORED), SHA256 commitment hashing to prevent retroactive edits, and JWT auth supporting both cookie and Bearer token flows
- Implemented an end-to-end ML pipeline: StatBomb open-data ingestion → rolling feature engineering (10-match window, no leakage) → XGBoost multi-class classifier (53% accuracy vs 45% baseline) → SHAP explainability → FastAPI serving → React UI integration
- Designed a scoring engine (10/7/5/0 pts for exact score/goal diff/outcome/miss) and auto-lock cron job that transitions predictions to LOCKED state at kickoff

## Machine Learning / Data Science

- Trained XGBoost on 3,961 StatBomb football matches across 80 competitions; built 27 rolling-window features (goals, xG, shots, form score, differentials) with a strict no-leakage design (shift(1)+rolling)
- Achieved 53.3% 5-fold CV accuracy on a 3-class problem (Home Win / Draw / Away Win) vs 44.5% majority-class baseline; log loss 0.979 vs random 1.099
- Generated SHAP explanations using TreeExplainer — global feature importance (goal differential most predictive) and per-prediction top factor breakdowns served via FastAPI REST endpoint
- Built FastAPI ML service integrated with TypeScript backend via HTTP; service returns probabilities, predicted outcome, confidence, and top SHAP factors per match

## DevOps / Infrastructure

- Containerized full stack with Docker and docker-compose (PostgreSQL + Node.js backend + Python ML service)
- Configured Railway deployment pipeline with separate service containers and environment variable management
- Implemented Prisma schema migrations with seed scripts; PostgreSQL connection pooling via Prisma client
