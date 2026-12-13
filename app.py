import json
import os
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, StrictInt, StringConstraints

DEFAULT_CONFIG = Path(__file__).parent / "examples" / "config.json"

BookingId = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9_-]+$")]


class BusinessError(Exception):
    def __init__(self, status_code: int, code: str):
        super().__init__(code)
        self.status_code = status_code
        self.code = code


class BookingService:
    def __init__(self, config: dict):
        self.rooms = set(config["rooms"])
        self.active: dict[str, tuple[str, int, int]] = {}
        self.used_ids: set[str] = set()

    def create(self, booking_id: str, room: str, start: int, end: int) -> None:
        if booking_id in self.used_ids:
            raise BusinessError(409, "duplicate_id")
        if room not in self.rooms:
            raise BusinessError(404, "unknown_room")
        if not (0 <= start < end <= 24):
            raise BusinessError(422, "invalid_interval")
        for other_room, other_start, other_end in self.active.values():
            if other_room == room and start < other_end and other_start < end:
                raise BusinessError(409, "overlap")
        self.active[booking_id] = (room, start, end)
        self.used_ids.add(booking_id)

    def cancel(self, booking_id: str) -> None:
        if booking_id not in self.active:
            raise BusinessError(404, "not_active")
        del self.active[booking_id]

    def state(self) -> dict:
        return {"active_ids": sorted(self.active)}


class BookingIn(BaseModel):
    id: BookingId
    room: str
    start: StrictInt
    end: StrictInt


def load_config() -> dict:
    path = os.environ.get("APP_CONFIG", str(DEFAULT_CONFIG))
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def create_app(config: dict | None = None) -> FastAPI:
    service = BookingService(config if config is not None else load_config())
    api = FastAPI()

    @api.exception_handler(BusinessError)
    async def business_error_handler(request: Request, exc: BusinessError):
        return JSONResponse(status_code=exc.status_code, content={"detail": exc.code})

    @api.post("/bookings", status_code=201)
    def create_booking(data: BookingIn):
        service.create(data.id, data.room, data.start, data.end)
        return {"id": data.id}

    @api.delete("/bookings/{booking_id}", status_code=204)
    def cancel_booking(booking_id: str):
        service.cancel(booking_id)
        return Response(status_code=204)

    @api.get("/state")
    def get_state():
        return service.state()

    return api


app = create_app()
