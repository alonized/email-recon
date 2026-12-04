# email-recon

What can you learn about an email address without ever emailing it?

```
$ email-recon j.doe+news@gmail.com contact@some-startup.io

j.doe+news@gmail.com
  provider     Google Workspace / Gmail
  mx           gmail-smtp-in.l.google.com, alt1.gmail-smtp-in.l.google.com …
  receives     yes
  disposable   no   freemail yes
  gravatar     none
  note         uses a +tag; base address is j.doe@gmail.com
  note         gmail ignores dots; same inbox as jdoe@gmail.com

contact@some-startup.io
  provider     Microsoft 365 / Outlook
  ...
```
<sub>example output</sub>

## what it checks

| | how |
|---|---|
| **syntax** | RFC-ish regex, rejects the usual junk |
| **provider** | reads the domain's MX records and matches them against ~30 known hosts (Google, Microsoft, Proton, Zoho, iCloud, mail filters like Proofpoint/Mimecast, forwarders like ImprovMX and Cloudflare Email Routing) |
| **receives mail** | MX present → yes · null MX or no DNS at all → no · falls back to the A record like real mail servers do |
| **disposable / freemail** | bundled lists of throwaway and free providers |
| **gravatar** | looks up the public Gravatar profile for the address hash: name, location, bio and the linked accounts people often forget are there |
| **normalising** | spots `+tags` and Gmail's ignored dots, so you know which addresses land in the same inbox |

It never connects to the mail server and never sends anything, so the target can't notice.

## install

```bash
pip install git+https://github.com/alonized/email-recon
```

## use

```bash
email-recon someone@example.com
email-recon a@x.com b@y.com --json
email-recon someone@example.com --offline   # syntax + lists only, no network
```

```python
from email_recon import recon
r = recon("someone@example.com")
print(r.provider, r.accepts_mail, r.gravatar)
```

MIT
