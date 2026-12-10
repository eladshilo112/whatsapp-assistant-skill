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

## חיבור בהפעלה אחת

פותחים מסוף פרטי בתיקיית המאגר שנבדקה ובוחרים פקודה אחת. דרושים Git וכלי שורת הפקודה של העוזר הרצוי.

| הכלי שלכם | הפקודה |
| --- | --- |
| Codex | `python -B guided.py codex --connect` |
| Claude Code עם מפתח Kapso | `python -B guided.py claude --connect` |
| Claude Code עם חיבור Kapso של Codex | `python -B guided.py claude --connect --transport oauth` |

1. מאשרים את החשבון והפרויקט בדפדפן. אם אין מספר פעיל, נכנסים ל־[Kapso](https://app.kapso.ai), בוחרים Phone Numbers ואז ‎+ Number, בודקים מחיר ותנאים, משלימים אימות ב־Meta וחוזרים לאותה פקודה.
2. בחיבור של Codex בוחרים מספר עסקי לפי הספרות האחרונות. במסלול המפתח מזינים את Phone Number ID. במסלול המפתח נקראות הודעות מכל השולחים במספר העסקי והן מסוננות במחשב. מומלץ מספר ייעודי. את המספר האישי מקלידים בספרות בלבד עם קידומת מדינה. בישראל מתחילים ב־972 ומשמיטים את האפס הראשון.
3. שולחים מהטלפון האישי למספר העסקי את הודעת PAIR המופיעה בחלון. היא תקפה לחמש דקות. זו הודעת בדיקה. קוד אימות של ספק נשאר אצלכם.
4. אחרי הצימוד שולחים בדיוק את השורה החדשה שמתחילה ב־`J: TEST-` ומופיעה בחלון. מאשרים בדיקה של הודעה יחידה, בודקים את התשובה בטלפון ורק אז מחליטים אם להשאיר את המענה פעיל. עוצרים באמצעות Ctrl+C.

להמשך מריצים את אותה פקודה. בדיקת חיבור ללא שליחה זמינה באמצעות `python -B guided.py codex --doctor`. לשדרוג מתחילים ב־`python -B guided.py codex --upgrade --dry-run`. עוצרים את השירות ומסירים את הדגל האחרון אחרי בדיקת היעד. המתקין מגבה גרסאות מוכרות ושומר התקנה מותאמת ללא שינוי. בקלוד קוד מחליפים את codex ב־claude.

## Quick start

Review [START.md](START.md) and [connection modes](BRIDGE.md). The software does not include a number, hosting or provider credits.

```sh
git clone https://github.com/eladshilo112/whatsapp-assistant-skill.git
cd whatsapp-assistant-skill
python -B guided.py codex --dry-run
python -B guided.py codex --connect
```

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
