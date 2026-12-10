# WhatsApp Assistant

## מתחילים כאן

במחשב פותחים את Codex או Claude Code בתיקייה חדשה עם גישה למסוף. מעתיקים את כל התיבה לשיחה ושולחים. אפשר גם לצרף צילום ברור שלה לכלי שתומך בתמונות. אם קיבלתם צילום בטלפון, סרקו את הקוד או פתחו את הקישור בתיאור הסרטון.

```text
Connect my WhatsApp to Codex or Claude Code.
https://github.com/eladshilo112/whatsapp-assistant-skill
Review the code. Follow START.md in Hebrew.
Install and test the private J: reply bridge.
Ask before changes to accounts, charges or sends.
```

העוזר יבדוק את הקוד, יתקין את הסקיל וילווה אתכם בחיבור לחשבון שלכם. אתם מתחברים בדפדפן, בוחרים פרויקט ומאשרים הרשאות. בסוף שולחים מהטלפון הודעת ניסיון פרטית ובודקים שהיא הגיעה לתיבה הנכונה. אל תדביקו מפתחות, סיסמאות או קודי אימות בשיחה.

ההתקנה דורשת Python 3.10 ומעלה עם SQLite. זמינות מספר ומחיר תלויים בחשבון. אפשר להפעיל מענה אישי כל עוד המחשב ער והתהליך פועל. רק הודעות פרטיות מהמספר שהגדרתם שמתחילות ב־`J:` עוברות לכלי שבחרתם. כל פנייה היא שיחה חדשה. אפשר לבקש ניסוח, הסבר או חישוב. אין גישה לשיחה קיימת, שליטה מרחוק במחשב או ניהול אוטומטי של קבוצה. [שלבי ההקמה ובדיקת החיבור](START.md)

An independent MIT-licensed skill for Claude Code and Codex. Follow the guided Kapso business-number setup or use an offline Python queue for questions an admin selects from an existing WhatsApp group. The offline queue never sends. The optional [personal bridge](BRIDGE.md) can reply to its owner after explicit activation.

## Quick start

Review the source first. The bridge requires an authenticated native Codex or Claude Code CLI and Kapso access. Usage limits and fees may apply. Run these commands in a terminal with Git and Python 3.10+. Choose either `codex` or `claude` on the last two lines.

```sh
git clone https://github.com/eladshilo112/whatsapp-assistant-skill.git
cd whatsapp-assistant-skill
python install.py codex --dry-run
python install.py codex
```

The installer refuses to overwrite a skill. Restart the client and invoke `$whatsapp-assistant` in Codex or `/whatsapp-assistant` in Claude Code. Use the official OAuth flow in the linked guide to connect your own project. The open-source code does not include a hosted service, a phone number, or permission to manage existing groups. To uninstall, move the installed skill directory out of the skills folder. Disconnect Kapso separately in your client if desired. Your private queue remains on disk.

Use Python 3.10+ with SQLite. From a checkout of `eladshilo112/whatsapp-assistant-skill`, copy the entire `skills/whatsapp-assistant` directory into `~/.agents/skills/` for Codex or `~/.claude/skills/` for Claude Code. Create the parent directory if needed and check for an existing installation before copying. Restart the client. Ask “Use whatsapp-assistant to check local prerequisites and guide me through Kapso sign-in.” See [the setup and troubleshooting guide](skills/whatsapp-assistant/SKILL.md).

## התחלה מהירה

התקינו פייתון בגרסה 3.10 ומעלה עם תמיכה ב־SQLite. העתיקו את התיקייה המלאה `skills/whatsapp-assistant` לתוך `~/.agents/skills/` עבור קודקס או לתוך `~/.claude/skills/` עבור קלוד קוד. פתחו את הלקוח מחדש ובקשו ״השתמש בסקיל whatsapp-assistant כדי לבדוק את ההתקנה ולהדריך אותי בחיבור ל־Kapso״.

לקבוצה קיימת, מנהל הקבוצה בוחר שאלות שהכותבים הסכימו להעביר לבדיקה ומסיר פרטים מזהים. הדוגמה הבאה משתמשת בשאלות בדיקה בלבד. הפקודה הראשונה בודקת את הסביבה המקומית. בהמשך מכניסים שאלות לתור, בודקים את סדר הטיפול, שומרים טיוטה וסוגרים שאלה אחרי אישור המנהל. השליחה נשארת בידי המנהל.

## Offline demo

Run from the repository root in a fresh private directory checkout using a POSIX shell or PowerShell 7 with UTF-8 pipes. Use a fresh database for this example. With existing records, substitute the ID returned by review.

```sh
cd skills/whatsapp-assistant
python -X utf8 scripts/assistant.py check
echo "Where is the demo?" | python -X utf8 scripts/assistant.py --db demo.db import --consent
echo "Where is the demo?" | python -X utf8 scripts/assistant.py --db demo.db import --consent
echo "Is the demo cancelled?" | python -X utf8 scripts/assistant.py --db demo.db import --consent --urgent
python -X utf8 scripts/assistant.py --db demo.db review
echo "I will check with the organizer." | python -X utf8 scripts/assistant.py --db demo.db draft 2
python -X utf8 scripts/assistant.py --db demo.db close 2
python -X utf8 scripts/assistant.py --db demo.db status
```

Expect one open and one closed item. For real use, redirect selected, anonymized UTF-8 text via stdin from a trusted local source outside the checkout. Avoid shell history and shared terminals. Import one question per line, up to 4,000 normalized characters per line and 64 KiB per batch. Control and formatting characters are rejected. NFC and whitespace normalization collapse duplicates across open and closed items. First priority wins. Use separate databases per group or review period.

The default database is `~/.whatsapp-assistant/queue.db`. SQLite stores plaintext including closed questions and drafts. Restrict access using OS permissions, avoid cloud sync and apply your retention policy. Review prints open content. Only share with a model if participants authorized that processing. The consent flag records an operator decision at invocation time and does not verify permission.

## Verify

From the repository root run `python -B -m unittest discover -s tests -v`. Tests copy the skill to a temporary installation and exercise the CLI with synthetic input. Live authentication, delivery and group access require separate verification.

[Kapso MCP](https://docs.kapso.ai/docs/whatsapp/mcp) · [Instant setup](https://docs.kapso.ai/docs/platform/phone-numbers/instant-setup) · [Meta Groups API](https://developers.facebook.com/docs/whatsapp/cloud-api/groups/)
