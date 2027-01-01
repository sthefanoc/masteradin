.PHONY: bootstrap up migrate fixtures check smoke down
bootstrap:
	python3 scripts/bootstrap.py
	docker compose version
	docker compose --profile test build
	docker compose pull db queue

migrate:
	docker compose up -d --wait db queue
	docker compose run --rm --no-deps api python -m infra.migrate

up: migrate
	docker compose up -d --wait
	@echo 'Ready at http://127.0.0.1:3100/en and http://127.0.0.1:3100/pt-BR'

fixtures:
	docker compose up -d --wait origin
	docker compose exec -T broker python -c "from urllib.request import urlopen; [urlopen('http://origin:8000/'+locale+'/') for locale in ['en','pt-BR']]"

check: up
	$(MAKE) migrate
	$(MAKE) fixtures
	python3 scripts/check_docs.py
	docker compose exec -T api python -m scripts.client --check
	docker compose exec -T api ruff format --no-cache --check apps infra packages tests scripts
	docker compose exec -T api ruff check --no-cache apps infra packages tests scripts
	docker compose exec -T api mypy --strict --explicit-package-bases --cache-dir=/tmp/types apps infra packages tests scripts
	docker compose exec -T api python -m pytest -p no:cacheprovider
	docker compose exec -T web npm run check
	docker compose exec -T renderer node -e 'const os=require("node:os"); if(process.getuid()===0 || Object.keys(os.networkInterfaces()).some(n=>n!=="lo") || process.env.DATABASE_URL || process.env.REDIS_URL) process.exit(1)'
	docker compose exec -T broker python -m tests.integration.crawl_probe
	sh scripts/outage.sh
	$(MAKE) smoke

smoke:
	docker compose run --rm browser

down:
	docker compose down
