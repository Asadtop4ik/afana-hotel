# hotel_booking/api.py
"""The HTTP API: three endpoints that turn HTTP requests into BookingService calls and back.

It lives outside the four modules and uses only their public contracts. main.py decides
which store the endpoints use, through unit_of_work.
"""
from __future__ import annotations

from contextlib import AbstractContextManager
from pathlib import Path
from typing import Callable

from fastapi import FastAPI
from fastapi.responses import Response

from hotel_booking.reservations import BookingService
from hotel_booking.rooms import Room

# One request's work: "with unit_of_work() as service:" gives the endpoint a BookingService,
# and whatever changed is saved when the with-block ends.
UnitOfWork = Callable[[], AbstractContextManager[BookingService]]


def create_app(rooms: list[Room], unit_of_work: UnitOfWork) -> FastAPI:
    # docs/openapi.yaml is the contract, so FastAPI must not publish one of its own.
    app = FastAPI(openapi_url=None, docs_url=None, redoc_url=None)

    @app.get("/openapi.yaml")
    def contract() -> Response:
        return Response(Path("docs/openapi.yaml").read_text(encoding="utf-8"), media_type="application/yaml")

    return app
