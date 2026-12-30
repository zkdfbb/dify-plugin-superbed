# Superbed Image Hosting for Dify

Upload an image from a Dify workflow to Superbed and receive a public HTTPS link and image ID. The plugin is free; an API-enabled Superbed account is required. Account quotas and service terms apply.

## Setup

1. Obtain an API key in your [Superbed account](https://www.superbed.cc/).
2. Install this plugin and enter the key in its provider credential settings.
3. In a workflow, add **Upload public image** and map a Dify image file to **Image**.
4. Enable **Confirm public image upload** only if the mapped image may be published. Do not enable it for untrusted or private inputs.
5. Connect the output variables `url` and `id` to downstream nodes.

The tool accepts PNG, JPEG, GIF and WebP up to 20 MiB. It supports Dify Cloud's signed file previews and the default self-hosted internal file service (`http://api:5001`). Custom file origins and arbitrary input URLs are not supported. Redirects are not followed. The returned link is public, so do not upload confidential or personal data.

An uncertain upload outcome is not automatically retried: check the Superbed account before attempting another upload.

## Development

Use Python 3.12. Install the pinned dependencies from `requirements.txt`, then run `python -m unittest discover -s tests -v`. Package the plugin with the official Dify CLI. See [privacy](PRIVACY.md) for external data transfers.

## Support

Contact support@superbed.cn for Superbed questions.

Source code: [GitHub](https://github.com/zkdfbb/dify-plugin-superbed).
