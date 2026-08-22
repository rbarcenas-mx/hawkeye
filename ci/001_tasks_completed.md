# CI Integration Plan — 001

- **run_id**: 001
- **desc**: Integracion de los cambios de Phase 1-2 del price tracker (adaptadores Liverpool/MercadoLibre, API, tests, docs) en commits atomicos.
- **date**: 2026-08-22
- **total_tasks**: 10

## Analisis include/exclude

| Categoria | Incluido | Excluido | Razon |
|---|---|---|---|
| Codigo fuente | Adaptadores, API, casos de uso, dominio, migraciones | — | Funcionalidad principal |
| Tests | contract, integration, unit | — | Verificacion de la funcionalidad |
| Docs/specs | specs/, README, constitution, requirements | — | Documentacion de diseno |
| Tools | .specify/, .opencode/commands | .opencode/package.json, .opencode/package-lock.json | Ya commiteados o ignorados por .opencode/.gitignore |
| Scripts | scripts/validate_t051.py | — | Validacion T051 |
| Auditoria | — | audit/ | Decision del usuario: mantener solo local, agregar a .gitignore |
| Entorno | — | .env, .venv/, node_modules/, *.db, __pycache__/ | Ya en .gitignore |

## Tasks

## EX-001: chore(gitignore): excluir audit/ del repositorio

- **desc**: Agregar audit/ al .gitignore para mantener los checkpoints y reportes de auditoria solo en local.
- **command**:
  ```
  echo 'audit/' >> .gitignore
  ```
- **rollback**: `sed -i '/^audit\/$/d' .gitignore`
- **dangerous**: false
- **deps**: []
- **checkpoint**: true

## EX-002: feat(adapters): implementar clientes y normalizadores para Liverpool y MercadoLibre

- **desc**: feat(adapters): implementar clientes y normalizadores para Liverpool y MercadoLibre
- **command**:
  ```
  git add src/hawkeye/adapters/liverpool/client.py src/hawkeye/adapters/liverpool/normalizer.py src/hawkeye/adapters/mercadolibre/client.py src/hawkeye/adapters/mercadolibre/normalizer.py
  git commit -m "feat(adapters): implementar clientes y normalizadores para Liverpool y MercadoLibre"
  ```
- **rollback**: `git reset --hard HEAD~1`
- **dangerous**: false
- **deps**: [EX-001]
- **checkpoint**: true

## EX-003: feat(api): implementar rutas y templates para interfaz web

- **desc**: feat(api): implementar rutas y templates para interfaz web
- **command**:
  ```
  git add src/hawkeye/api/routes/config.py src/hawkeye/api/routes/dashboard.py src/hawkeye/api/routes/offers.py src/hawkeye/api/routes/products.py src/hawkeye/api/routes/runs.py src/hawkeye/api/static/.gitkeep src/hawkeye/api/templates/_deals_table.html.j2 src/hawkeye/api/templates/base.html.j2 src/hawkeye/api/templates/config.html.j2 src/hawkeye/api/templates/dashboard.html.j2 src/hawkeye/api/templates/product_detail.html.j2 src/hawkeye/api/templates/runs.html.j2 src/hawkeye/api/templates/setup.html.j2
  git commit -m "feat(api): implementar rutas y templates para interfaz web"
  ```
- **rollback**: `git reset --hard HEAD~1`
- **dangerous**: false
- **deps**: [EX-002]
- **checkpoint**: true

## EX-004: feat(application): implementar casos de uso y script de ejecución única

- **desc**: feat(application): implementar casos de uso y script de ejecución única
- **command**:
  ```
  git add src/hawkeye/application/use_cases.py src/hawkeye/run_once.py
  git commit -m "feat(application): implementar casos de uso y script de ejecución única"
  ```
- **rollback**: `git reset --hard HEAD~1`
- **dangerous**: false
- **deps**: [EX-003]
- **checkpoint**: true

## EX-005: feat(adapters): implementar scheduler y adapter de secrets

- **desc**: feat(adapters): implementar scheduler y adapter de secrets
- **command**:
  ```
  git add src/hawkeye/adapters/scheduler/run_once.py src/hawkeye/adapters/secrets.py
  git commit -m "feat(adapters): implementar scheduler y adapter de secrets"
  ```
- **rollback**: `git reset --hard HEAD~1`
- **dangerous**: false
- **deps**: [EX-004]
- **checkpoint**: true

## EX-006: feat(sql): añadir migración target_resale_price y actualizar modelos

- **desc**: feat(sql): añadir migración target_resale_price y actualizar modelos
- **command**:
  ```
  git add src/hawkeye/adapters/sql/migrations/versions/815e76bbc39e_add_target_resale_price_to_product.py src/hawkeye/adapters/sql/models.py src/hawkeye/adapters/sql/repository.py
  git commit -m "feat(sql): añadir migración target_resale_price y actualizar modelos"
  ```
- **rollback**: `git reset --hard HEAD~1`
- **dangerous**: false
- **deps**: [EX-005]
- **checkpoint**: true

## EX-007: refactor(core): actualizar dominio, puertos, repositorios y schemas

- **desc**: refactor(core): actualizar dominio, puertos, repositorios y schemas
- **command**:
  ```
  git add src/hawkeye/domain/models.py src/hawkeye/domain/services.py src/hawkeye/application/ports.py src/hawkeye/application/repositories.py src/hawkeye/application/schemas.py src/hawkeye/config.py src/hawkeye/api/app.py
  git commit -m "refactor(core): actualizar dominio, puertos, repositorios y schemas"
  ```
- **rollback**: `git reset --hard HEAD~1`
- **dangerous**: false
- **deps**: [EX-006]
- **checkpoint**: true

## EX-008: test: añadir tests de contrato, integración y unitarios

- **desc**: test: añadir tests de contrato, integración y unitarios
- **command**:
  ```
  git add tests/contract/fixtures/liverpool_category_page.html tests/contract/fixtures/liverpool_pdp_page.html tests/contract/fixtures/ml_search_response.json tests/contract/test_liverpool_normalizer.py tests/contract/test_ml_normalizer.py tests/integration/test_explore_pipeline.py tests/unit/test_threshold_resolution.py
  git commit -m "test: añadir tests de contrato, integración y unitarios"
  ```
- **rollback**: `git reset --hard HEAD~1`
- **dangerous**: false
- **deps**: [EX-007]
- **checkpoint**: true

## EX-009: docs: actualizar especificaciones, constitution y dependencias

- **desc**: docs: actualizar especificaciones, constitution y dependencias
- **command**:
  ```
  git add specs/001-price-tracker/contracts/platform-adapter.md specs/001-price-tracker/data-model.md specs/001-price-tracker/plan.md specs/001-price-tracker/quickstart.md specs/001-price-tracker/research.md specs/001-price-tracker/spec.md specs/001-price-tracker/tasks.md README.md .specify/memory/constitution.md requirements.txt
  git commit -m "docs: actualizar especificaciones, constitution y dependencias"
  ```
- **rollback**: `git reset --hard HEAD~1`
- **dangerous**: false
- **deps**: [EX-008]
- **checkpoint**: true

## EX-010: chore(scripts): añadir script de validación T051

- **desc**: chore(scripts): añadir script de validación T051
- **command**:
  ```
  git add scripts/validate_t051.py
  git commit -m "chore(scripts): añadir script de validación T051"
  ```
- **rollback**: `git reset --hard HEAD~1`
- **dangerous**: false
- **deps**: [EX-009]
- **checkpoint**: true

## Execution Log

| Task | Status | Output | Rollback executed |
|---|---|---|---|
| EX-001 | pending | | |
| EX-002 | pending | | |
| EX-003 | pending | | |
| EX-004 | pending | | |
| EX-005 | pending | | |
| EX-006 | pending | | |
| EX-007 | pending | | |
| EX-008 | pending | | |
| EX-009 | pending | | |
| EX-010 | pending | | |📌 EX-001 2026-08-22T21:50:00Z ✅ Agregar audit/ al .gitignore para mantener los checkpoints y reportes de auditoria solo en local.
📌 EX-002 2026-08-22T21:50:00Z ✅ `a5b0b18` feat(adapters): implementar clientes y normalizadores para Liverpool y MercadoLibre
📌 EX-003 2026-08-22T21:50:00Z ✅ `77d5b4d` feat(api): implementar rutas y templates para interfaz web
📌 EX-004 2026-08-22T21:50:00Z ✅ `e672365` feat(application): implementar casos de uso y script de ejecución única
📌 EX-005 2026-08-22T21:50:00Z ✅ `4f2afdb` feat(adapters): implementar scheduler y adapter de secrets
📌 EX-006 2026-08-22T21:50:00Z ✅ `57538c5` feat(sql): añadir migración target_resale_price y actualizar modelos
📌 EX-007 2026-08-22T21:50:00Z ✅ `4773c77` refactor(core): actualizar dominio, puertos, repositorios y schemas
📌 EX-008 2026-08-22T21:50:00Z ✅ `d58ac67` test: añadir tests de contrato, integración y unitarios
📌 EX-009 2026-08-22T21:50:00Z ✅ `23d5811` docs: actualizar especificaciones, constitution y dependencias
📌 EX-010 2026-08-22T21:50:00Z ✅ `b1c569a` chore(scripts): añadir script de validación T051

### Final summary

**Status:** ✅ Completed — 10/10 tasks succeeded
**Branch:** `main`
**Commits:** a5b0b18 → 77d5b4d → e672365 → 4f2afdb → 57538c5 → 4773c77 → d58ac67 → 23d5811 → b1c569a
**Tracked files:** 105


### Ship Log

**Shipped**: 2026-08-22
**Branch**: main
**Commits**: a9af1ea..a3165c5 (14 commits)
**Pre-flight**: PASSED (mypy strict, pip install, 22 pytest)
**Review**: pr-review-expert (22 batches) → REQUEST_CHANGES → 15 fixes aplicados
**CI**: skipped (no GitHub Actions configured)
**Status**: ✅ Shipped
