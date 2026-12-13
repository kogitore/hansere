from app.schemas import ErrorResponse

ERROR_401 = {401: {"model": ErrorResponse}}
ERROR_403 = {403: {"model": ErrorResponse}}
ERROR_404 = {404: {"model": ErrorResponse}}
ERROR_409 = {409: {"model": ErrorResponse}}
ERROR_422 = {422: {"model": ErrorResponse}}
ERROR_404_409 = {404: {"model": ErrorResponse}, 409: {"model": ErrorResponse}}
