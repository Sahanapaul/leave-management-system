import requests
from flask import current_app, session


def call_api(method, path, json=None, params=None, auth=True):
    """Call the REST API server-side. Returns (data_dict, status_code)."""
    headers = {}
    if auth:
        token = session.get("access_token")
        if token:
            headers["Authorization"] = "Bearer " + token

    url = current_app.config["API_BASE_URL"] + path
    try:
        resp = requests.request(
            method,
            url,
            json=json,
            params=params,
            headers=headers,
            timeout=current_app.config["API_TIMEOUT"],
        )
    except requests.RequestException:
        current_app.logger.error("API unreachable | %s %s", method, path)
        return {"error": "api_unavailable", "message": "Service temporarily unavailable."}, 503

    try:
        data = resp.json()
    except ValueError:
        current_app.logger.error("API returned non-JSON | %s %s status=%s", method, path, resp.status_code)
        data = {"error": "server_error", "message": "Unexpected response from the server."}
    return data, resp.status_code
