import os
import json

import pytest
from fastapi.testclient import TestClient

from app import BookingService, BusinessError, create_app


@pytest.fixture
def client():
    return TestClient(create_app({"rooms": ["A", "B"]}))


def book(client, booking_id, room, start, end):
    return client.post(
        "/bookings",
        json={"id": booking_id, "room": room, "start": start, "end": end},
    )

def test_service_create_and_state():
    s = BookingService({"rooms": ["A", "B"]})
    s.create("b2", "A", 10, 12)
    s.create("b1", "B", 10, 12)
    assert s.state() == {"active_ids": ["b1", "b2"]}


def test_service_touching_intervals_ok():
    s = BookingService({"rooms": ["A"]})
    s.create("b1", "A", 10, 12)
    s.create("b2", "A", 12, 13)


def test_service_overlap_rejected():
    s = BookingService({"rooms": ["A"]})
    s.create("b1", "A", 10, 12)
    with pytest.raises(BusinessError) as exc:
        s.create("b2", "A", 11, 12)
    assert (exc.value.status_code, exc.value.code) == (409, "overlap")


def test_service_cancel_frees_interval_but_not_id():
    s = BookingService({"rooms": ["A", "B"]})
    s.create("b1", "A", 10, 12)
    s.cancel("b1")
    s.create("b2", "A", 10, 12)
    with pytest.raises(BusinessError) as exc:
        s.create("b1", "B", 1, 2)
    assert exc.value.code == "duplicate_id"


def test_service_cancel_not_active():
    s = BookingService({"rooms": ["A"]})
    with pytest.raises(BusinessError) as exc:
        s.cancel("nope")
    assert (exc.value.status_code, exc.value.code) == (404, "not_active")


def test_initial_state(client):
    r = client.get("/state")
    assert r.status_code == 200
    assert r.json() == {"active_ids": []}


def test_create_booking(client):
    r = book(client, "b1", "A", 10, 12)
    assert r.status_code == 201
    assert r.json() == {"id": "b1"}
    assert client.get("/state").json() == {"active_ids": ["b1"]}


def test_cancel_booking(client):
    book(client, "b1", "A", 10, 12)
    r = client.delete("/bookings/b1")
    assert r.status_code == 204
    assert r.content == b""
    assert client.get("/state").json() == {"active_ids": []}


def test_state_sorted(client):
    book(client, "b2", "A", 1, 2)
    book(client, "b1", "B", 1, 2)
    assert client.get("/state").json() == {"active_ids": ["b1", "b2"]}


def test_duplicate_id(client):
    book(client, "b1", "A", 10, 12)
    r = book(client, "b1", "B", 1, 2)
    assert r.status_code == 409
    assert r.json() == {"detail": "duplicate_id"}
    assert client.get("/state").json() == {"active_ids": ["b1"]}


def test_duplicate_id_after_cancel(client):
    book(client, "b1", "A", 10, 12)
    client.delete("/bookings/b1")
    r = book(client, "b1", "A", 10, 12)
    assert r.status_code == 409
    assert r.json() == {"detail": "duplicate_id"}


def test_unknown_room(client):
    r = book(client, "b1", "Z", 10, 12)
    assert r.status_code == 404
    assert r.json() == {"detail": "unknown_room"}
    assert client.get("/state").json() == {"active_ids": []}


@pytest.mark.parametrize("start,end", [(12, 10), (10, 10), (-1, 5), (5, 25)])
def test_invalid_interval(client, start, end):
    r = book(client, "b1", "A", start, end)
    assert r.status_code == 422
    assert r.json() == {"detail": "invalid_interval"}
    assert client.get("/state").json() == {"active_ids": []}


def test_overlap(client):
    book(client, "b1", "A", 10, 12)
    r = book(client, "b2", "A", 11, 12)
    assert r.status_code == 409
    assert r.json() == {"detail": "overlap"}
    assert client.get("/state").json() == {"active_ids": ["b1"]}


def test_check_order(client):
    book(client, "b1", "A", 10, 12)
    assert book(client, "b1", "Z", 1, 2).json() == {"detail": "duplicate_id"}
    assert book(client, "b2", "Z", 12, 10).json() == {"detail": "unknown_room"}
    assert book(client, "b3", "A", 11, 30).json() == {"detail": "invalid_interval"}


def test_not_active(client):
    r = client.delete("/bookings/nope")
    assert r.status_code == 404
    assert r.json() == {"detail": "not_active"}
    book(client, "b1", "A", 1, 2)
    client.delete("/bookings/b1")
    assert client.delete("/bookings/b1").json() == {"detail": "not_active"}


def test_rejected_id_stays_free(client):
    assert book(client, "b1", "Z", 10, 12).status_code == 404
    assert book(client, "b1", "A", 10, 12).status_code == 201


def test_missing_field_422(client):
    r = client.post("/bookings", json={"id": "b1", "room": "A", "start": 10})
    assert r.status_code == 422
    assert isinstance(r.json()["detail"], list)


def test_malformed_json_422(client):
    r = client.post(
        "/bookings", content="{bad json", headers={"Content-Type": "application/json"}
    )
    assert r.status_code == 422
    assert isinstance(r.json()["detail"], list)


def test_control_scenario(client):
    assert book(client, "b1", "A", 10, 12).status_code == 201
    assert book(client, "b2", "A", 11, 12).status_code == 409
    assert book(client, "b3", "A", 12, 13).status_code == 201
    assert book(client, "b4", "B", 10, 12).status_code == 201
    assert client.get("/state").json() == {"active_ids": ["b1", "b3", "b4"]}
    assert client.delete("/bookings/b1").status_code == 204
    assert book(client, "b5", "A", 10, 12).status_code == 201
    assert client.get("/state").json() == {"active_ids": ["b3", "b4", "b5"]}


def test_default_config_file(monkeypatch):
    monkeypatch.delenv("APP_CONFIG", raising=False)
    c = TestClient(create_app())
    assert c.get("/state").json() == {"active_ids": []}
    assert book(c, "b1", "A", 10, 12).status_code == 201
    assert book(c, "b2", "B", 10, 12).status_code == 201


def test_app_config_env(monkeypatch, tmp_path):
    cfg = tmp_path / "custom.json"
    cfg.write_text(json.dumps({"rooms": ["X"]}), encoding="utf-8")
    monkeypatch.setenv("APP_CONFIG", str(cfg))
    c = TestClient(create_app())
    assert book(c, "b1", "X", 1, 2).status_code == 201
    assert book(c, "b2", "A", 1, 2).json() == {"detail": "unknown_room"}
