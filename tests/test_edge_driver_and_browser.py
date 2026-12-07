from types import SimpleNamespace
from unittest.mock import MagicMock

import browser
import edge_driver


def test_fetch_latest_edge_driver_version_decodes_utf16_and_utf8(monkeypatch):
    utf16_bytes = "158.0.4370.61\r\n".encode("utf-16")
    fake_resp_utf16 = MagicMock(content=utf16_bytes)
    monkeypatch.setattr(edge_driver.requests, "get", lambda *args, **kwargs: fake_resp_utf16)

    assert edge_driver._fetch_latest_edge_driver_version("158") == "158.0.4370.61"

    utf8_bytes = "158.0.4370.70\n".encode("utf-8-sig")
    fake_resp_utf8 = MagicMock(content=utf8_bytes)
    monkeypatch.setattr(edge_driver.requests, "get", lambda *args, **kwargs: fake_resp_utf8)

    assert edge_driver._fetch_latest_edge_driver_version() == "158.0.4370.70"


def test_find_local_cached_driver_matches_major_version(tmp_path, monkeypatch):
    monkeypatch.setattr(edge_driver.Path, "home", lambda: tmp_path / "empty_home")
    driver_name = "msedgedriver.exe" if edge_driver.os.name == "nt" else "msedgedriver"

    v156 = tmp_path / ".wdm" / "drivers" / "edgedriver" / "win64" / "156.0.4314.50" / driver_name
    v158 = tmp_path / ".wdm" / "drivers" / "edgedriver" / "win64" / "158.0.4370.61" / driver_name
    v156.parent.mkdir(parents=True)
    v158.parent.mkdir(parents=True)
    v156.write_bytes(b"bin156")
    v158.write_bytes(b"bin158")

    assert edge_driver._find_local_cached_driver(str(tmp_path), major_version="156") == str(v156)
    assert edge_driver._find_local_cached_driver(str(tmp_path), major_version="158") == str(v158)
    assert edge_driver._find_local_cached_driver(str(tmp_path), major_version="999") in (str(v156), str(v158))


def test_get_edge_service_falls_back_to_latest_release_when_exact_fails(tmp_path, monkeypatch):
    fake_driver = tmp_path / "msedgedriver.exe"
    fake_driver.write_bytes(b"driver")

    monkeypatch.setattr(edge_driver, "_cached_driver_path", None)
    monkeypatch.setattr(edge_driver, "detect_edge_version", lambda: "158.0.4370.99")
    monkeypatch.setattr(edge_driver, "_fetch_latest_edge_driver_version", lambda major=None: "158.0.4370.61")

    attempted_versions = []

    class FakeManager:
        def __init__(self, version=None, **kwargs):
            self.version = version

        def install(self):
            attempted_versions.append(self.version)
            if self.version == "158.0.4370.99":
                raise ValueError("exact version not published yet")
            return str(fake_driver)

    monkeypatch.setattr(edge_driver, "EdgeChromiumDriverManager", FakeManager)

    service = edge_driver.get_edge_service()
    assert service.path == str(fake_driver)
    assert attempted_versions == ["158.0.4370.99", "158.0.4370.61"]

    # Segunda chamada deve reutilizar o cache em memória sem reinstalar
    service_cached = edge_driver.get_edge_service()
    assert service_cached.path == str(fake_driver)
    assert len(attempted_versions) == 2


def test_get_edge_service_falls_back_to_selenium_manager_when_offline_and_no_cache(monkeypatch, clean_env):
    monkeypatch.setattr(edge_driver, "_cached_driver_path", None)
    monkeypatch.setattr(edge_driver._EdgeOSManager, "get_browser_version_from_os", lambda self, browser_type=None: None)
    monkeypatch.setattr(
        edge_driver,
        "_fetch_latest_edge_driver_version",
        lambda *args, **kwargs: (_ for _ in ()).throw(ConnectionError("offline")),
    )
    monkeypatch.setattr(edge_driver, "_find_local_cached_driver", lambda *args, **kwargs: None)

    service = edge_driver.get_edge_service()
    assert service.path is None
    assert edge_driver.os.environ.get("SE_DRIVER_MIRROR_URL") == edge_driver.EDGE_DRIVER_URL


def test_build_browser_options_headless_and_visible(monkeypatch):
    monkeypatch.setattr(browser, "UserAgent", lambda browsers=None: SimpleNamespace(random="FakeUA/1.0"))

    opts_headless = browser._build_browser_options("C:\\Downloads\\", headless=True)
    assert "--headless=new" in opts_headless.arguments
    assert "--user-agent=FakeUA/1.0" in opts_headless.arguments
    assert opts_headless.experimental_options["prefs"]["download.default_directory"] == "C:\\Downloads\\"

    opts_visible = browser._build_browser_options("C:\\Downloads\\", headless=False)
    assert "--headless=new" not in opts_visible.arguments


def test_driver_context_manager_and_idempotent_close(monkeypatch):
    monkeypatch.setattr(browser, "UserAgent", lambda browsers=None: SimpleNamespace(random="FakeUA/1.0"))
    monkeypatch.setattr(browser, "get_edge_service", lambda: MagicMock())

    fake_edge = MagicMock()
    monkeypatch.setattr(browser.webdriver, "Edge", MagicMock(return_value=fake_edge))

    with browser.Driver("C:\\Downloads\\", headless=True) as drv:
        assert drv is fake_edge
        fake_edge.execute_cdp_cmd.assert_called_once_with(
            "Page.setDownloadBehavior",
            {"behavior": "allow", "downloadPath": "C:\\Downloads\\"},
        )

    fake_edge.quit.assert_called_once()
