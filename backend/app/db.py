from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy import Engine

from app.config import Settings


def database(request: Request) -> Engine:
    return request.app.state.engine


def configuration(request: Request) -> Settings:
    return request.app.state.settings


DB = Annotated[Engine, Depends(database)]
Config = Annotated[Settings, Depends(configuration)]
