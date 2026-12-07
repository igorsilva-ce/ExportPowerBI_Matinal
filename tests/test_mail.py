from datetime import date
from email import message_from_string
import os
import smtplib
from unittest.mock import MagicMock

import pandas as pd

import mail
from db import Sqlite


def _seed_vendor(db_dir, vendor="JOAO SILVA", emails="joao@exemplo.com,gestor@exemplo.com"):
    db = Sqlite(db_dir)
    try:
        df = pd.DataFrame(
            [
                {
                    "url_name": "JOAO",
                    "mail": emails,
                    "vendor": vendor,
                    "date": date.today(),
                    "downloaded": 1,
                    "sent": 0,
                }
            ]
        )
        db.pandas_to_sql(df)
    finally:
        db.close()


def test_send_email_skips_when_disabled(db_dir, monkeypatch):
    monkeypatch.setattr(mail, "send_mail", False)
    smtp_mock = MagicMock()
    monkeypatch.setattr(mail.smtplib, "SMTP", smtp_mock)

    mail.send_email(db_dir, "Matinal", "JOAO SILVA")
    smtp_mock.assert_not_called()


def test_send_email_skips_when_host_or_sender_missing(db_dir, monkeypatch):
    monkeypatch.setattr(mail, "send_mail", True)
    monkeypatch.setattr(mail, "smtp_host", "")
    monkeypatch.setattr(mail, "sender", "")
    smtp_mock = MagicMock()
    monkeypatch.setattr(mail.smtplib, "SMTP", smtp_mock)

    mail.send_email(db_dir, "Matinal", "JOAO SILVA")
    smtp_mock.assert_not_called()


def test_send_email_skips_when_vendor_not_found(db_dir, monkeypatch):
    _seed_vendor(db_dir, vendor="OUTRO VENDEDOR")
    monkeypatch.setattr(mail, "send_mail", True)
    monkeypatch.setattr(mail, "smtp_host", "smtp.exemplo.com")
    monkeypatch.setattr(mail, "sender", "relatorios@exemplo.com")

    smtp_mock = MagicMock()
    monkeypatch.setattr(mail.smtplib, "SMTP", smtp_mock)

    mail.send_email(db_dir, "Matinal", "VENDEDOR INEXISTENTE")
    smtp_mock.assert_not_called()


def test_send_email_sends_multipart_with_starttls_and_auth(db_dir, tmp_path, monkeypatch):
    _seed_vendor(db_dir, vendor="JOAO SILVA", emails="joao@exemplo.com,gestor@exemplo.com")

    html_file = tmp_path / "corpo.html"
    html_file.write_text("<html><body><h5>Relatório</h5></body></html>", encoding="utf-8")

    pdf_file = os.path.join(db_dir, "Matinal - JOAO SILVA.pdf")
    with open(pdf_file, "wb") as f:
        f.write(b"%PDF-1.4 conteudo teste")

    monkeypatch.setattr(mail, "send_mail", True)
    monkeypatch.setattr(mail, "smtp_host", "smtp.exemplo.com")
    monkeypatch.setattr(mail, "smtp_port", 587)
    monkeypatch.setattr(mail, "smtp_starttls", True)
    monkeypatch.setattr(mail, "smtp_user", "auth_user")
    monkeypatch.setattr(mail, "smtp_password", "auth_pass")
    monkeypatch.setattr(mail, "sender", "relatorios@exemplo.com")
    monkeypatch.setattr(mail, "bcc", "auditoria@exemplo.com")
    monkeypatch.setattr(mail, "read_config", lambda: {"email": {"corpo": str(html_file)}})

    smtp_session = MagicMock()
    smtp_session.has_extn.return_value = True
    smtp_cls = MagicMock(return_value=smtp_session)
    monkeypatch.setattr(mail.smtplib, "SMTP", smtp_cls)

    mail.send_email(db_dir, "Matinal", "JOAO SILVA")

    smtp_cls.assert_called_once_with(host="smtp.exemplo.com", port=587)
    smtp_session.starttls.assert_called_once()
    smtp_session.login.assert_called_once_with("auth_user", "auth_pass")
    smtp_session.sendmail.assert_called_once()
    smtp_session.quit.assert_called_once()

    sent_from, sent_recipients, raw_mime = smtp_session.sendmail.call_args[0]
    assert sent_from == "relatorios@exemplo.com"
    assert sent_recipients == ["joao@exemplo.com", "gestor@exemplo.com", "auditoria@exemplo.com"]

    parsed = message_from_string(raw_mime)
    assert parsed["From"] == "relatorios@exemplo.com"
    assert parsed["To"] == "joao@exemplo.com,gestor@exemplo.com"
    assert parsed["Subject"] == "Matinal - JOAO SILVA"
    assert parsed.is_multipart()


def test_send_email_closes_session_on_smtp_exception(db_dir, monkeypatch):
    _seed_vendor(db_dir, vendor="JOAO SILVA")

    monkeypatch.setattr(mail, "send_mail", True)
    monkeypatch.setattr(mail, "smtp_host", "smtp.exemplo.com")
    monkeypatch.setattr(mail, "smtp_port", 25)
    monkeypatch.setattr(mail, "smtp_starttls", False)
    monkeypatch.setattr(mail, "smtp_user", None)
    monkeypatch.setattr(mail, "smtp_password", None)
    monkeypatch.setattr(mail, "sender", "relatorios@exemplo.com")
    monkeypatch.setattr(mail, "bcc", "")

    smtp_session = MagicMock()
    smtp_session.ehlo.side_effect = smtplib.SMTPAuthenticationError(535, b"Auth failed")
    monkeypatch.setattr(mail.smtplib, "SMTP", MagicMock(return_value=smtp_session))

    mail.send_email(db_dir, "Matinal", "JOAO SILVA")
    smtp_session.quit.assert_called_once()
