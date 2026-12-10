# Private J: reply bridge

Use this only with a business number and personal sender you control, in a private directory on a trusted computer. It is a separate text request to the selected CLI with your local sign-in, not a link to a running chat or an unattended computer-control tool. Only send information you consent to share with Kapso, Meta and the selected AI provider. Usage limits, provider terms and charges apply. A ChatGPT or Claude web tab alone is insufficient.

## Run the setup for the owner

1. Complete START.md. Use the installed skill folder as the working directory. Verify a recent native Codex CLI or Claude Code executable and its sign-in. This uses Python 3.10+ and the standard library. CLI flags can change. Review local hooks, extensions and account settings. Use a dedicated OS profile if strong isolation is needed. Do not run as administrator.
2. Choose ONE transport. With Codex use its authorized MCP server named kapso at https://api.kapso.ai/mcp. This experimental adapter needs app-server support for mcpServer/tool/call. For Claude Code alone use the Kapso API proxy with KAPSO_API_KEY injected privately into the local process from a secret manager, never via chat, shell history or git. The REST path reads recent inbound history for this business number before locally filtering the owner. Prefer a dedicated number. REST has not been verified against a live project here. If Codex is also installed and connected, Claude can use its OAuth transport instead. Confirm the selected project, number and required read/send rights separately. Do not broaden access silently.
3. Run ONE matching command below in the owner's interactive terminal. The owner enters their personal WhatsApp number with country code (digits only) and the business phone number **ID** from Kapso, not its display number. Check both against the previous inbound test. The file is created exclusively. Do not overwrite an existing setup.

```sh
python -B scripts/bridge.py --init codex
python -B scripts/bridge.py --init claude
python -B scripts/bridge.py --init claude --transport oauth
```

4. Ask the owner to send a new private message to the business number, e.g. `J: What is 21 times 4?`. Run `python -B scripts/bridge.py`. This is a read-only inbox check. Expect one eligible item. If idle, verify sender, exact uppercase prefix, routing and time. Only messages newer than setup and at most 30 minutes old qualify.
5. Before any send, explain the provider and recipient. Get explicit permission to process and reply to matching private messages. For a single test keep exactly one eligible message and do not send others during testing. Run `python -B scripts/bridge.py --live`. Verify the result independently in the recipient's WhatsApp and the Kapso Inbox. An accepted API call is not delivery. If uncertain, inspect the Inbox before sending another request. Do not replay the same input.
6. Only with standing permission, run `python -B scripts/bridge.py --live --watch` in one terminal on one computer. Polls every 30 seconds while awake and connected. Stop with Ctrl+C. No autostart is installed. Failed or ambiguous events remain reserved without retries. OAuth checks the outgoing conversation if the API receipt is ambiguous. At the rolling limit (default 10 reservations in 24 hours), polling slows to every five minutes until capacity returns. Requests older than 30 minutes expire. Authentication expires. Check status output. A connectivity error retries after 90 seconds. Do not run duplicate copies or use separate databases for the same number.

The config in ~/.whatsapp-assistant/bridge.json contains identifiers. Keep it and events.db private and out of synced folders. SQLite keeps a hash of each reserved ID, time and state, not message bodies. External providers and local CLI logs can retain data. A crash after reservation can skip a reply by design. The bridge does not handle attachments, groups, forwarded tasks to third parties, prior chat context or scheduled reminders. Disable by stopping the process and revoking access in the provider if needed.

[Kapso MCP](https://docs.kapso.ai/docs/whatsapp/mcp) · [Kapso SDK](https://www.npmjs.com/package/@kapso/whatsapp-cloud-api)
