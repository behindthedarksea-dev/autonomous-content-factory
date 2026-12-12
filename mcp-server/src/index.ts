import { McpServer } from "@modelcontextprotocol/server";
import { createMcpHandler } from "agents/mcp/server";
import { z } from "zod";

interface Env {
  MCP_API_KEY: string;
  GITHUB_TOKEN: string;
  GITHUB_REPOSITORY?: string;
}

function createServer(env: Env) {
  const server = new McpServer({
    name: "Behind The Dark Sea Content Agency",
    version: "1.0.0",
  });

  server.registerTool(
    "agency_status",
    {
      description: "Check the content agency repository and daily generation workflow status.",
      inputSchema: {},
    },
    async () => {
      const repo = env.GITHUB_REPOSITORY || "behindthedarksea-dev/autonomous-content-factory";
      const response = await fetch(`https://api.github.com/repos/${repo}/actions/runs?per_page=1`, {
        headers: { Authorization: `Bearer ${env.GITHUB_TOKEN}`, Accept: "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "behind-the-dark-sea-agent" },
      });
      if (!response.ok) { const detail = await response.text(); return { content: [{ type: "text", text: `GitHub status check failed: HTTP ${response.status}. GitHub response: ${detail.slice(0, 1200)}. Check that GITHUB_TOKEN is the fine-grained PAT for this repository and has Actions: Read-only (or Read and write) and Metadata: Read-only.` }], isError: true }; }
      const data = await response.json() as { workflow_runs?: Array<{ name: string; status: string; conclusion: string | null; html_url: string; created_at: string }> };
      const run = data.workflow_runs?.[0];
      return { content: [{ type: "text", text: JSON.stringify({ repository: repo, latest_workflow: run ?? null, note: "This reports GitHub workflow status. MP4 production and publishing are separate pipeline capabilities and must be enabled before they can be reported as complete." }, null, 2) }] };
    },
  );

  server.registerTool(
    "start_daily_content_job",
    {
      description: "Start the existing GitHub Actions content-generation workflow on demand.",
      inputSchema: { confirm: z.boolean().describe("Must be true to start the job.") },
    },
    async ({ confirm }) => {
      if (!confirm) return { content: [{ type: "text", text: "No job was started. Set confirm=true when the user explicitly requests production." }] };
      const repo = env.GITHUB_REPOSITORY || "behindthedarksea-dev/autonomous-content-factory";
      const response = await fetch(`https://api.github.com/repos/${repo}/actions/workflows/daily.yml/dispatches`, {
        method: "POST",
        headers: { Authorization: `Bearer ${env.GITHUB_TOKEN}`, Accept: "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28", "Content-Type": "application/json" },
        body: JSON.stringify({ ref: "main" }),
      });
      if (response.status !== 204) {
        const detail = await response.text();
        return { content: [{ type: "text", text: `Could not start workflow (${response.status}): ${detail.slice(0, 500)}` }], isError: true };
      }
      return { content: [{ type: "text", text: "تم إرسال طلب تشغيل مولّد المحتوى إلى GitHub Actions على فرع main. استخدم agency_status لمتابعة التنفيذ. هذا لا يعني أن ملف MP4 أصبح جاهزًا؛ حالة إنتاج الفيديو ستظهر بعد إضافة مراحل الفيديو إلى خط الإنتاج." }] };
    },
  );

  return server;
}

export default {
  async fetch(request: Request, env: Env, ctx: ExecutionContext): Promise<Response> {
    const url = new URL(request.url);
    if (url.pathname === "/health") return new Response("Behind The Dark Sea MCP is online", { headers: { "content-type": "text/plain; charset=utf-8" } });
    if (url.pathname !== "/mcp") return new Response("Not found", { status: 404 });
    const expected = `Bearer ${env.MCP_API_KEY || ""}`;
    if (!env.MCP_API_KEY || request.headers.get("Authorization") !== expected) {
      return new Response("Unauthorized", { status: 401, headers: { "WWW-Authenticate": "Bearer" } });
    }
    return createMcpHandler(() => createServer(env))(request, env, ctx);
  },
} satisfies ExportedHandler<Env>;
