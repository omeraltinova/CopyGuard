.PHONY: install build start dev start-all help

PYTHON ?= .venv/bin/python

_check-venv:
	@test -f $(PYTHON) || (echo "Hata: .venv bulunamadı. Önce 'make install' çalıştırın." && exit 1)

help: ## Yardım
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-14s\033[0m %s\n", $$1, $$2}'

install: ## Bağımlılıkları yükle
	@command -v uv >/dev/null 2>&1 && uv sync || (test -f .venv/bin/python && .venv/bin/python -m pip install -e . || (echo "Hata: uv veya .venv bulunamadı." && exit 1))
	npm --prefix frontend install

build: ## Frontend build et ve backend/static klasörüne kopyala
	npm --prefix frontend run build

start: _check-venv ## Backend başlat (frontend build gerektirir)
	$(PYTHON) -m backend.main

dev: _check-venv ## Geliştirme modu: frontend (3000) + backend (8000) ayrı çalıştır
	@echo "Frontend: http://localhost:3000  |  Backend: http://127.0.0.1:8000"
	@trap 'kill 0' EXIT; \
	npm --prefix frontend run dev & \
	$(PYTHON) -m backend.main --dev & \
	wait

start-all: build start ## Frontend build + backend başlat (tek komut)
