.PHONY: help setup up down logs test test-unit test-security shell-api shell-db

help:
	@echo "Local-First Research & Document Generator"
	@echo ""
	@echo "Commands:"
	@echo "  make setup      Copy .env.example to .env (edit before running)"
	@echo "  make up         Start all services"
	@echo "  make down       Stop all services"
	@echo "  make logs       Follow all service logs"
	@echo "  make test       Run full test suite"
	@echo "  make test-unit  Run unit tests only"
	@echo "  make test-sec   Run security tests only"
	@echo "  make shell-api  Open shell in API container"
	@echo "  make shell-db   Open psql in Postgres container"

setup:
	@if [ ! -f .env ]; then cp .env.example .env; echo "Created .env — fill in secrets before running"; fi

up: setup
	docker compose up -d --build

down:
	docker compose down

logs:
	docker compose logs -f

test:
	docker compose run --rm api pytest tests/ -v --tb=short

test-unit:
	docker compose run --rm api pytest tests/unit/ -v

test-security:
	docker compose run --rm api pytest tests/security/ -v

shell-api:
	docker compose exec api bash

shell-db:
	docker compose exec postgres psql -U $${POSTGRES_USER:-appuser} $${POSTGRES_DB:-researchdb}

create-admin:
	@echo "Creating admin user..."
	docker compose exec api python -c "\
import asyncio; from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker; \
from api.models.db_models import User, UserRole; from api.auth.jwt_handler import hash_password; \
import uuid, os; \
async def main(): \
    engine = create_async_engine(os.environ['DATABASE_URL']); \
    async with async_sessionmaker(engine)() as db: \
        admin = User(email='admin@agency.nl', hashed_pw=hash_password('ChangeMe123!'), \
            full_name='Administrator', role=UserRole.admin); \
        db.add(admin); await db.commit(); print('Admin created: admin@agency.nl / ChangeMe123!'); \
asyncio.run(main())"
