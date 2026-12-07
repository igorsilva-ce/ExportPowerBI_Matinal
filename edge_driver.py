import ctypes
import os
import shutil
import sys
from pathlib import Path
from threading import Lock

import requests
from selenium.webdriver.edge.service import Service
from webdriver_manager.core.config import ssl_verify
from webdriver_manager.core.driver_cache import DriverCacheManager
from webdriver_manager.core.os_manager import ChromeType, OperationSystemManager
from webdriver_manager.microsoft import EdgeChromiumDriverManager

from logger import get_logger

log = get_logger('EdgeDriver')

EDGE_DRIVER_URL = "https://msedgedriver.microsoft.com"
EDGE_LATEST_RELEASE_URL = f"{EDGE_DRIVER_URL}/LATEST_RELEASE"

_driver_lock = Lock()
_cached_driver_path = None


def find_edge_executable():
    """Localiza o caminho do executável msedge.exe instalado no sistema."""
    if os.name == "nt":
        import winreg
        for root in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
            try:
                with winreg.OpenKey(root, r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\msedge.exe") as key:
                    exe_path, _ = winreg.QueryValueEx(key, "")
                    if exe_path and os.path.isfile(exe_path):
                        return exe_path
            except OSError:
                pass
        for env_var in ("PROGRAMFILES(X86)", "PROGRAMFILES", "LOCALAPPDATA"):
            base = os.environ.get(env_var)
            if base:
                candidate = os.path.join(base, "Microsoft", "Edge", "Application", "msedge.exe")
                if os.path.isfile(candidate):
                    return candidate
    return shutil.which("msedge") or shutil.which("msedge.exe")


def detect_edge_version():
    """Detecta a versão de 4 partes do Microsoft Edge via API nativa do Windows ou Registro."""
    if os.name == "nt":
        edge_exe = find_edge_executable()
        if edge_exe:
            try:
                size = ctypes.windll.version.GetFileVersionInfoSizeW(edge_exe, None)
                if size:
                    buffer = ctypes.create_string_buffer(size)
                    if ctypes.windll.version.GetFileVersionInfoW(edge_exe, 0, size, buffer):
                        ptr = ctypes.c_void_p()
                        length = ctypes.c_uint()
                        if ctypes.windll.version.VerQueryValueW(buffer, "\\", ctypes.byref(ptr), ctypes.byref(length)):
                            info = ctypes.cast(ptr, ctypes.POINTER(ctypes.c_uint32 * 13)).contents
                            ms, ls = info[2], info[3]
                            return f"{ms >> 16}.{ms & 0xFFFF}.{ls >> 16}.{ls & 0xFFFF}"
            except Exception:
                pass

        import winreg
        reg_candidates = (
            (winreg.HKEY_CURRENT_USER, r"SOFTWARE\Microsoft\Edge\BLBeacon", "version"),
            (
                winreg.HKEY_LOCAL_MACHINE,
                r"SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\{56EB18F8-8008-4CBD-B6D2-8C97FE7E9062}",
                "pv",
            ),
            (
                winreg.HKEY_LOCAL_MACHINE,
                r"SOFTWARE\Microsoft\EdgeUpdate\Clients\{56EB18F8-8008-4CBD-B6D2-8C97FE7E9062}",
                "pv",
            ),
        )
        for root, subkey, value_name in reg_candidates:
            try:
                with winreg.OpenKey(root, subkey) as key:
                    version, _ = winreg.QueryValueEx(key, value_name)
                    if version:
                        return str(version).strip()
            except OSError:
                pass
    return None


class _EdgeOSManager(OperationSystemManager):
    def __init__(self):
        super().__init__()
        self._cached_edge_version = detect_edge_version()

    def get_browser_version_from_os(self, browser_type=None):
        if browser_type == ChromeType.MSEDGE and self._cached_edge_version:
            return self._cached_edge_version
        return super().get_browser_version_from_os(browser_type)


def _fetch_latest_edge_driver_version(major_version=None):
    """Consulta no repositório oficial da Microsoft a última versão publicada do EdgeDriver."""
    if major_version:
        if os.name == "nt":
            suffix = "WINDOWS"
        elif sys.platform == "darwin":
            suffix = "MACOS"
        else:
            suffix = "LINUX"
        release_url = f"{EDGE_LATEST_RELEASE_URL}_{major_version}_{suffix}"
    else:
        release_url = f"{EDGE_DRIVER_URL}/LATEST_STABLE"

    resp = requests.get(release_url, verify=ssl_verify(), timeout=30)
    resp.raise_for_status()
    raw = resp.content
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        text = raw.decode("utf-16")
    else:
        text = raw.decode("utf-8-sig")
    return text.strip()


def _find_local_cached_driver(project_dir, major_version=None):
    """Procura um msedgedriver já salvo em cache local caso haja falha de rede."""
    driver_name = "msedgedriver.exe" if os.name == "nt" else "msedgedriver"
    search_roots = [
        Path(project_dir) / ".wdm" / "drivers" / "edgedriver",
        Path.home() / ".wdm" / "drivers" / "edgedriver",
    ]
    candidates = []
    for drivers_dir in search_roots:
        if drivers_dir.is_dir():
            candidates.extend(drivers_dir.rglob(driver_name))
    candidates.sort(key=lambda p: p.stat().st_mtime, reverse=True)

    if major_version:
        for candidate in candidates:
            if any(part.startswith(f"{major_version}.") for part in candidate.parts):
                return str(candidate)
    return str(candidates[0]) if candidates else None


def get_edge_service():
    """Retorna um objeto Service do Selenium com o msedgedriver compatível baixado/atualizado."""
    global _cached_driver_path
    with _driver_lock:
        if _cached_driver_path and os.path.isfile(_cached_driver_path):
            return Service(executable_path=_cached_driver_path)

        os_manager = _EdgeOSManager()
        edge_version = os_manager.get_browser_version_from_os(ChromeType.MSEDGE)
        major_version = edge_version.split(".")[0] if edge_version else None
        project_dir = str(Path(__file__).resolve().parent)

        def _install_version(target_version):
            cache_manager = DriverCacheManager(root_dir=project_dir, valid_range=30)
            cache_manager._os_system_manager = os_manager
            return EdgeChromiumDriverManager(
                version=target_version,
                url=EDGE_DRIVER_URL,
                latest_release_url=EDGE_LATEST_RELEASE_URL,
                cache_manager=cache_manager,
                os_system_manager=os_manager,
            ).install()

        try:
            if edge_version:
                try:
                    driver_path = _install_version(edge_version)
                except Exception as exc:
                    log.debug(
                        f"Versão exata do EdgeDriver ({edge_version}) indisponível, consultando LATEST_RELEASE: {exc}"
                    )
                    latest_for_major = _fetch_latest_edge_driver_version(major_version)
                    driver_path = _install_version(latest_for_major)
            else:
                latest_stable = _fetch_latest_edge_driver_version()
                driver_path = _install_version(latest_stable)

            _cached_driver_path = driver_path
            log.info(f"EdgeDriver configurado automaticamente ({edge_version or 'latest'}): {driver_path}")
            return Service(executable_path=driver_path)
        except Exception as exc:
            cached = _find_local_cached_driver(project_dir, major_version)
            if cached:
                _cached_driver_path = cached
                log.warning(f"Falha ao atualizar EdgeDriver ({exc}). Usando driver em cache local: {cached}")
                return Service(executable_path=cached)

            log.warning(f"Falha no gerenciador do EdgeDriver ({exc}). Tentando Selenium Manager nativo...")
            os.environ.setdefault("SE_DRIVER_MIRROR_URL", EDGE_DRIVER_URL)
            return Service()
