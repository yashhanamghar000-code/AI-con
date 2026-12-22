# Admiro email on Zoho Mail (admiro.live, DNS at GoDaddy)

This guide sets up three mailboxes on Zoho Mail for the `admiro.live` domain:

| Mailbox | For |
|---|---|
| `admin@admiro.live` | The admin login of the website (`ADMIN_EMAIL`) and official mail |
| `yash.h@admiro.live` | Yash |
| `om.j@admiro.live` | Om |

It takes about 30 minutes. DNS changes usually work within an hour; sometimes they take up to 24 hours.
Do the steps on a laptop. You need the GoDaddy login (where admiro.live is registered).

> **Passwords:** each person sets their own mailbox password. Never send passwords in WhatsApp or chat.
> Turn on two-step login (Zoho: *My Account → Security → Multi-Factor Authentication*) for all three.
> The website's admin password (`ADMIN_PASSWORD_HASH`) must be **different** from the `admin@` mailbox password.

---

## 1. Create the Zoho Mail organisation

1. Open **zoho.com/mail** and choose **Business email → Sign up** (pick the *Forever Free* plan if it is offered for
   up to 5 users, or *Mail Lite*). Zoho places Indian sign-ups in its **India data centre (zoho.in)**: the addresses
   below use `zoho.in`. If your Zoho account URL is `mail.zoho.com` instead, use `zoho.com` in every record below.
2. Sign up with **admin@admiro.live** as the first user and **admiro.live** as the domain ("I already own a domain").
   This account becomes the Zoho super admin.

## 2. Prove you own admiro.live

Zoho shows a **TXT** value like `zoho-verification=zb12345678.zmverify.zoho.in`.

- **Easiest:** Zoho offers **"Verify with GoDaddy"** (automatic). Click it, log in to GoDaddy and allow it.
  Zoho then adds the record for you.
- **By hand:** GoDaddy → *My Products* → **admiro.live** → **DNS** → *Add New Record*:

| Type | Name | Value | TTL |
|---|---|---|---|
| TXT | `@` | the `zoho-verification=...` value Zoho shows | 1 hour |

Back in Zoho, click **Verify**.

## 3. Create the three mailboxes

Zoho Mail Admin Console → **Users → Add user**:
- `yash.h@admiro.live` (first name Yash)
- `om.j@admiro.live` (first name Om)

(`admin@admiro.live` already exists from step 1.) Let Zoho email each person a link to set their own password, or
set a temporary one and tick "ask to change at first login". Optional: add `support@` and `no-reply@` as **aliases**
of `admin@` (*Users → admin → Mail aliases*) instead of extra mailboxes.

## 4. DNS records at GoDaddy (so mail arrives and is trusted)

GoDaddy → admiro.live → **DNS**. Again, Zoho's "Configure with GoDaddy" button can add these for you.
To do it by hand:

**First delete GoDaddy's own mail records** if they exist: MX records pointing to `secureserver.net`
(`mailstore1.secureserver.net`, `smtp.secureserver.net`). Do not touch the A/CNAME records of the website.

| Type | Name | Value | Priority | Why |
|---|---|---|---|---|
| MX | `@` | `mx.zoho.in` | 10 | Receive mail |
| MX | `@` | `mx2.zoho.in` | 20 | Receive mail (backup) |
| MX | `@` | `mx3.zoho.in` | 50 | Receive mail (backup) |
| TXT | `@` | `v=spf1 include:zoho.in ~all` | – | SPF: Zoho may send for admiro.live |
| TXT | `zmail._domainkey` | the long `v=DKIM1; k=rsa; p=...` value from Zoho (see below) | – | DKIM: signs every email |
| TXT | `_dmarc` | `v=DMARC1; p=none; rua=mailto:admin@admiro.live` | – | DMARC: reports, no blocking yet |

- **Only one SPF record.** If a `v=spf1 ...` TXT already exists, edit it and add `include:zoho.in` to it, so there is
  never two. Later, if the website sends mail through another service (for example Amazon SES), add it to the
  same line: `v=spf1 include:zoho.in include:amazonses.com ~all`.
- **DKIM value:** Zoho Admin Console → **Domains → admiro.live → Email configuration → DKIM → Add** →
  selector `zmail` → copy the TXT value it shows into GoDaddy → back in Zoho click **Verify** and turn DKIM **on**.
- **DMARC:** after 2–4 weeks with no problems in the reports, make it stricter:
  `v=DMARC1; p=quarantine; rua=mailto:admin@admiro.live`.

In Zoho → Domains → admiro.live, every check (MX, SPF, DKIM) should turn green.

## 5. Test

1. From a Gmail account, send a mail to each of the three addresses. They should arrive in Zoho (web: `mail.zoho.in`,
   or the **Zoho Mail** phone app).
2. Reply from `admin@admiro.live` to Gmail. In Gmail open the mail → ⋮ → **Show original**: SPF, DKIM and DMARC
   should all say **PASS**.

## 6. How this connects to Admiro

- **Admin panel login:** on the server set `ADMIN_EMAIL=admin@admiro.live` and `ADMIN_PASSWORD_HASH=...`
  (see `docs/ADMIN.md`). The admin panel password is separate from the mailbox password.
- **Emails the app sends** (password reset, notifications) use the `SMTP_*` settings. Zoho's free plan does not allow
  SMTP sending from apps, so for the website use either a paid Zoho plan or a sending service (Amazon SES, Resend,
  Postmark), with `EMAIL_FROM=Admiro <no-reply@admiro.live>`. With a paid Zoho plan:
  `SMTP_HOST=smtp.zoho.in`, `SMTP_PORT=587`, `SMTP_USER=admin@admiro.live`, `SMTP_PASSWORD=<an app-specific password
  from Zoho → My Account → Security → App Passwords>` (never the main password). This is part of deployment, later.

## Checklist

- [ ] Zoho organisation created with admin@admiro.live
- [ ] Domain verified (TXT)
- [ ] yash.h@ and om.j@ created; everyone set their own password and two-step login
- [ ] GoDaddy MX records replaced with mx/mx2/mx3.zoho.in
- [ ] SPF, DKIM (zmail), DMARC added; all green in Zoho
- [ ] Test mails in and out; Gmail shows SPF/DKIM/DMARC PASS
