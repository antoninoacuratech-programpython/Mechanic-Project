from django.urls import reverse


def test_response_has_generated_request_id(api_client):
    response = api_client.get(reverse("core:health-live"))

    request_id = response["X-Request-ID"]
    assert len(request_id) == 32


def test_valid_incoming_request_id_is_kept(api_client):
    response = api_client.get(reverse("core:health-live"), HTTP_X_REQUEST_ID="proxy-abc-12345678")

    assert response["X-Request-ID"] == "proxy-abc-12345678"


def test_unsafe_incoming_request_id_is_replaced(api_client):
    response = api_client.get(
        reverse("core:health-live"), HTTP_X_REQUEST_ID="bad id\nINJECTED log line"
    )

    assert response["X-Request-ID"] != "bad id\nINJECTED log line"
    assert len(response["X-Request-ID"]) == 32
