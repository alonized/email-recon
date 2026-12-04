from email_recon import gravatar_hash, provider_for, recon


def test_syntax():
    assert recon("person@example.com", online=False).valid_syntax
    for bad in ["nope", "a@b", "a@@b.com", "@x.com", "a@-x.com"]:
        assert not recon(bad, online=False).valid_syntax, bad


def test_flags():
    r = recon("someone@mailinator.com", online=False)
    assert r.disposable and not r.freemail
    r = recon("someone@gmail.com", online=False)
    assert r.freemail and not r.disposable


def test_gmail_notes():
    r = recon("j.doe+news@gmail.com", online=False)
    assert any("+tag" in n for n in r.notes)
    assert any("jdoe@gmail.com" in n for n in r.notes)


def test_provider_detection():
    assert provider_for(["aspmx.l.google.com."]) == "Google Workspace / Gmail"
    assert provider_for(["example-com.mail.protection.outlook.com"]) == "Microsoft 365 / Outlook"
    assert provider_for(["mail.protonmail.ch"]) == "Proton Mail"
    assert provider_for(["mx.selfhosted.example"]) is None


def test_gravatar_hash_normalises():
    assert gravatar_hash(" Me@Example.COM ") == gravatar_hash("me@example.com")
    assert len(gravatar_hash("me@example.com")) == 64
