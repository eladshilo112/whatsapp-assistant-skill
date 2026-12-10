# Private J: reply bridge

Use this only with a business number and personal sender you control, in a private directory on a trusted computer. It is a separate text request to the selected CLI with your local sign-in, not a link to a running chat or an unattended computer-control tool. Only send information you consent to share with Kapso, Meta and the selected AI provider. Usage limits, provider terms and charges apply. A ChatGPT or Claude web tab alone is insufficient.

## Run one command from a reviewed checkout

| Native client | Private terminal command | WhatsApp connection |
| --- | --- | --- |
| Codex | `python -B guided.py codex --connect` | Codex OAuth |
| Claude Code | `python -B guided.py claude --connect` | Kapso REST key |
| Claude Code with an existing Codex login | `python -B guided.py claude --connect --transport oauth` | Codex OAuth, Claude answers |

Use --config with the same absolute private file every time when overriding the default. The wizard installs in ~/.agents/skills or ~/.claude/skills. The desktop client may need a restart to discover the skill. The terminal wizard can continue immediately.

**OAuth.** Use the official kapso server at https://api.kapso.ai/mcp. The wizard checks the existing endpoint, asks before registering a missing one and uses the official login. Select the intended project. Only connected production numbers with inbound processing appear. The adapter uses the experimental Codex app-server. If the server has stale access, run `codex mcp login kapso` after permission, select the correct project and repeat. Review read and send permissions separately.

**REST.** Claude Code alone requires a Kapso API key. Enter it at the hidden prompt or inject KAPSO_API_KEY privately through a secret manager. Enter the business Phone Number ID, not the display number. REST reads recent history of that business number before filtering locally. Use a dedicated number. This route has synthetic tests only. A manually launched watcher needs the key in its process environment. Claude MCP sign-in alone does not supply this key.

**Pair.** In your terminal enter the personal sender as digits with country code. Send the exact PAIR text shown to your business number privately and press Enter. A five-minute challenge expires after use. No model call or reply is made for PAIR. The file is created only after an exact sender, destination, timestamp and challenge match. Existing settings are reused. An older manual setup may not have pairing history. Check the masked identifiers. Restart pairing with a separate private folder only after stopping the previous watcher.

**Verify.** Send the exact fresh private J: TEST- challenge displayed by the wizard. This prefix is reserved. Other pending requests are excluded from testing. The wizard only starts watching new requests after approval. The wizard checks the eligible count before authorizing one specific message. Check your handset independently. Only confirm continuous operation if you want the selected CLI to process matching messages and reply automatically. Keep the terminal open. To resume an already authorized watcher directly from the installed skill directory use `python -B scripts/bridge.py --live --watch`. Never pass --live for diagnosis.

**Maintenance.** Run `python -B guided.py codex --doctor` to verify an installed version, CLI login, account and read access. Use claude for Claude Code. REST diagnostics require explicit consent to read recent history across senders before local filtering. Stop the watcher before upgrading. Preview --upgrade --dry-run before --upgrade. Backups are outside the skills directory. For rollback, stop the service, move the new skill aside and restore the backup as whatsapp-assistant. To uninstall, stop the process and move the skill out of the skills directory. Disconnect provider access separately. Keep your private folder for recovery.

Polls every 30 seconds while awake and connected. Stop with Ctrl+C. No autostart is installed. Failed or ambiguous events remain reserved without retries. OAuth checks the outgoing conversation if the API receipt is ambiguous. At the rolling limit (default 10 reservations in 24 hours), polling slows to every five minutes until capacity returns. Requests older than 30 minutes expire. Authentication expires. Check status output. A connectivity error retries after 90 seconds. Do not run duplicate copies or use separate databases for the same number.

The config in ~/.whatsapp-assistant/bridge.json contains identifiers. Keep it and events.db private and out of synced folders. SQLite keeps a hash of each reserved ID, time and state, not message bodies. External providers and local CLI logs can retain data. A crash after reservation can skip a reply by design. The bridge does not handle attachments, groups, forwarded tasks to third parties, prior chat context or scheduled reminders. Disable by stopping the process and revoking access in the provider if needed.

[Kapso MCP](https://docs.kapso.ai/docs/whatsapp/mcp) · [Kapso SDK](https://www.npmjs.com/package/@kapso/whatsapp-cloud-api)
