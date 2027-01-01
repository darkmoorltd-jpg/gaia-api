import ast
from pathlib import Path

def test_health_endpoint_supports_get_and_head():
    tree = ast.parse(Path("app/main.py").read_text())
    health = next(node for node in tree.body if isinstance(node, ast.AsyncFunctionDef) and node.name == "health")
    decorators = health.decorator_list
    route = next(node for node in decorators if isinstance(node, ast.Call))
    assert isinstance(route.func, ast.Attribute)
    assert route.func.attr == "api_route"
    assert ast.literal_eval(route.args[0]) == "/health"
    kwargs = {item.arg: ast.literal_eval(item.value) for item in route.keywords}
    assert set(kwargs["methods"]) == {"GET", "HEAD"}
