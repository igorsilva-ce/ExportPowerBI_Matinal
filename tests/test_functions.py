import os
from datetime import date, datetime, timedelta
from unittest.mock import MagicMock

import pandas as pd
from selenium.common.exceptions import NoSuchElementException

import functions
from db import Sqlite


def test_remove_invalid_characters_preserves_accents_and_replaces_symbols():
    raw = "JOÃO/MARIA * LTDA: 123? <Sul>|Ç"
    cleaned = functions.remove_invalid_characters(raw)
    assert cleaned == "JOÃO_MARIA _ LTDA_ 123_ _Sul__Ç"


def test_check_element_exists_true_and_false(monkeypatch):
    monkeypatch.setattr(functions, "sleep", lambda *_: None)

    browser_found = MagicMock()
    assert functions.check_element_exists(browser_found, "//input[@id='ok']") is True

    browser_missing = MagicMock()
    browser_missing.find_element.side_effect = NoSuchElementException("not found")
    assert functions.check_element_exists(browser_missing, "//input[@id='missing']") is False


def test_rename_pdf_and_check_pdf_exists(db_dir):
    source_pdf = os.path.join(db_dir, "Matinal.pdf")
    with open(source_pdf, "wb") as f:
        f.write(b"%PDF-1.4 dummy")

    assert functions.check_pdf_exists(db_dir, "Matinal", "CARLOS/SILVA") is False
    functions.rename_pdf(db_dir, "Matinal", "CARLOS/SILVA")

    assert functions.check_pdf_exists(db_dir, "Matinal", "CARLOS/SILVA") is True
    assert not os.path.exists(source_pdf)


def test_rename_pdf_handles_existing_target(db_dir):
    source_pdf = os.path.join(db_dir, "Matinal.pdf")
    existing_target = os.path.join(db_dir, "Matinal - ANA.pdf")
    with open(source_pdf, "wb") as f:
        f.write(b"new content")
    with open(existing_target, "wb") as f:
        f.write(b"old content")

    functions.rename_pdf(db_dir, "Matinal", "ANA")
    # Quando o destino já existe, FileExistsError remove o destino duplicado e encerra o loop
    assert not os.path.exists(existing_target)


def test_check_pdf_has_downloaded_checks_100kb_threshold(db_dir):
    db = Sqlite(db_dir)
    try:
        df = pd.DataFrame(
            [
                {"url_name": "A", "mail": "a@ex.com", "vendor": "GRANDE", "date": date.today(), "downloaded": 0, "sent": 0},
                {"url_name": "B", "mail": "b@ex.com", "vendor": "PEQUENO", "date": date.today(), "downloaded": 0, "sent": 0},
                {"url_name": "C", "mail": "c@ex.com", "vendor": "AUSENTE", "date": date.today(), "downloaded": 1, "sent": 0},
            ]
        )
        db.pandas_to_sql(df)
    finally:
        db.close()

    # > 100 KB -> deve marcar downloaded = 1
    with open(os.path.join(db_dir, "Matinal - GRANDE.pdf"), "wb") as f:
        f.write(b"x" * (120 * 1024))

    # < 100 KB -> permanece downloaded = 0
    with open(os.path.join(db_dir, "Matinal - PEQUENO.pdf"), "wb") as f:
        f.write(b"x" * (10 * 1024))

    functions.check_pdf_has_downloaded(db_dir, "Matinal")

    db_verify = Sqlite(db_dir)
    try:
        pendings = db_verify.select_download_pendings()
        assert "GRANDE" not in pendings
        assert "PEQUENO" in pendings
        assert "AUSENTE" in pendings
    finally:
        db_verify.close()


def test_delete_old_pdf_removes_temp_and_previous_day_files(db_dir):
    today_vendor_pdf = os.path.join(db_dir, "Matinal - VENDEDOR ATUAL.pdf")
    raw_report_pdf = os.path.join(db_dir, "Matinal.pdf")
    numbered_report_pdf = os.path.join(db_dir, "Matinal (1).pdf")
    yesterday_pdf = os.path.join(db_dir, "Matinal - VENDEDOR ONTEM.pdf")

    for p in (today_vendor_pdf, raw_report_pdf, numbered_report_pdf, yesterday_pdf):
        with open(p, "wb") as f:
            f.write(b"%PDF")

    yesterday_ts = (datetime.now() - timedelta(days=2)).timestamp()
    os.utime(yesterday_pdf, (yesterday_ts, yesterday_ts))

    functions.delete_old_pdf(db_dir, "Matinal")

    assert os.path.exists(today_vendor_pdf)
    assert not os.path.exists(raw_report_pdf)
    assert not os.path.exists(numbered_report_pdf)
    assert not os.path.exists(yesterday_pdf)


def test_wait_download_pdf_waits_until_crdownload_clears(tmp_path, monkeypatch):
    monkeypatch.setattr(functions, "sleep", lambda *_: None)
    listings = [
        ["Matinal.pdf.crdownload"],
        ["Matinal.pdf.crdownload"],
        ["Matinal.pdf"],
    ]
    monkeypatch.setattr(functions, "listdir", lambda *_: listings.pop(0))

    elapsed_ticks = functions.wait_download_pdf(str(tmp_path))
    assert elapsed_ticks == 3


def test_create_directory_and_kill_process(tmp_path, monkeypatch):
    new_dir = tmp_path / "nova_pasta" / "sub"
    functions.create_directory(str(new_dir))
    assert new_dir.is_dir()

    called_cmds = []
    monkeypatch.setattr(functions, "call", lambda cmd, **kwargs: called_cmds.append(cmd) or 0)
    functions.kill_process(["msedge.exe", "msedgedriver.exe"])

    assert len(called_cmds) == 2
    assert called_cmds[0] == ["taskkill", "/im", "msedge.exe", "/f"]
    assert called_cmds[1] == ["taskkill", "/im", "msedgedriver.exe", "/f"]
