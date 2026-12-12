# Behind The Dark Sea — Remote MCP Server

This is a Cloudflare Worker exposing a Streamable HTTP MCP endpoint for Claude.

## Tools currently exposed

- `agency_status`: checks the latest GitHub Actions run.
- `start_daily_content_job`: manually dispatches the existing daily content workflow after explicit confirmation.

The server is intentionally protected by a bearer API key. Do not deploy an unauthenticated production server.

## Required Worker secrets

- `MCP_API_KEY`: long random secret. Configure the same value in Claude as an API key using the Bearer authorization option.
- `GITHUB_TOKEN`: fine-grained GitHub token with Actions: read/write and Contents: read for `behindthedarksea-dev/autonomous-content-factory`.

Optional variable:
- `GITHUB_REPOSITORY`: defaults to `behindthedarksea-dev/autonomous-content-factory`.

## Deploy

Connect this repository to Cloudflare Workers with the root directory set to `mcp-server`, then configure the secrets above and deploy. The MCP URL will be:

`https://behind-the-dark-sea-mcp.<your-workers-subdomain>.workers.dev/mcp`

Health check:

`https://behind-the-dark-sea-mcp.<your-workers-subdomain>.workers.dev/health`

## Current scope

This first server release is a secure control plane only. It does not yet render MP4 files, call ElevenLabs, rotate TTS accounts, send mobile notifications, or publish to social platforms. Those capabilities must be implemented and tested in the production workflow before being offered as working tools.
