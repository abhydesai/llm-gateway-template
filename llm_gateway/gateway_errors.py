"""The errors the gateway raises: one per row of the errors table, one for settings."""


class SettingsError(Exception):
    """A settings file the gateway cannot use. The message names the entry."""


class GatewayError(Exception):
    """A refused or failed request. Each subclass fixes the status and the code."""

    status: int
    code: str

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class InvalidApiKeyError(GatewayError):
    status = 401
    code = "invalid_api_key"


class InvalidRequestError(GatewayError):
    status = 400
    code = "invalid_request"


class ModelNotFoundError(GatewayError):
    status = 404
    code = "model_not_found"


class RateLimitedError(GatewayError):
    status = 429
    code = "rate_limited"


class ProviderRejectedRequestError(GatewayError):
    status = 400
    code = "provider_rejected_request"


class ProviderRateLimitedError(GatewayError):
    status = 429
    code = "provider_rate_limited"


class ProviderTimeoutError(GatewayError):
    status = 504
    code = "provider_timeout"


class ProviderFailedError(GatewayError):
    status = 502
    code = "provider_failed"
