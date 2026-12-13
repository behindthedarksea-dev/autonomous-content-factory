# Behind The Dark Sea — Remote MCP Server

This Cloudflare Worker exposes a Streamable HTTP MCP endpoint for Claude.

## Tools registered by the current source

- `agency_status`: checks the latest GitHub Actions run.
- `start_daily_content_job`: manually dispatches the daily content workflow after explicit confirmation.
- `connect_google_drive`: starts Google Drive OAuth connection.
- `google_drive_connection_status`: checks the Drive connection.
- `google_drive_create_text_file`: creates a text file in the connected Drive.
- `google_drive_upload_from_url`: uploads a public HTTPS media URL to Drive.
- `generate_image`: generates an image with Cloudflare Workers AI FLUX.1 schnell and saves it to the connected Drive.

The server is protected by a bearer API key. Do not deploy an unauthenticated production server.

## Required Worker secrets

- `MCP_API_KEY`: long random secret. Configure the same value in Claude using Bearer authorization.
- `GITHUB_TOKEN`: fine-grained GitHub token with Actions read/write and repository contents read access.
- `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET`: Google OAuth credentials for Drive access.

## Cloudflare deployment

Connect this repository to Cloudflare Workers Builds with:

- Production branch: `main`
- Root directory: `mcp-server`
- Build command: leave blank
- Deploy command: `npx wrangler deploy`

The MCP endpoint is `/mcp` on the Worker URL. The health endpoint is `/health`.

## Current limitations

Image generation saves still images to Google Drive. MP4 rendering, scheduled social publishing, account rotation, and mobile notifications are not implemented yet.
