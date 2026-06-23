from app.core.discover import get_dynamic_router


def test_module_sales_routes_are_discovered() -> None:
    router = get_dynamic_router()
    paths = {route.path for route in router.routes}

    assert "/sales/tasks/parse" in paths
    assert "/sales/tasks/{task_id}/search/context/preview" in paths
    assert "/sales/tasks/{task_id}/search/run/preview" in paths
