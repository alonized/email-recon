"""email-recon: what can you learn about an email address from public sources?

Checks syntax, who hosts the mailbox (from MX records), whether the domain is a
throwaway/disposable provider, whether the domain can even receive mail, and if a
public Gravatar profile is attached to the address. Never sends an email.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import urllib.error
import urllib.request
from dataclasses import dataclass, field, asdict

import dns.exception
import dns.resolver

__version__ = "0.1.0"

EMAIL = re.compile(r"^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]{1,64}@(?=.{1,253}$)(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\.)+[A-Za-z]{2,63}$")

# MX host suffix -> mail provider
PROVIDERS = {
    "google.com": "Google Workspace / Gmail", "googlemail.com": "Google Workspace / Gmail",
    "outlook.com": "Microsoft 365 / Outlook", "protection.outlook.com": "Microsoft 365",
    "protonmail.ch": "Proton Mail", "proton.me": "Proton Mail",
    "yahoodns.net": "Yahoo Mail", "icloud.com": "iCloud Mail", "zoho.com": "Zoho Mail", "zoho.eu": "Zoho Mail",
    "mailgun.org": "Mailgun", "sendgrid.net": "SendGrid", "amazonaws.com": "Amazon SES / WorkMail",
    "mimecast.com": "Mimecast (filter)", "pphosted.com": "Proofpoint (filter)", "messagelabs.com": "Broadcom (filter)",
    "fastmail.com": "Fastmail", "messagingengine.com": "Fastmail", "tutanota.de": "Tuta", "yandex.net": "Yandex Mail",
    "mail.ru": "Mail.ru", "gmx.net": "GMX", "web.de": "WEB.DE", "ovh.net": "OVH", "migadu.com": "Migadu",
    "improvmx.com": "ImprovMX (forwarding)", "forwardemail.net": "Forward Email (forwarding)",
    "simplelogin.co": "SimpleLogin (alias)", "anonaddy.me": "addy.io (alias)", "mx.cloudflare.net": "Cloudflare Email Routing",
}

# a starter list; extend freely
DISPOSABLE = set("""
10minutemail.com 20minutemail.com 33mail.com burnermail.io discard.email dispostable.com emailondeck.com
fakeinbox.com getairmail.com getnada.com guerrillamail.com guerrillamail.net guerrillamailblock.com harakirimail.com
inboxkitten.com maildrop.cc mailinator.com mailnesia.com mailpoof.com mintemail.com moakt.com mohmal.com mytemp.email
nada.email sharklasers.com spamgourmet.com temp-mail.org tempail.com tempmail.dev tempmail.plus tempmailo.com
tempr.email throwawaymail.com trashmail.com trashmail.de yopmail.com yopmail.fr 1secmail.com mail.tm
""".split())

FREEMAIL = set("""
gmail.com googlemail.com outlook.com hotmail.com live.com msn.com yahoo.com ymail.com icloud.com me.com aol.com
proton.me protonmail.com pm.me gmx.com gmx.net gmx.de web.de mail.ru yandex.com yandex.ru zoho.com tutanota.com tuta.io
""".split())


@dataclass
class Report:
    email: str
    valid_syntax: bool
    domain: str = ""
    mx: list[str] = field(default_factory=list)
    provider: str | None = None
    accepts_mail: bool | None = None
    disposable: bool = False
    freemail: bool = False
    gravatar: dict | None = None
    notes: list[str] = field(default_factory=list)


def provider_for(mx_hosts: list[str]) -> str | None:
    for h in mx_hosts:
        h = h.lower().rstrip(".")
        for suffix, name in PROVIDERS.items():
            if h == suffix or h.endswith("." + suffix):
                return name
    return None


def lookup_mx(domain: str) -> tuple[list[str], bool | None]:
    try:
        ans = dns.resolver.resolve(domain, "MX", lifetime=8)
        recs = sorted(((r.preference, str(r.exchange).rstrip(".")) for r in ans))
        hosts = [h for _, h in recs]
        if hosts == [""] or hosts == ["."]:  # null MX (RFC 7505): domain says it never receives mail
            return [], False
        return hosts, True
    except dns.resolver.NXDOMAIN:
        return [], False
    except dns.resolver.NoAnswer:
        try:  # no MX: mail falls back to the A record
            dns.resolver.resolve(domain, "A", lifetime=8)
            return [], True
        except (dns.resolver.NXDOMAIN, dns.resolver.NoAnswer):
            return [], False
        except dns.exception.DNSException:
            return [], None
    except dns.exception.DNSException:
        return [], None


def gravatar_hash(email: str) -> str:
    return hashlib.sha256(email.strip().lower().encode()).hexdigest()


def gravatar(email: str) -> dict | None:
    url = f"https://en.gravatar.com/{gravatar_hash(email)}.json"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "email-recon/0.1"})
        with urllib.request.urlopen(req, timeout=10) as r:
            entry = json.load(r)["entry"][0]
    except (urllib.error.URLError, KeyError, IndexError, ValueError, TimeoutError):
        return None
    keep = ("preferredUsername", "displayName", "aboutMe", "currentLocation", "profileUrl", "thumbnailUrl")
    out = {k: entry[k] for k in keep if entry.get(k)}
    accts = [{"site": a.get("shortname") or a.get("domain"), "url": a.get("url")} for a in entry.get("accounts", [])]
    if accts:
        out["accounts"] = accts
    return out or None


def recon(email: str, online: bool = True) -> Report:
    email = email.strip()
    rep = Report(email=email, valid_syntax=bool(EMAIL.match(email)))
    if not rep.valid_syntax:
        rep.notes.append("not a valid email address")
        return rep
    local, domain = email.rsplit("@", 1)
    rep.domain = domain = domain.lower()
    rep.disposable = domain in DISPOSABLE
    rep.freemail = domain in FREEMAIL
    if "+" in local:
        rep.notes.append(f"uses a +tag; base address is {local.split('+')[0]}@{domain}")
    if domain in ("gmail.com", "googlemail.com") and "." in local.split("+")[0]:
        rep.notes.append(f"gmail ignores dots; same inbox as {local.split('+')[0].replace('.', '')}@gmail.com")
    if not online:
        return rep
    rep.mx, rep.accepts_mail = lookup_mx(domain)
    rep.provider = provider_for(rep.mx)
    if rep.accepts_mail is False:
        rep.notes.append("domain can't receive mail")
    rep.gravatar = gravatar(email)
    return rep


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="email-recon", description="public info about an email address")
    p.add_argument("emails", nargs="+")
    p.add_argument("--json", action="store_true")
    p.add_argument("--offline", action="store_true", help="skip DNS and gravatar lookups")
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    a = p.parse_args(argv)
    reports = [recon(e, online=not a.offline) for e in a.emails]
    if a.json:
        print(json.dumps([asdict(r) for r in reports], indent=2))
        return 0
    yn = lambda v: "yes" if v else ("no" if v is False else "unknown")
    for r in reports:
        print(f"\n{r.email}")
        if not r.valid_syntax:
            print("  invalid address"); continue
        print(f"  provider     {r.provider or ('custom / self-hosted' if r.mx else '-')}")
        if r.mx:
            print(f"  mx           {', '.join(r.mx[:3])}{' …' if len(r.mx) > 3 else ''}")
        print(f"  receives     {yn(r.accepts_mail)}")
        print(f"  disposable   {yn(r.disposable)}   freemail {yn(r.freemail)}")
        if r.gravatar:
            g = r.gravatar
            print(f"  gravatar     {g.get('displayName') or g.get('preferredUsername', '')}  {g.get('profileUrl', '')}")
            for acc in g.get("accounts", []):
                print(f"               ↳ {acc['site']}: {acc['url']}")
        else:
            print("  gravatar     none")
        for n in r.notes:
            print(f"  note         {n}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
