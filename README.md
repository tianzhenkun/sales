# sales

LingChen sales backend scaffold based on FastAPI. The current sales module lives under
`app/plugin/module_sales` and provides the migrated ICP-to-search-run-report closed loop.

## Sales Module

Implemented flow:

- Parse a natural-language sales requirement into ICP JSON.
- Run startup checks and support continuation when required inputs are missing.
- Generate Search Context terms for downstream search.
- Build a Search Run Report from fixture search results.
- Persist task, ICP, and search run report data in `sales_task`, `sales_task_icp`, and `sales_search_run`.

Main routes are registered by the plugin discovery mechanism under `/sales`:

- `GET /sales/icp/policy`
- `POST /sales/tasks/parse`
- `GET /sales/tasks/{task_id}`
- `POST /sales/tasks/{task_id}/continue`
- `POST /sales/tasks/{task_id}/search/context/preview`
- `POST /sales/tasks/{task_id}/search/run/preview`

## Validation

Module-level checks:

```bash
ruff check --no-fix app/plugin/module_sales tests/sales scripts/sales_smoke_validation.py
pytest -q tests/sales
```

Production-style smoke validation uses environment variables and does not store secrets in the repo:

```bash
python scripts/sales_smoke_validation.py
```
