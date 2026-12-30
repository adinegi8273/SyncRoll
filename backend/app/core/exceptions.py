"""Errors raised by the service layer.

Services do not know about HTTP. They raise one of these errors,
and main.py converts it into the matching HTTP response.
"""


class ServiceError(Exception):

    status_code = 400

    def __init__(self, detail: str):
        super().__init__(detail)
        self.detail = detail


class InvalidOperationError(ServiceError):
    status_code = 400


class NotFoundError(ServiceError):
    status_code = 404


class ConflictError(ServiceError):
    status_code = 409
