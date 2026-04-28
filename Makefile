.PHONY: install build start dev start-all help

PYTHON ?= .venv/bin/python

help: ## Yardım
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-14s\033[0m %s\n", $$1, $$2}'

install: ## Bağımlılıkları yükle (uv + npm)
	uv sync || $(PYTHON) -m pip install -e .
	npm --prefix frontend install

build: ## Frontend build et ve backend/static klasörüne kopyala
	npm --prefix frontend run build

start: ## Backend başlat (frontend build gerektirir)
	$(PYTHON) -m backend.main

dev: ## Geliştirme modu: frontend (3000) + backend (8000) ayrı çalıştır
	@echo "Frontend: http://localhost:3000  |  Backend: http://127.0.0.1:8000"
	@trap 'kill 0' EXIT; \
	npm --prefix frontend run dev & \
	$(PYTHON) -m backend.main --dev & \
	wait

start-all: build start ## Frontend build + backend başlat (tek komut)
