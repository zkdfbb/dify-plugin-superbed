from typing import Any
from dify_plugin import ToolProvider
from dify_plugin.errors.tool import ToolProviderCredentialValidationError
from superbed_api import SuperbedError, validate_key


class SuperbedProvider(ToolProvider):
    def _validate_credentials(self, credentials: dict[str, Any]) -> None:
        try:
            validate_key(credentials.get('api_key'))
        except SuperbedError as exc:
            raise ToolProviderCredentialValidationError(str(exc)) from None
