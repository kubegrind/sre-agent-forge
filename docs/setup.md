# Setup

## Requirements
- Python 3.11 or later for MCP servers using FastMCP
- Node.js 20 or later for MCP servers using the TypeScript SDK
- Claude Desktop or Claude Code for local testing

## Local development
1. Clone the repo
2. For a Python MCP server: `cd mcp-servers/<name>` then `pip install -r requirements.txt --break-system-packages`
3. For a Node MCP server: `cd mcp-servers/<name>` then `npm install`
4. Register the server in your Claude Desktop config to test locally

## Adding a new skill
1. Create a folder under `skills/`
2. Add a `SKILL.md` following `docs/skill-template.md`
3. Test triggering with real prompts before committing

## Adding a new MCP server
1. Create a folder under `mcp-servers/`
2. Include a README with setup steps and tool list
3. Never commit real credentials, use `.env` and keep it in `.gitignore`

## Adding a new agent
1. Create a folder under `agents/`
2. Document which skills and MCP tools it depends on
3. Include a short runbook of what the agent does end to end
