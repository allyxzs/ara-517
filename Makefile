.PHONY: dev api web

dev:
	docker compose up --build

api:
	cd backend && uvicorn app.main:app --reload --port 8000

web:
	cd frontend && npm install && npm run dev
