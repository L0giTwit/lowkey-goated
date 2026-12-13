"""Tests for synthetic seed data and Mangum AWS Lambda API Gateway entrypoint."""

from mangum import Mangum

from app.main import create_app
from scripts.seed_data import seed_all


def test_seed_data_populates_all_required_entities(ddb_table, test_settings):
    tokens = seed_all(table=ddb_table, settings=test_settings)
    # 1 admin + 8 students + 2 staff = 11 synthetic users
    assert len(tokens) == 11

    app = create_app(settings=test_settings, table=ddb_table)
    from fastapi.testclient import TestClient

    tc = TestClient(app)

    # Admin dashboard sees seeded counts
    admin_headers = {"Authorization": f"Bearer {tokens['demo-admin-01']}"}
    dash = tc.get("/api/v1/admin/dashboard", headers=admin_headers)
    assert dash.status_code == 200
    assert dash.json()["total_users"] == 11
    assert dash.json()["approved_pickup_points"] == 5

    # Student 3 (Cuttack North incompatible route) does not match Student 1's group corridor
    s1_headers = {"Authorization": f"Bearer {tokens['demo-student-01']}"}
    matches = tc.get("/api/v1/travel-posts/seed-post-01/matches", headers=s1_headers)
    assert matches.status_code == 200
    matched_ids = [m["post_id"] for m in matches.json()["matches"]]
    assert "seed-post-04" not in matched_ids
    assert "seed-post-03" in matched_ids  # Staff along compatible corridor


def test_mangum_lambda_handler_processes_http_api_v2_event(ddb_table, test_settings):
    app = create_app(settings=test_settings, table=ddb_table)
    lambda_handler = Mangum(app, lifespan="off")

    event = {
        "version": "2.0",
        "routeKey": "GET /health",
        "rawPath": "/health",
        "rawQueryString": "",
        "headers": {"host": "api.saathride.example.edu"},
        "requestContext": {
            "accountId": "123456789012",
            "apiId": "api-id",
            "domainName": "api.saathride.example.edu",
            "domainPrefix": "api",
            "http": {
                "method": "GET",
                "path": "/health",
                "protocol": "HTTP/1.1",
                "sourceIp": "127.0.0.1",
                "userAgent": "pytest",
            },
            "requestId": "req-1",
            "routeKey": "GET /health",
            "stage": "$default",
            "time": "13/Dec/2026:12:00:00 +0000",
            "timeEpoch": 1797163200000,
        },
        "isBase64Encoded": False,
    }
    response = lambda_handler(event, None)
    assert response["statusCode"] == 200
    assert '"healthy"' in response["body"]
