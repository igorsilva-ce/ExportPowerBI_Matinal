from unittest.mock import MagicMock

from selenium.common.exceptions import StaleElementReferenceException, TimeoutException

import main
import powerbi_auth
import powerbi_export


class ImmediateWait:
    """Substituto síncrono de WebDriverWait que avalia a condição imediatamente."""

    def __init__(self, driver, timeout):
        self.driver = driver
        self.timeout = timeout

    def until(self, condition):
        result = condition(self.driver)
        if not result:
            raise TimeoutException("Condition returned falsy in ImmediateWait")
        return result


def _visible_el():
    el = MagicMock()
    el.is_displayed.return_value = True
    return el


def _hidden_el():
    el = MagicMock()
    el.is_displayed.return_value = False
    return el


def test_build_auth_url_with_and_without_username():
    url_with_user = powerbi_auth._build_auth_url("https://app.powerbi.com/", "usuario+bi@empresa.com.br")
    assert url_with_user == "https://app.powerbi.com/home?noSignUpCheck=1&UPN=usuario%2Bbi%40empresa.com.br"

    url_without_user = powerbi_auth._build_auth_url("https://app.powerbi.com/", None)
    assert url_without_user == "https://app.powerbi.com/home?noSignUpCheck=1"


def test_detect_auth_state_identifies_all_screens():
    # 1. Usuário já no Power BI com documento carregado
    driver_pbi = MagicMock()
    driver_pbi.current_url = "https://app.powerbi.com/home?noSignUpCheck=1"
    driver_pbi.find_elements.return_value = []
    driver_pbi.execute_script.return_value = "complete"
    assert powerbi_auth._detect_auth_state(driver_pbi) == "powerbi"

    # 2. Power BI ainda carregando (readyState != 'complete') -> False
    driver_loading = MagicMock()
    driver_loading.current_url = "https://app.powerbi.com/home"
    driver_loading.find_elements.return_value = []
    driver_loading.execute_script.return_value = "loading"
    assert powerbi_auth._detect_auth_state(driver_loading) is False

    # 3. Tela de e-mail (ignora elemento senha oculto e elemento stale)
    stale_el = MagicMock()
    stale_el.is_displayed.side_effect = StaleElementReferenceException("detached")
    email_el = _visible_el()

    driver_email = MagicMock()
    driver_email.current_url = "https://login.microsoftonline.com/"
    driver_email.find_elements.side_effect = lambda by, css: (
        [stale_el, _hidden_el()] if 'type="password"' in css else ([email_el] if 'loginfmt' in css else [])
    )
    assert powerbi_auth._detect_auth_state(driver_email) == "email"

    # 4. Tela de senha visível
    pwd_el = _visible_el()
    driver_pwd = MagicMock()
    driver_pwd.current_url = "https://login.microsoftonline.com/"
    driver_pwd.find_elements.side_effect = lambda by, css: [pwd_el] if 'type="password"' in css else []
    assert powerbi_auth._detect_auth_state(driver_pwd) == "senha"

    # 5. Tela "Continuar conectado?" (botão Sim/Yes)
    sim_el = _visible_el()
    driver_kmsi = MagicMock()
    driver_kmsi.current_url = "https://login.microsoftonline.com/kmsi"
    driver_kmsi.find_elements.side_effect = lambda by, css: [sim_el] if 'value="Sim"' in css else []
    assert powerbi_auth._detect_auth_state(driver_kmsi) == "manter_logado"


def test_login_power_bi_already_authenticated_skips_credentials(monkeypatch):
    """Quando o usuário já está autenticado (SSO/sessão ativa), não deve exigir nem preencher credenciais."""
    monkeypatch.setattr(powerbi_auth, "sleep", lambda *_: None)
    monkeypatch.setattr(powerbi_auth, "read_config", lambda: {"power_bi": {"power_bi_url": "https://app.powerbi.com/"}})
    monkeypatch.setattr(powerbi_auth, "get_credentials", lambda *_: None)
    monkeypatch.setattr(powerbi_auth, "WebDriverWait", ImmediateWait)
    monkeypatch.setattr(powerbi_auth, "_detect_auth_state", lambda *_: "powerbi")

    driver = MagicMock()
    assert powerbi_auth.login_power_bi(driver) is True

    driver.get.assert_called_once_with("https://app.powerbi.com/home?noSignUpCheck=1")
    driver.find_element.assert_not_called()


def test_login_power_bi_handles_delayed_redirect_from_powerbi_to_password(monkeypatch):
    """Se powerbi.com carregar por um instante e redirecionar para senha após a espera de confirmação."""
    monkeypatch.setattr(powerbi_auth, "sleep", lambda *_: None)
    monkeypatch.setattr(powerbi_auth, "read_config", lambda: {"power_bi": {"power_bi_url": "https://app.powerbi.com/"}})
    monkeypatch.setattr(powerbi_auth, "get_credentials", lambda *_: ("user@empresa.com", "senha123"))
    monkeypatch.setattr(powerbi_auth, "WebDriverWait", ImmediateWait)

    states = iter(["powerbi", "senha", "powerbi"])
    monkeypatch.setattr(powerbi_auth, "_detect_auth_state", lambda *_: next(states))

    pwd_input = _visible_el()
    monkeypatch.setattr(powerbi_auth, "_get_visible_element", lambda d, css: pwd_input)

    driver = MagicMock()
    assert powerbi_auth.login_power_bi(driver) is True

    pwd_input.send_keys.assert_called_once_with("senha123")
    driver.find_element.assert_called_once_with(powerbi_auth.By.ID, "idSIButton9")


def test_login_power_bi_full_email_password_and_stay_signed_in_flow(monkeypatch):
    """Fluxo completo: tela de e-mail -> tela de senha -> 'Continuar conectado?' -> Power BI."""
    monkeypatch.setattr(powerbi_auth, "sleep", lambda *_: None)
    monkeypatch.setattr(powerbi_auth, "read_config", lambda: {"power_bi": {"power_bi_url": "https://app.powerbi.com/"}})
    monkeypatch.setattr(powerbi_auth, "get_credentials", lambda *_: ("user@empresa.com", "senha123"))
    monkeypatch.setattr(powerbi_auth, "WebDriverWait", ImmediateWait)

    states = iter(["email", "senha", "manter_logado", "powerbi"])
    monkeypatch.setattr(powerbi_auth, "_detect_auth_state", lambda *_: next(states))

    email_input = _visible_el()
    pwd_input = _visible_el()
    sim_button = _visible_el()

    def fake_visible(drv, css):
        if "loginfmt" in css:
            return email_input
        if 'type="password"' in css:
            return pwd_input
        if 'value="Sim"' in css:
            return sim_button
        return None

    monkeypatch.setattr(powerbi_auth, "_get_visible_element", fake_visible)

    driver = MagicMock()
    assert powerbi_auth.login_power_bi(driver) is True

    email_input.clear.assert_called_once()
    email_input.send_keys.assert_called_once_with("user@empresa.com")
    pwd_input.send_keys.assert_called_once_with("senha123")
    sim_button.click.assert_called_once()
    assert driver.find_element.call_count == 2  # clique em avançar e-mail + entrar senha


def test_login_power_bi_sso_stay_signed_in_without_password(monkeypatch):
    """Quando o SSO pede apenas confirmação 'Continuar conectado?' sem solicitar senha."""
    monkeypatch.setattr(powerbi_auth, "sleep", lambda *_: None)
    monkeypatch.setattr(powerbi_auth, "read_config", lambda: {"power_bi": {"power_bi_url": "https://app.powerbi.com/"}})
    monkeypatch.setattr(powerbi_auth, "get_credentials", lambda *_: None)
    monkeypatch.setattr(powerbi_auth, "WebDriverWait", ImmediateWait)

    states = iter(["manter_logado", "powerbi"])
    monkeypatch.setattr(powerbi_auth, "_detect_auth_state", lambda *_: next(states))

    sim_button = _visible_el()
    monkeypatch.setattr(powerbi_auth, "_get_visible_element", lambda d, css: sim_button)

    driver = MagicMock()
    assert powerbi_auth.login_power_bi(driver) is True
    sim_button.click.assert_called_once()


def test_login_power_bi_returns_false_when_password_screen_shown_without_credentials(monkeypatch):
    monkeypatch.setattr(powerbi_auth, "sleep", lambda *_: None)
    monkeypatch.setattr(
        powerbi_auth,
        "read_config",
        lambda: {"power_bi": {"power_bi_url": "https://app.powerbi.com/", "usuario": "user@empresa.com"}},
    )
    monkeypatch.setattr(powerbi_auth, "get_credentials", lambda *_: None)
    monkeypatch.setattr(powerbi_auth, "WebDriverWait", ImmediateWait)
    monkeypatch.setattr(powerbi_auth, "_detect_auth_state", lambda *_: "senha")

    driver = MagicMock()
    assert powerbi_auth.login_power_bi(driver) is False


def test_login_power_bi_handles_timeout_and_saves_screenshot(monkeypatch):
    monkeypatch.setattr(powerbi_auth, "get_credentials", lambda *_: ("user@empresa.com", "senha123"))

    class TimeoutWait:
        def __init__(self, *args):
            pass

        def until(self, *args):
            raise TimeoutException("login timeout")

    monkeypatch.setattr(powerbi_auth, "WebDriverWait", TimeoutWait)
    driver = MagicMock()
    driver.current_url = "https://login.microsoftonline.com/common/SAS/ProcessAuth"

    assert powerbi_auth.login_power_bi(driver) is False
    driver.save_screenshot.assert_called_once_with("erro_login.png")


def test_get_report_url_validates_ids(monkeypatch):
    monkeypatch.setattr(
        powerbi_export,
        "read_config",
        lambda: {"power_bi": {"power_bi_url": "https://app.powerbi.com/", "id_workspace": "", "id_relatorio": ""}},
    )
    assert powerbi_export._get_report_url() is None

    monkeypatch.setattr(
        powerbi_export,
        "read_config",
        lambda: {
            "power_bi": {
                "power_bi_url": "https://app.powerbi.com/",
                "id_workspace": "ws-123",
                "id_relatorio": "rep-456",
            }
        },
    )
    assert powerbi_export._get_report_url() == "https://app.powerbi.com/groups/ws-123/reports/rep-456/ReportSection"


def test_select_vendor_returns_false_when_empty_result(monkeypatch):
    monkeypatch.setattr(powerbi_export, "sleep", lambda *_: None)
    monkeypatch.setattr(powerbi_export, "check_element_exists", lambda *_: True)

    driver = MagicMock()
    wait = MagicMock()
    assert powerbi_export._select_vendor(driver, wait, "VENDEDOR AUSENTE") is False


def test_export_pdf_in_ui_clicks_export_menu_pdf_and_ok(monkeypatch):
    monkeypatch.setattr(powerbi_export, "sleep", lambda *_: None)
    monkeypatch.setattr(powerbi_export, "check_element_exists", lambda *_: False)

    driver = MagicMock()
    wait = MagicMock()
    assert powerbi_export._export_pdf_in_ui(driver, wait, "JOAO SILVA") is True

    find_calls = [call.args for call in driver.find_element.call_args_list]
    assert find_calls == [
        (powerbi_export.By.ID, "exportMenuBtn"),
        (powerbi_export.By.CSS_SELECTOR, '.pbi-office-icon[name="PdfPBI_16"]'),
        (powerbi_export.By.CSS_SELECTOR, "#okButton"),
    ]


def test_export_pdf_in_ui_returns_false_on_export_button_timeout(monkeypatch):
    monkeypatch.setattr(powerbi_export, "sleep", lambda *_: None)

    driver = MagicMock()
    wait = MagicMock()
    wait.until.side_effect = TimeoutException("exportMenuBtn timeout")
    assert powerbi_export._export_pdf_in_ui(driver, wait, "JOAO SILVA") is False


def test_export_pdf_in_ui_detects_export_limit(monkeypatch):
    monkeypatch.setattr(powerbi_export, "sleep", lambda *_: None)
    monkeypatch.setattr(powerbi_export, "check_element_exists", lambda *_: True)

    driver = MagicMock()
    wait = MagicMock()
    assert powerbi_export._export_pdf_in_ui(driver, wait, "JOAO SILVA") is False


def test_export_vendor_reports_skips_downloaded_and_processes_pending(monkeypatch):
    monkeypatch.setattr(powerbi_export, "sleep", lambda *_: None)
    monkeypatch.setattr(powerbi_export, "WebDriverWait", lambda d, t: MagicMock())
    monkeypatch.setattr(
        powerbi_export,
        "_get_report_url",
        lambda: "https://app.powerbi.com/groups/ws/reports/rpt/ReportSection",
    )
    monkeypatch.setattr(powerbi_export, "_open_report", lambda *_: None)
    monkeypatch.setattr(powerbi_export, "_clear_all_filters", lambda *_: None)
    monkeypatch.setattr(powerbi_export, "_expand_vendor_filter", lambda *_: None)
    monkeypatch.setattr(powerbi_export, "check_pdf_exists", lambda path, rpt, vendor: vendor == "JA BAIXADO")
    monkeypatch.setattr(powerbi_export, "_select_vendor", lambda *_: True)
    monkeypatch.setattr(powerbi_export, "_export_pdf_in_ui", lambda *_: True)

    processed = []
    monkeypatch.setattr(
        powerbi_export,
        "_process_downloaded_pdf",
        lambda path, rpt, vendor, t0: processed.append((rpt, vendor)),
    )

    driver = MagicMock()
    powerbi_export.export_vendor_reports(driver, "Matinal", "C:\\1_download\\", ["JA BAIXADO", "PENDENTE"])

    assert processed == [("Matinal", "PENDENTE")]


def test_main_thread_func_and_orchestration(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "sleep", lambda *_: None)
    monkeypatch.setattr(main, "delete_old_pdf", lambda *_: None)
    monkeypatch.setattr(main, "check_pdf_has_downloaded", lambda *_: None)

    fake_sqlite = MagicMock()
    fake_sqlite.select_download_pendings.return_value = ["JOAO SILVA"]
    monkeypatch.setattr(main, "Sqlite", lambda *_: fake_sqlite)

    fake_webdriver = MagicMock()
    closed = []

    class FakeDriverCtx:
        def __init__(self, path):
            self.path = path

        def __enter__(self):
            return fake_webdriver

        def __exit__(self, exc_type, exc_val, exc_tb):
            closed.append(self.path)
            return False

    exported = []
    monkeypatch.setattr(main, "Driver", FakeDriverCtx)
    monkeypatch.setattr(main, "login_power_bi", lambda drv: True)
    monkeypatch.setattr(
        main,
        "export_vendor_reports",
        lambda drv, rpt, path, pendings: exported.append((drv, rpt, path, pendings)),
    )

    main.thread_func("1", "C:\\1_download\\", "Matinal")
    assert exported == [(fake_webdriver, "Matinal", "C:\\1_download\\", ["JOAO SILVA"])]
    assert closed == ["C:\\1_download\\"]

    # Testa main() criando threads quando o arquivo CSV existe
    csv_file = tmp_path / "lista.csv"
    csv_file.write_text("A;a@ex.com;A", encoding="utf-8")

    monkeypatch.setattr(
        main,
        "read_config",
        lambda *_: {
            "main": {
                "quantidade_processos": 2,
                "lista_vendedores_completa": str(csv_file),
                "encerrar_processos": ["msedge.exe"],
            },
            "power_bi": {"nome_relatorio": "Matinal"},
        },
    )

    killed = []
    created_dbs = []
    started_threads = []

    monkeypatch.setattr(main, "kill_process", lambda procs: killed.append(procs))
    monkeypatch.setattr(main, "create_databases_from_csv", lambda csv_p, qtd: created_dbs.append((csv_p, qtd)))

    class FakeThread:
        def __init__(self, target=None, args=()):
            self.target = target
            self.args = args

        def start(self):
            started_threads.append(self.args)

    monkeypatch.setattr(main, "Thread", FakeThread)

    main.main()
    assert killed == [["msedge.exe"]]
    assert created_dbs == [(str(csv_file), 2)]
    assert len(started_threads) == 2
    assert started_threads[0][0] == "1"
    assert started_threads[1][0] == "2"
