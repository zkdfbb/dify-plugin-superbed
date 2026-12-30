from collections.abc import Generator
from typing import Any
from dify_plugin import Tool
from dify_plugin.entities.tool import ToolInvokeMessage
from superbed_api import upload_image


class SuperbedTool(Tool):
    def _invoke(self, tool_parameters: dict[str, Any]) -> Generator[ToolInvokeMessage, None, None]:
        result = upload_image(tool_parameters.get('image'), tool_parameters.get('confirm_public'), self.runtime.credentials.get('api_key'))
        yield self.create_variable_message('id', result['id'])
        yield self.create_variable_message('url', result['url'])
        yield self.create_json_message(result)
