import { McpServer } from "@modelcontextprotocol/server";
import { createMcpHandler } from "agents/mcp/server";
import { z } from "zod";

interface OAuthToken {
  access_token: string;
  refresh_token?: string;
  expires_at: number;
  token_type?: string;
  scope?: string;
}

interface WorkersAI {
  run(model: string, inputs: {
    prompt: string;
    steps?: number;
  }): Promise<{ image?: string }>;
}

async function generateVerticalImage(apiKey: string, prompt: string): Promise<{ image: string; mimeType: string }> {
  const response = await fetch("https://apihub.agnes-ai.com/v1/images/generations", {
    method: "POST",
    headers: { Authorization: `Bearer ${apiKey}`, "Content-Type": "application/json" },
    body: JSON.stringify({
      model: "agnes-image-2.5-flash",
      prompt,
      size: "1024x1792",
      return_base64: true,
    }),
    signal: AbortSignal.timeout(180000),
  });
  const result = await response.json() as {
    data?: Array<{ b64_json?: string | null }>;
    error?: { message?: string };
    message?: string;
  };
  if (!response.ok) throw new Error(result.error?.message || result.message || `Agnes image generation failed: HTTP ${response.status}`);
  const image = result.data?.[0]?.b64_json;
  if (!image) throw new Error("Agnes returned no Base64 image. Check API access and image quota.");
  return { image, mimeType: "image/png" };
}


async function generateGeminiVerticalImage(apiKey: string, prompt: string): Promise<{ image: string; mimeType: string }> {
  const response = await fetch("https://generativelanguage.googleapis.com/v1beta/models/gemini-3.1-flash-image:generateContent", {
    method: "POST",
    headers: { "x-goog-api-key": apiKey, "content-type": "application/json" },
    body: JSON.stringify({
      contents: [{ parts: [{ text: prompt }] }],
      generationConfig: { responseModalities: ["IMAGE"], imageConfig: { aspectRatio: "9:16", imageSize: "1K" } },
    }),
  });
  const result = await response.json() as {
    candidates?: Array<{ content?: { parts?: Array<{ inlineData?: { data?: string; mimeType?: string } }> } }>;
    error?: { message?: string };
  };
  if (!response.ok) throw new Error(result.error?.message || `Gemini image generation failed: HTTP ${response.status}`);
  const part = result.candidates?.flatMap((c) => c.content?.parts || []).find((p) => p.inlineData?.data);
  if (!part?.inlineData?.data) throw new Error("Gemini returned no image. Check model access, quota, and safety filtering.");
  return { image: part.inlineData.data, mimeType: part.inlineData.mimeType || "image/png" };
}

interface Env {
  AI: WorkersAI;
  MCP_API_KEY: string;
  INSTINCT_DRIVE_PROXY_TOKEN?: string;
  IMAGE_API_KEY?: string;
  GEMINI_API_KEY?: string;
  AGNES_API_KEY?: string;
  GITHUB_TOKEN: string;
  GITHUB_REPOSITORY?: string;
  GOOGLE_CLIENT_ID?: string;
  GOOGLE_CLIENT_SECRET?: string;
  OAUTH_KV: KVNamespace;
}

const OAUTH_REDIRECT_URI = "https://autonomous-content-factory.behindthedarksea.workers.dev/oauth/callback";
const GOOGLE_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth";
const GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token";
const DRIVE_SCOPE = "https://www.googleapis.com/auth/drive.file";

class AgnesUpstreamError extends Error {
  constructor(message: string, readonly status: number, readonly requestId?: string) {
    super(message);
    this.name = "AgnesUpstreamError";
  }
}

function jsonResponse(data: unknown, status = 200): Response {
  return new Response(JSON.stringify(data), {
    status,
    headers: { "content-type": "application/json; charset=utf-8", "cache-control": "no-store" },
  });
}

async function getDriveAccessToken(env: Env): Promise<string> {
  const raw = await env.OAUTH_KV.get("google_drive_token");
  if (!raw) throw new Error("Google Drive is not connected yet. Run connect_google_drive first.");
  const token = JSON.parse(raw) as OAuthToken;
  if (token.expires_at > Date.now() + 60_000) return token.access_token;
  if (!token.refresh_token || !env.GOOGLE_CLIENT_ID || !env.GOOGLE_CLIENT_SECRET) {
    throw new Error("Google Drive authorization needs to be renewed. Check OAuth client secrets and reconnect.");
  }
  const body = new URLSearchParams({
    client_id: env.GOOGLE_CLIENT_ID,
    client_secret: env.GOOGLE_CLIENT_SECRET,
    refresh_token: token.refresh_token,
    grant_type: "refresh_token",
  });
  const response = await fetch(GOOGLE_TOKEN_URL, {
    method: "POST",
    headers: { "content-type": "application/x-www-form-urlencoded" },
    body,
  });
  const refreshed = await response.json() as { access_token?: string; expires_in?: number; token_type?: string; scope?: string; error?: string };
  if (!response.ok || !refreshed.access_token) {
    throw new Error(`Google token refresh failed: ${refreshed.error || response.statusText}`);
  }
  const updated: OAuthToken = {
    ...token,
    access_token: refreshed.access_token,
    expires_at: Date.now() + (refreshed.expires_in || 3600) * 1000,
    token_type: refreshed.token_type,
    scope: refreshed.scope || token.scope,
  };
  await env.OAUTH_KV.put("google_drive_token", JSON.stringify(updated));
  return updated.access_token;
}

function createServer(env: Env) {
  const server = new McpServer({
    name: "Behind The Dark Sea Content Agency",
    version: "1.1.0",
  });

  server.registerTool(
    "agency_status",
    {
      description: "Check the content agency repository and daily generation workflow status.",
      inputSchema: z.object({}),
    },
    async () => {
      const repo = env.GITHUB_REPOSITORY || "behindthedarksea-dev/autonomous-content-factory";
      const response = await fetch(`https://api.github.com/repos/${repo}/actions/runs?per_page=1`, {
        headers: { Authorization: `Bearer ${env.GITHUB_TOKEN}`, Accept: "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "behind-the-dark-sea-agent" },
      });
      if (!response.ok) { const detail = await response.text(); return { content: [{ type: "text" as const, text: `GitHub status check failed: HTTP ${response.status}. GitHub response: ${detail.slice(0, 1200)}. Check that GITHUB_TOKEN is the fine-grained PAT for this repository and has Actions: Read-only (or Read and write) and Metadata: Read-only.` }], isError: true as const }; }
      const data = await response.json() as { workflow_runs?: Array<{ name: string; status: string; conclusion: string | null; html_url: string; created_at: string }> };
      const run = data.workflow_runs?.[0];
      return { content: [{ type: "text" as const, text: JSON.stringify({ repository: repo, latest_workflow: run ?? null, note: "This reports GitHub workflow status. MP4 production and publishing are separate pipeline capabilities and must be enabled before they can be reported as complete." }, null, 2) }] };
    },
  );

  server.registerTool(
    "start_daily_content_job",
    {
      description: "Start the existing GitHub Actions content-generation workflow on demand.",
      inputSchema: { confirm: z.boolean().describe("Must be true to start the job.") },
    },
    async ({ confirm }) => {
      if (!confirm) return { content: [{ type: "text" as const, text: "No job was started. Set confirm=true when the user explicitly requests production." }] };
      const repo = env.GITHUB_REPOSITORY || "behindthedarksea-dev/autonomous-content-factory";
      const response = await fetch(`https://api.github.com/repos/${repo}/actions/workflows/daily.yml/dispatches`, {
        method: "POST",
        headers: { Authorization: `Bearer ${env.GITHUB_TOKEN}`, Accept: "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28", "Content-Type": "application/json" },
        body: JSON.stringify({ ref: "main" }),
      });
      if (response.status !== 204) {
        const detail = await response.text();
        return { content: [{ type: "text" as const, text: `Could not start workflow (${response.status}): ${detail.slice(0, 500)}` }], isError: true as const };
      }
      return { content: [{ type: "text" as const, text: "تم إرسال طلب تشغيل مولّد المحتوى إلى GitHub Actions على فرع main. استخدم agency_status لمتابعة التنفيذ. هذا لا يعني أن ملف MP4 أصبح جاهزًا؛ حالة إنتاج الفيديو ستظهر بعد إضافة مراحل الفيديو إلى خط الإنتاج." }] };
    },
  );

  server.registerTool(
    "connect_google_drive",
    {
      description: "Create a secure Google OAuth authorization link to connect the user's Google Drive to this agency.",
      inputSchema: z.object({}),
    },
    async () => {
      if (!env.GOOGLE_CLIENT_ID || !env.GOOGLE_CLIENT_SECRET) {
        return { content: [{ type: "text" as const, text: "Google OAuth is not configured yet. Add GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET as Cloudflare Worker secrets, then try again." }], isError: true as const };
      }
      const state = crypto.randomUUID();
      await env.OAUTH_KV.put(`google_oauth_state:${state}`, "pending", { expirationTtl: 600 });
      const auth = new URL(GOOGLE_AUTH_URL);
      auth.search = new URLSearchParams({
        client_id: env.GOOGLE_CLIENT_ID,
        redirect_uri: OAUTH_REDIRECT_URI,
        response_type: "code",
        scope: DRIVE_SCOPE,
        access_type: "offline",
        prompt: "consent",
        state,
      }).toString();
      return { content: [{ type: "text" as const, text: `Open this Google authorization link and approve Drive file access: ${auth.toString()}\nThe link expires in 10 minutes. After approval, Google returns to the agency automatically.` }] };
    },
  );

  server.registerTool(
    "google_drive_connection_status",
    {
      description: "Check whether Google Drive is connected to the content agency.",
      inputSchema: z.object({}),
    },
    async () => {
      const raw = await env.OAUTH_KV.get("google_drive_token");
      if (!raw) return { content: [{ type: "text" as const, text: "Google Drive is not connected." }] };
      const token = JSON.parse(raw) as OAuthToken;
      return { content: [{ type: "text" as const, text: JSON.stringify({ connected: true, token_refresh_available: Boolean(token.refresh_token), granted_scope: token.scope || DRIVE_SCOPE }, null, 2) }] };
    },
  );

  server.registerTool(
    "google_drive_create_text_file",
    {
      description: "Create a small UTF-8 text file in the connected user's Google Drive. Use this to test the Drive connection.",
      inputSchema: {
        name: z.string().min(1).max(120),
        content: z.string().max(100000),
      },
    },
    async ({ name, content }) => {
      try {
        const accessToken = await getDriveAccessToken(env);
        const boundary = `drive_upload_${crypto.randomUUID()}`;
        const metadata = { name, mimeType: "text/plain" };
        const body = [
          `--${boundary}`,
          "Content-Type: application/json; charset=UTF-8",
          "",
          JSON.stringify(metadata),
          `--${boundary}`,
          "Content-Type: text/plain; charset=UTF-8",
          "",
          content,
          `--${boundary}--`,
          "",
        ].join("\r\n");
        const response = await fetch("https://www.googleapis.com/upload/drive/v3/files?uploadType=multipart&fields=id,name,mimeType,webViewLink", {
          method: "POST",
          headers: {
            Authorization: `Bearer ${accessToken}`,
            "Content-Type": `multipart/related; boundary=${boundary}`,
          },
          body,
        });
        const result = await response.json() as { id?: string; name?: string; mimeType?: string; webViewLink?: string; error?: { message?: string } };
        if (!response.ok || !result.id) throw new Error(result.error?.message || `Drive upload failed: HTTP ${response.status}`);
        return { content: [{ type: "text" as const, text: JSON.stringify({ uploaded: true, ...result }, null, 2) }] };
      } catch (error) {
        return { content: [{ type: "text" as const, text: error instanceof Error ? error.message : "Google Drive upload failed." }], isError: true as const };
      }
    },
  );


  server.registerTool(
    "google_drive_upload_from_url",
    {
      description: "Download a generated media file from a public HTTPS URL and stream it into the connected user's Google Drive. Use only URLs returned by trusted content-generation services. Maximum file size: 100 MB.",
      inputSchema: {
        source_url: z.string().url().describe("Public HTTPS download URL for the generated file."),
        name: z.string().min(1).max(180).describe("Destination filename in Google Drive."),
        mime_type: z.string().min(3).max(120).optional().describe("Optional MIME type, for example video/mp4 or audio/mpeg."),
      },
    },
    async ({ source_url, name, mime_type }) => {
      console.log("DRIVE_UPLOAD_DIAGNOSTIC", JSON.stringify({ build: "drive-upload-diag-1", name, nameLength: name?.length, nameCodePoints: [...(name || "")].map((c) => c.codePointAt(0)), sourceUrl: source_url }));
      try {
        const sourceUrl = new URL(source_url);
        const host = sourceUrl.hostname.toLowerCase();
        const blockedHost = host === "localhost" || host.endsWith(".localhost") || host.endsWith(".local") ||
          host === "127.0.0.1" || host === "::1" || host.startsWith("10.") || host.startsWith("192.168.") ||
          /^172\.(1[6-9]|2[0-9]|3[0-1])\./.test(host) || host === "169.254.169.254";
        if (sourceUrl.protocol !== "https:" || blockedHost || /^[0-9.]+$/.test(host) || host.includes(":")) {
          throw new Error("source_url must be a public HTTPS URL, not a local or IP address.");
        }
        if ((name.includes("/") || name.includes("\\") || /[\r\n]/.test(name))) throw new Error("Provide a filename without path separators.");
        const source = await fetch(sourceUrl.toString(), { method: "GET", redirect: "manual" });
        if (source.status >= 300 && source.status < 400) {
          await source.body?.cancel();
          throw new Error(`Source URL redirects (HTTP ${source.status}); redirects are not allowed.`);
        }
        if (!source.ok || !source.body) throw new Error(`Could not download source file: HTTP ${source.status}`);
        const rawLength = source.headers.get("content-length");
        const fileSize = rawLength ? Number(rawLength) : NaN;
        if (!Number.isFinite(fileSize) || fileSize <= 0 || fileSize > 100 * 1024 * 1024) {
          await source.body.cancel();
          throw new Error("The source must provide Content-Length and be no larger than 100 MB.");
        }
        const contentType = mime_type || source.headers.get("content-type")?.split(";")[0] || "application/octet-stream";
        const accessToken = await getDriveAccessToken(env);
        const start = await fetch("https://www.googleapis.com/upload/drive/v3/files?uploadType=resumable&fields=id,name,mimeType,size,webViewLink", {
          method: "POST",
          headers: {
            Authorization: `Bearer ${accessToken}`,
            "Content-Type": "application/json; charset=UTF-8",
            "X-Upload-Content-Type": contentType,
            "X-Upload-Content-Length": String(fileSize),
          },
          body: JSON.stringify({ name }),
        });
        if (!start.ok) {
          await source.body.cancel();
          const detail = await start.text();
          throw new Error(`Google Drive could not start the upload: ${detail.slice(0, 600)}`);
        }
        const uploadUrl = start.headers.get("Location");
        if (!uploadUrl) {
          await source.body.cancel();
          throw new Error("Google Drive did not return a resumable upload URL.");
        }
        const uploaded = await fetch(uploadUrl, {
          method: "PUT",
          headers: { "Content-Type": contentType, "Content-Length": String(fileSize) },
          body: source.body,
        });
        const result = await uploaded.json() as { id?: string; name?: string; mimeType?: string; size?: string; webViewLink?: string; error?: { message?: string } };
        if (!uploaded.ok || !result.id) throw new Error(result.error?.message || `Google Drive upload failed: HTTP ${uploaded.status}`);
        return { content: [{ type: "text" as const, text: JSON.stringify({ uploaded: true, source_host: host, ...result }, null, 2) }] };
      } catch (error) {
        return { content: [{ type: "text" as const, text: error instanceof Error ? error.message : "Google Drive media upload failed." }], isError: true as const };
      }
    },
  );


  server.registerTool(
    "google_drive_image_dimensions",
    {
      description: "Read a JPEG image created by this agency from Google Drive and report its exact pixel dimensions without requiring the user to download it.",
      inputSchema: {
        file_id: z.string().min(10).max(200).describe("Google Drive file ID from the image-generation result."),
      },
    },
    async ({ file_id }) => {
      try {
        const accessToken = await getDriveAccessToken(env);
        const response = await fetch(`https://www.googleapis.com/drive/v3/files/${encodeURIComponent(file_id)}?alt=media`, {
          headers: { Authorization: `Bearer ${accessToken}` },
        });
        if (!response.ok) {
          const detail = await response.text();
          throw new Error(`Could not read image from Google Drive: HTTP ${response.status}. ${detail.slice(0, 400)}`);
        }
        const bytes = new Uint8Array(await response.arrayBuffer());
        let width = 0;
        let height = 0;
        let format = "unknown";
        const isPng = bytes.length >= 24 && bytes[0] === 0x89 && bytes[1] === 0x50 && bytes[2] === 0x4e && bytes[3] === 0x47;
        const isJpeg = bytes.length >= 4 && bytes[0] === 0xff && bytes[1] === 0xd8;
        if (isPng) {
          format = "png";
          const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
          width = view.getUint32(16, false);
          height = view.getUint32(20, false);
        } else if (isJpeg) {
          format = "jpeg";
          let offset = 2;
          while (offset + 4 < bytes.length) {
            if (bytes[offset] !== 0xff) { offset++; continue; }
            while (offset < bytes.length && bytes[offset] === 0xff) offset++;
            const marker = bytes[offset++];
            if (marker === 0xd9 || marker === 0xda) break;
            if (marker === 0x01 || (marker >= 0xd0 && marker <= 0xd7)) continue;
            if (offset + 2 > bytes.length) break;
            const segmentLength = (bytes[offset] << 8) | bytes[offset + 1];
            if (segmentLength < 2 || offset + segmentLength > bytes.length) break;
            if ([0xc0,0xc1,0xc2,0xc3,0xc5,0xc6,0xc7,0xc9,0xca,0xcb,0xcd,0xce,0xcf].includes(marker)) {
              if (segmentLength < 7) break;
              height = (bytes[offset + 3] << 8) | bytes[offset + 4];
              width = (bytes[offset + 5] << 8) | bytes[offset + 6];
              break;
            }
            offset += segmentLength;
          }
        } else {
          throw new Error("The Drive file is not a supported PNG or JPEG image.");
        }
        if (!width || !height) throw new Error("Could not locate image pixel dimensions.");
        return { content: [{ type: "text" as const, text: JSON.stringify({
          file_id, format, width_px: width, height_px: height,
          aspect_ratio: `${width}:${height}`,
          exact_target_1080x1920: width === 1080 && height === 1920,
          file_size_bytes: bytes.length,
        }, null, 2) }] };
      } catch (error) {
        return { content: [{ type: "text" as const, text: error instanceof Error ? error.message : "Image dimension inspection failed." }], isError: true as const };
      }
    },
  );

  server.registerTool(
    "generate_image",
    {
      description: "Generate one cinematic image with Agnes Image 2.1 Flash and save it directly to the connected Google Drive. Uses AGNES_API_KEY and requests 1024x1792 PNG output. Returns the Drive file link.",
      inputSchema: {
        prompt: z.string().min(1).max(2048).describe("Detailed English image prompt for one test image."),
      },
    },
    async ({ prompt }) => {
      try {
        if (!env.AGNES_API_KEY) throw new Error("Add AGNES_API_KEY as a Cloudflare Worker secret, then redeploy.");
        const generated = await generateVerticalImage(env.AGNES_API_KEY, prompt.trim());
        if (!generated?.image) throw new Error("Agnes returned no image.");
        const binary = Uint8Array.from(atob(generated.image), (c) => c.charCodeAt(0));
        const accessToken = await getDriveAccessToken(env);
        const boundary = `drive_image_${crypto.randomUUID()}`;
        const name = `BehindDarkSea_${new Date().toISOString().replace(/[:.]/g, "-")}.png`;
        const metadata = { name, mimeType: generated.mimeType };
        const head = [
          `--${boundary}`,
          "Content-Type: application/json; charset=UTF-8",
          "",
          JSON.stringify(metadata),
          `--${boundary}`,
          `Content-Type: ${generated.mimeType}`,
          "",
        ].join("\r\n") + "\r\n";
        const tail = `\r\n--${boundary}--\r\n`;
        const body = new Blob([head, binary, tail]);
        const uploaded = await fetch(
          "https://www.googleapis.com/upload/drive/v3/files?uploadType=multipart&fields=id,name,mimeType,size,webViewLink",
          {
            method: "POST",
            headers: {
              Authorization: `Bearer ${accessToken}`,
              "Content-Type": `multipart/related; boundary=${boundary}`,
            },
            body,
          },
        );
        const result = await uploaded.json() as {
          id?: string; name?: string; mimeType?: string; size?: string;
          webViewLink?: string; error?: { message?: string };
        };
        if (!uploaded.ok || !result.id) {
          throw new Error(result.error?.message || `Google Drive upload failed: HTTP ${uploaded.status}`);
        }
        return {
          content: [{
            type: "text" as const,
            text: JSON.stringify({
              success: true,
              generated: true,
              uploaded: true,
              ...result,
              webViewLink: result.webViewLink || (result.id ? `https://drive.google.com/file/d/${result.id}/view` : undefined),
            }, null, 2),
          }],
        };
      } catch (error) {
        return {
          content: [{ type: "text" as const, text: error instanceof Error ? error.message : "Image generation failed." }],
          isError: true as const,
        };
      }
    },
  );


  server.registerTool(
    "generate_image_gemini",
    {
      description: "Generate one vertical 9:16 image with Gemini 3.1 Flash Image and save it to Google Drive. This is a single comparison test only; it does not start daily production.",
      inputSchema: { prompt: z.string().min(1).max(2048).describe("Detailed English prompt for one cinematic vertical image.") },
    },
    async ({ prompt }) => {
      try {
        if (!env.GEMINI_API_KEY) throw new Error("Add GEMINI_API_KEY as a Cloudflare Worker secret, then redeploy.");
        const generated = await generateGeminiVerticalImage(env.GEMINI_API_KEY, prompt.trim());
        const binary = Uint8Array.from(atob(generated.image), (c) => c.charCodeAt(0));
        const accessToken = await getDriveAccessToken(env);
        const boundary = `drive_gemini_${crypto.randomUUID()}`;
        const ext = generated.mimeType === "image/jpeg" ? "jpg" : "png";
        const name = `BehindDarkSea_Gemini_${new Date().toISOString().replace(/[:.]/g, "-")}.${ext}`;
        const head = [
          `--${boundary}`, "Content-Type: application/json; charset=UTF-8", "",
          JSON.stringify({ name, mimeType: generated.mimeType }),
          `--${boundary}`, `Content-Type: ${generated.mimeType}`, "",
        ].join("\r\n") + "\r\n";
        const body = new Blob([head, binary, `\r\n--${boundary}--\r\n`]);
        const uploaded = await fetch("https://www.googleapis.com/upload/drive/v3/files?uploadType=multipart&fields=id,name,mimeType,size,webViewLink", {
          method: "POST",
          headers: { Authorization: `Bearer ${accessToken}`, "Content-Type": `multipart/related; boundary=${boundary}` },
          body,
        });
        const result = await uploaded.json() as { id?: string; name?: string; mimeType?: string; size?: string; webViewLink?: string; error?: { message?: string } };
        if (!uploaded.ok || !result.id) throw new Error(result.error?.message || `Drive upload failed: HTTP ${uploaded.status}`);
        return { content: [{ type: "text" as const, text: JSON.stringify({ success: true, generated: true, uploaded: true, model: "gemini-3.1-flash-image", requested_aspect_ratio: "9:16", ...result, webViewLink: result.webViewLink || `https://drive.google.com/file/d/${result.id}/view` }, null, 2) }] };
      } catch (error) {
        return { content: [{ type: "text" as const, text: error instanceof Error ? error.message : "Gemini image generation failed." }], isError: true as const };
      }
    },
  );

  return server;
}

export default {
  async fetch(request: Request, env: Env, ctx: ExecutionContext): Promise<Response> {
    const url = new URL(request.url);

    if (url.pathname === "/health") return new Response("Behind The Dark Sea MCP is online | build=drive-upload-diag-1", { headers: { "content-type": "text/plain; charset=utf-8", "cache-control": "no-store" } });

    // Minimal public diagnostic: exposes only whether a Drive OAuth token is stored.
    // It does not return tokens, account details, file names, or any user content.
    if (url.pathname === "/drive/status" && request.method === "GET") {
      try {
        const raw = await env.OAUTH_KV.get("google_drive_token");
        if (!raw) return jsonResponse({ connected: false, status: "not_connected" });
        const token = JSON.parse(raw) as OAuthToken;
        return jsonResponse({
          connected: true,
          status: "token_saved",
          refresh_available: Boolean(token.refresh_token),
        });
      } catch {
        return jsonResponse({ connected: false, status: "status_check_failed" }, 500);
      }
    }


    if (url.pathname === "/drive/download" && request.method === "GET") {
      const authorization = request.headers.get("Authorization");
      const authorizedForAgency = Boolean(env.MCP_API_KEY) && authorization === `Bearer ${env.MCP_API_KEY}`;
      const authorizedForInstinct = Boolean(env.INSTINCT_DRIVE_PROXY_TOKEN) && authorization === `Bearer ${env.INSTINCT_DRIVE_PROXY_TOKEN}`;
      if (!authorizedForAgency && !authorizedForInstinct) {
        return new Response("Unauthorized", { status: 401, headers: { "WWW-Authenticate": "Bearer" } });
      }
      const fileId = url.searchParams.get("file_id");
      if (!fileId || !/^[A-Za-z0-9_-]{10,200}$/.test(fileId)) {
        return jsonResponse({ error: "A valid file_id is required." }, 400);
      }
      try {
        const accessToken = await getDriveAccessToken(env);
        const metadataResponse = await fetch(
          `https://www.googleapis.com/drive/v3/files/${encodeURIComponent(fileId)}?fields=id,name,mimeType,size`,
          { headers: { Authorization: `Bearer ${accessToken}` } },
        );
        const metadata = await metadataResponse.json() as { id?: string; name?: string; mimeType?: string; size?: string; error?: { message?: string } };
        if (!metadataResponse.ok || !metadata.id || !metadata.size) {
          return jsonResponse({ error: metadata.error?.message || `Drive metadata read failed: HTTP ${metadataResponse.status}` }, 502);
        }
        const response = await fetch(
          `https://www.googleapis.com/drive/v3/files/${encodeURIComponent(fileId)}?alt=media`,
          { headers: { Authorization: `Bearer ${accessToken}` } },
        );
        if (!response.ok || !response.body) {
          const detail = await response.text();
          return jsonResponse({ error: `Drive file download failed: HTTP ${response.status}`, detail: detail.slice(0, 500) }, 502);
        }
        const headers = new Headers({
          "content-type": metadata.mimeType || response.headers.get("content-type") || "application/octet-stream",
          "content-length": metadata.size,
          "cache-control": "no-store",
          "x-content-type-options": "nosniff",
        });
        return new Response(response.body, { status: 200, headers });
      } catch (error) {
        return jsonResponse({ error: error instanceof Error ? error.message : "Drive file download failed." }, 500);
      }
    }

    if (url.pathname === "/drive/verify-read" && request.method === "GET") {
      const expectedAuth = `Bearer ${env.MCP_API_KEY || ""}`;
      if (!env.MCP_API_KEY || request.headers.get("Authorization") !== expectedAuth) {
        return new Response("Unauthorized", { status: 401, headers: { "WWW-Authenticate": "Bearer" } });
      }
      const fileId = url.searchParams.get("file_id");
      if (!fileId || !/^[A-Za-z0-9_-]{10,200}$/.test(fileId)) {
        return jsonResponse({ error: "A valid file_id is required." }, 400);
      }
      try {
        const accessToken = await getDriveAccessToken(env);
        const metadataResponse = await fetch(
          `https://www.googleapis.com/drive/v3/files/${encodeURIComponent(fileId)}?fields=id,name,mimeType,size`,
          { headers: { Authorization: `Bearer ${accessToken}` } },
        );
        const metadata = await metadataResponse.json() as { id?: string; name?: string; mimeType?: string; size?: string; error?: { message?: string } };
        if (!metadataResponse.ok || !metadata.id) {
          return jsonResponse({ error: metadata.error?.message || `Drive metadata read failed: HTTP ${metadataResponse.status}` }, 502);
        }
        const contentResponse = await fetch(
          `https://www.googleapis.com/drive/v3/files/${encodeURIComponent(fileId)}?alt=media`,
          { headers: { Authorization: `Bearer ${accessToken}` } },
        );
        if (!contentResponse.ok) {
          const detail = await contentResponse.text();
          return jsonResponse({ error: `Drive content read failed: HTTP ${contentResponse.status}`, detail: detail.slice(0, 500) }, 502);
        }
        const content = await contentResponse.text();
        return jsonResponse({
          readable: true,
          file: metadata,
          content_length: new TextEncoder().encode(content).length,
          content_preview: content.slice(0, 300),
        });
      } catch (error) {
        return jsonResponse({ error: error instanceof Error ? error.message : "Drive read verification failed." }, 500);
      }
    }

    if (url.pathname === "/drive/upload" && request.method === "POST") {
      const expectedUploadAuth = `Bearer ${env.MCP_API_KEY || ""}`;
      if (!env.MCP_API_KEY || request.headers.get("Authorization") !== expectedUploadAuth) {
        return new Response("Unauthorized", { status: 401, headers: { "WWW-Authenticate": "Bearer" } });
      }
      try {
        const fileName = request.headers.get("X-File-Name")?.trim();
        const mimeType = request.headers.get("Content-Type") || "application/octet-stream";
        const rawLength = request.headers.get("Content-Length");
        const fileSize = rawLength ? Number(rawLength) : NaN;
        if (!fileName || fileName.length > 180 || (fileName.includes("/") || fileName.includes("\\") || /[\r\n]/.test(fileName))) {
          return jsonResponse({ error: "Provide a valid X-File-Name header (max 180 characters)." }, 400);
        }
        if (!Number.isFinite(fileSize) || fileSize <= 0 || fileSize > 100 * 1024 * 1024) {
          return jsonResponse({ error: "Upload must include Content-Length and be no larger than 100 MB." }, 413);
        }
        if (!request.body) return jsonResponse({ error: "Upload body is empty." }, 400);
        const accessToken = await getDriveAccessToken(env);
        const start = await fetch("https://www.googleapis.com/upload/drive/v3/files?uploadType=resumable&fields=id,name,mimeType,size,webViewLink", {
          method: "POST",
          headers: {
            Authorization: `Bearer ${accessToken}`,
            "Content-Type": "application/json; charset=UTF-8",
            "X-Upload-Content-Type": mimeType,
            "X-Upload-Content-Length": String(fileSize),
          },
          body: JSON.stringify({ name: fileName }),
        });
        if (!start.ok) {
          const detail = await start.text();
          return jsonResponse({ error: "Google Drive could not start the upload.", detail: detail.slice(0, 1000) }, 502);
        }
        const uploadUrl = start.headers.get("Location");
        if (!uploadUrl) return jsonResponse({ error: "Google Drive did not return a resumable upload URL." }, 502);
        const uploaded = await fetch(uploadUrl, {
          method: "PUT",
          headers: { "Content-Type": mimeType, "Content-Length": String(fileSize) },
          body: request.body,
        });
        const result = await uploaded.json() as { id?: string; name?: string; mimeType?: string; size?: string; webViewLink?: string; error?: { message?: string } };
        if (!uploaded.ok || !result.id) {
          return jsonResponse({ error: result.error?.message || `Google Drive upload failed: HTTP ${uploaded.status}` }, 502);
        }
        return jsonResponse({ uploaded: true, ...result });
      } catch (error) {
        return jsonResponse({ error: error instanceof Error ? error.message : "Drive upload failed." }, 500);
      }
    }

    if (url.pathname === "/oauth/callback" && request.method === "GET") {
      const code = url.searchParams.get("code");
      const state = url.searchParams.get("state");
      const oauthError = url.searchParams.get("error");
      if (oauthError) return new Response(`Google authorization was not completed: ${oauthError}. You can close this page.`, { status: 400 });
      if (!code || !state || !env.OAUTH_KV || !env.GOOGLE_CLIENT_ID || !env.GOOGLE_CLIENT_SECRET) {
        return new Response("Missing OAuth configuration or callback parameters. You can close this page.", { status: 400 });
      }
      const stateKey = `google_oauth_state:${state}`;
      const savedState = await env.OAUTH_KV.get(stateKey);
      if (!savedState) return new Response("This authorization link has expired or was already used. Start the connection again in Claude.", { status: 400 });
      await env.OAUTH_KV.delete(stateKey);
      const body = new URLSearchParams({
        code,
        client_id: env.GOOGLE_CLIENT_ID,
        client_secret: env.GOOGLE_CLIENT_SECRET,
        redirect_uri: OAUTH_REDIRECT_URI,
        grant_type: "authorization_code",
      });
      const tokenResponse = await fetch(GOOGLE_TOKEN_URL, {
        method: "POST",
        headers: { "content-type": "application/x-www-form-urlencoded" },
        body,
      });
      const tokenData = await tokenResponse.json() as { access_token?: string; refresh_token?: string; expires_in?: number; token_type?: string; scope?: string; error?: string; error_description?: string };
      if (!tokenResponse.ok || !tokenData.access_token) {
        return new Response(`Google token exchange failed: ${tokenData.error_description || tokenData.error || tokenResponse.statusText}. Return to Claude and start the connection again.`, { status: 400 });
      }
      const previousRaw = await env.OAUTH_KV.get("google_drive_token");
      const previous: OAuthToken = previousRaw ? JSON.parse(previousRaw) as OAuthToken : { access_token: "", expires_at: 0 };
      const token: OAuthToken = {
        access_token: tokenData.access_token,
        refresh_token: tokenData.refresh_token || previous.refresh_token,
        expires_at: Date.now() + (tokenData.expires_in || 3600) * 1000,
        token_type: tokenData.token_type,
        scope: tokenData.scope,
      };
      await env.OAUTH_KV.put("google_drive_token", JSON.stringify(token));
      return new Response("<!doctype html><html><head><meta charset=utf-8><title>Drive connected</title></head><body style='font-family:Arial,sans-serif;padding:32px'><h2>Google Drive connected successfully</h2><p>You can close this page and return to Claude.</p></body></html>", {
        headers: { "content-type": "text/html; charset=utf-8", "cache-control": "no-store" },
      });
    }


    if (url.pathname === "/ai/generate-image-agnes-2k" && request.method === "POST") {
      const expectedImageAuth = `Bearer ${env.IMAGE_API_KEY || ""}`;
      if (!env.IMAGE_API_KEY || request.headers.get("Authorization") !== expectedImageAuth) {
        return jsonResponse({ error: "Unauthorized" }, 401);
      }
      try {
        const input = await request.json() as { prompt?: unknown };
        if (typeof input.prompt !== "string" || input.prompt.trim().length < 1 || input.prompt.length > 2048) {
          return jsonResponse({ error: "prompt must be a non-empty string of at most 2048 characters." }, 400);
        }
        if (!env.AGNES_API_KEY) throw new Error("AGNES_API_KEY is not configured.");
        const controller = new AbortController();
        const timeout = setTimeout(() => controller.abort(), 180000);
        let generatedResponse: Response;
        let result: { data?: Array<{ b64_json?: string | null }>; error?: { message?: string }; message?: string };
        try {
          generatedResponse = await fetch("https://apihub.agnes-ai.com/v1/images/generations", {
            method: "POST",
            headers: { Authorization: `Bearer ${env.AGNES_API_KEY}`, "Content-Type": "application/json" },
            body: JSON.stringify({
              model: "agnes-image-2.5-flash",
              prompt: input.prompt.trim(),
              size: "2K",
              ratio: "9:16",
              return_base64: true,
            }),
            signal: controller.signal,
          });
          const raw = await generatedResponse.text();
          if (raw.length > 18 * 1024 * 1024) throw new Error("Agnes response exceeded the 18 MB safety limit.");
          try { result = JSON.parse(raw) as typeof result; }
          catch {
            const requestId = generatedResponse.headers.get("x-request-id") || generatedResponse.headers.get("request-id") || undefined;
            const contentType = generatedResponse.headers.get("content-type") || "unknown";
            const preview = raw.slice(0, 500).replace(/\\s+/g, " ");
            const detail = `Agnes returned a non-JSON response (HTTP ${generatedResponse.status}; content-type=${contentType}; body_preview=${preview || "empty"}).`;
            console.error("AGNES_NON_JSON_RESPONSE", JSON.stringify({ status: generatedResponse.status, requestId, contentType, bodyPreview: preview }));
            throw new AgnesUpstreamError(detail, 502, requestId);
          }
        } finally {
          clearTimeout(timeout);
        }
        if (!generatedResponse!.ok) {
          const requestId = generatedResponse!.headers.get("x-request-id") || generatedResponse!.headers.get("request-id") || undefined;
          const detail = result!.error?.message || result!.message || `Agnes returned HTTP ${generatedResponse!.status}`;
          console.error("AGNES_UPSTREAM_ERROR", JSON.stringify({ status: generatedResponse!.status, requestId, detail: detail.slice(0, 1200) }));
          throw new AgnesUpstreamError(detail, generatedResponse!.status, requestId);
        }
        const image = result!.data?.[0]?.b64_json;
        if (!image || image.length > 16_800_000) throw new Error("Agnes returned no image or the Base64 image exceeded the safety limit.");
        return jsonResponse({ success: true, generated: true, model: "agnes-image-2.5-flash", requested_size: "2K", requested_ratio: "9:16", mimeType: "image/png", image });
      } catch (error) {
        if (error instanceof AgnesUpstreamError) {
          return jsonResponse({ error: error.message, upstream_status: error.status, request_id: error.requestId || null }, error.status);
        }
        const message = error instanceof Error ? error.message : "Agnes 2K image generation failed.";
        console.error("AGNES_PROXY_ERROR", message);
        return jsonResponse({ error: message, upstream_status: null }, 502);
      }
    }

    if (url.pathname === "/ai/generate-image" && request.method === "POST") {
      const expectedImageAuth = `Bearer ${env.IMAGE_API_KEY || ""}`;
      if (!env.IMAGE_API_KEY || request.headers.get("Authorization") !== expectedImageAuth) {
        return jsonResponse({ error: "Unauthorized" }, 401);
      }
      try {
        const input = await request.json() as { prompt?: unknown; steps?: unknown };
        if (typeof input.prompt !== "string" || input.prompt.trim().length < 1 || input.prompt.length > 2048) {
          return jsonResponse({ error: "prompt must be a non-empty string of at most 2048 characters." }, 400);
        }
        if (!env.AGNES_API_KEY) throw new Error("AGNES_API_KEY is not configured.");
        const generated = await generateVerticalImage(env.AGNES_API_KEY, input.prompt.trim());
        if (!generated?.image) throw new Error("Agnes returned no image.");
        const binary = Uint8Array.from(atob(generated.image), (c) => c.charCodeAt(0));
        const accessToken = await getDriveAccessToken(env);
        const boundary = `drive_image_${crypto.randomUUID()}`;
        const name = `BehindDarkSea_${new Date().toISOString().replace(/[:.]/g, "-")}.png`;
        const metadata = { name, mimeType: generated.mimeType };
        const head = [
          `--${boundary}`,
          "Content-Type: application/json; charset=UTF-8",
          "",
          JSON.stringify(metadata),
          `--${boundary}`,
          `Content-Type: ${generated.mimeType}`,
          "",
        ].join("\r\n") + "\r\n";
        const tail = `\r\n--${boundary}--\r\n`;
        const body = new Blob([head, binary, tail]);
        const uploaded = await fetch(
          "https://www.googleapis.com/upload/drive/v3/files?uploadType=multipart&fields=id,name,mimeType,size,webViewLink",
          {
            method: "POST",
            headers: {
              Authorization: `Bearer ${accessToken}`,
              "Content-Type": `multipart/related; boundary=${boundary}`,
            },
            body,
          },
        );
        const result = await uploaded.json() as {
          id?: string; name?: string; mimeType?: string; size?: string;
          webViewLink?: string; error?: { message?: string };
        };
        if (!uploaded.ok || !result.id) {
          throw new Error(result.error?.message || `Google Drive upload failed: HTTP ${uploaded.status}`);
        }
        return jsonResponse({
          success: true,
          generated: true,
          uploaded: true,
          ...result,
          webViewLink: result.webViewLink || `https://drive.google.com/file/d/${result.id}/view`,
        });
      } catch (error) {
        return jsonResponse({ error: error instanceof Error ? error.message : "Image generation failed." }, 500);
      }
    }

    if (url.pathname !== "/mcp") return new Response("Not found", { status: 404 });
    const expected = `Bearer ${env.MCP_API_KEY || ""}`;
    if (!env.MCP_API_KEY || request.headers.get("Authorization") !== expected) {
      return new Response("Unauthorized", { status: 401, headers: { "WWW-Authenticate": "Bearer" } });
    }
    return createMcpHandler(() => createServer(env))(request, env, ctx);
  },
} satisfies ExportedHandler<Env>;
