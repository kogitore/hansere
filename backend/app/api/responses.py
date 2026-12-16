from app.schemas import ApiTokenUnprocessable, ErrorResponse

ERROR_401 = {401: {"model": ErrorResponse}}
ERROR_403 = {403: {"model": ErrorResponse}}
ERROR_404 = {404: {"model": ErrorResponse}}
ERROR_409 = {409: {"model": ErrorResponse}}
ERROR_422 = {422: {"model": ErrorResponse}}
TOKEN_422 = {422: {"model": ApiTokenUnprocessable, "description": "Unprocessable Content"}}
ERROR_404_409 = {404: {"model": ErrorResponse}, 409: {"model": ErrorResponse}}
