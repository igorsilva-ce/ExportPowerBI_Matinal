from datetime import date
import pandas as pd

from db import Sqlite
from read_csv import create_databases_from_csv


def _sample_df():
    return pd.DataFrame(
        [
            {
                "url_name": "JOAO%20SILVA",
                "mail": "joao@exemplo.com,gestor@exemplo.com",
                "vendor": "JOAO SILVA",
                "date": date.today(),
                "downloaded": 0,
                "sent": 0,
            },
            {
                "url_name": "MARIA%20SOUZA",
                "mail": "maria@exemplo.com",
                "vendor": "MARIA SOUZA",
                "date": date.today(),
                "downloaded": 0,
                "sent": 0,
            },
        ]
    )


def test_sqlite_insert_and_queries(db_dir):
    db = Sqlite(db_dir)
    try:
        db.pandas_to_sql(_sample_df())

        assert db.select_all_vendors() == ["JOAO SILVA", "MARIA SOUZA"]
        assert db.select_mail("JOAO SILVA") == ["joao@exemplo.com", "gestor@exemplo.com"]
        assert db.select_mail("VENDEDOR INEXISTENTE") is None
        assert db.select_download_pendings() == ["JOAO SILVA", "MARIA SOUZA"]
    finally:
        db.close()


def test_sqlite_updates_and_pending_states(db_dir):
    db = Sqlite(db_dir)
    try:
        db.pandas_to_sql(_sample_df())

        db.update_download("JOAO SILVA", 1)
        assert db.select_download_pendings() == ["MARIA SOUZA"]
        assert db.select_mail_pending() == [("JOAO SILVA", "joao@exemplo.com,gestor@exemplo.com")]

        db.update_sent("JOAO SILVA", "joao@exemplo.com,gestor@exemplo.com", 1)
        assert db.select_mail_pending() == []

        db.update_download("MARIA SOUZA", 1)
        assert db.select_download_pendings() == []

        db.update_mail("auditoria@exemplo.com")
        assert db.select_mail("MARIA SOUZA") == ["auditoria@exemplo.com"]
    finally:
        db.close()


def test_create_databases_from_csv_partitions_across_folders(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    csv_file = tmp_path / "vendedores.csv"
    csv_file.write_text(
        "\n".join(
            [
                "V1;v1@exemplo.com;VENDEDOR 1",
                "V2;v2@exemplo.com;VENDEDOR 2",
                "V3;v3@exemplo.com;VENDEDOR 3",
                "V4;v4@exemplo.com;VENDEDOR 4",
                "V5;v5@exemplo.com;VENDEDOR 5",
            ]
        ),
        encoding="ISO-8859-1",
    )

    create_databases_from_csv(str(csv_file), qtd_files=2)

    dir_1 = f"{tmp_path / '1_download'}\\"
    dir_2 = f"{tmp_path / '2_download'}\\"

    db1 = Sqlite(dir_1)
    db2 = Sqlite(dir_2)
    try:
        assert db1.select_all_vendors() == ["VENDEDOR 1", "VENDEDOR 2", "VENDEDOR 3"]
        assert db2.select_all_vendors() == ["VENDEDOR 4", "VENDEDOR 5"]
        assert len(db1.select_download_pendings()) == 3
        assert len(db2.select_download_pendings()) == 2
    finally:
        db1.close()
        db2.close()
