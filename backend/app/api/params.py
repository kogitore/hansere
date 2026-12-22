from typing import Annotated

from fastapi import Query

Limit = Annotated[int, Query(ge=1, le=100)]
Offset = Annotated[int, Query(ge=0)]
Months = Annotated[int, Query(ge=1, le=24)]
Ids = Annotated[list[int] | None, Query()]
Flag = Annotated[bool | None, Query()]
