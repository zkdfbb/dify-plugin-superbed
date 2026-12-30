# Privacy

This plugin intentionally publishes an image to Superbed only when the workflow owner enables **Confirm public image upload**. Anyone with the resulting URL may be able to view the image.

The plugin reads a selected Dify image using the platform's signed file-preview URL at `https://upload.dify.ai` or the default private self-hosted file service `http://api:5001`. The Superbed API key is not sent to the Dify file service. The plugin sends the image bytes, a neutral filename, image MIME type and API key to `https://api.superbed.cc` over HTTPS. Credential validation calls its entries endpoint and checks only HTTP status, without returning account records. Signed Dify file URLs and source filenames are not forwarded to Superbed.

The plugin does not implement telemetry, persistent local storage, model calls, or automatic retries. Dify manages its own credentials, execution records and output retention. Superbed manages uploaded files and account data under its own service terms. Treat uploaded images and returned links as public. Manage or delete uploaded images using your Superbed account.

Contact support@superbed.cn for privacy or account questions.
