"""
unifi_source.py - UniFi Network Controller API'den bağlı istemcileri ve
UniFi cihazlarını (AP, switch, vb.) çeker.

Gereksinim:
    pip install requests

Hem klasik Cloud Key / self-hosted controller'ları (https://IP:8443)
hem de UniFi OS cihazlarını (UDM, UDM-Pro, UDM-SE; https://IP) destekler.

Güvenlik notu: UniFi controller'lar çoğunlukla self-signed sertifika
kullanır, bu yüzden varsayılan olarak SSL doğrulaması kapalıdır (verify_ssl=False).
Mümkünse controller'a gerçek bir sertifika tanımlayıp verify_ssl=True kullanın,
ya da en azından yerel/güvenilir bir ağdan eriştiğinizden emin olun.
"""

from typing import List, Dict

import urllib3


def normalize_mac(mac: str) -> str:
    return mac.replace("-", ":").lower() if mac else ""


class UnifiClient:
    def __init__(self, base_url: str, username: str, password: str, site: str = "default", verify_ssl: bool = False):
        import requests

        if not verify_ssl:
            urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

        self.requests = requests
        self.base_url = base_url.rstrip("/")
        self.site = site
        self.session = requests.Session()
        self.session.verify = verify_ssl
        self.api_prefix = ""
        self._login(username, password)

    def _login(self, username: str, password: str):
        # Önce UniFi OS (UDM/UDM-Pro) giriş uç noktasını dene
        try:
            r = self.session.post(
                f"{self.base_url}/api/auth/login",
                json={"username": username, "password": password},
                timeout=10,
            )
            if r.status_code == 200:
                self.api_prefix = "/proxy/network"
                return
        except Exception:
            pass

        # Olmadıysa klasik controller giriş uç noktasını dene
        r = self.session.post(
            f"{self.base_url}/api/login",
            json={"username": username, "password": password},
            timeout=10,
        )
        r.raise_for_status()
        self.api_prefix = ""

    def get_clients(self) -> list:
        r = self.session.get(f"{self.base_url}{self.api_prefix}/api/s/{self.site}/stat/sta", timeout=10)
        r.raise_for_status()
        return r.json().get("data", [])

    def get_devices(self) -> list:
        r = self.session.get(f"{self.base_url}{self.api_prefix}/api/s/{self.site}/stat/device", timeout=10)
        r.raise_for_status()
        return r.json().get("data", [])


def get_unifi_data(base_url: str, username: str, password: str, site: str = "default", verify_ssl: bool = False) -> List[Dict]:
    """
    UniFi'den bağlı istemcileri + UniFi'nin kendi cihazlarını (AP/switch/gateway)
    tek bir listede döner: [{mac, ip, hostname, interface, source}, ...]
    """
    try:
        import requests  # noqa: F401
    except ImportError:
        print("UYARI: 'requests' kütüphanesi kurulu değil. Atlanıyor.")
        print("Kurmak için: pip install requests")
        return []

    try:
        client = UnifiClient(base_url, username, password, site, verify_ssl)
    except Exception as e:
        print(f"UYARI: UniFi controller'a bağlanılamadı ({base_url}): {e}")
        return []

    results = {}

    # Bağlı son kullanıcı cihazları (telefon, laptop, IoT vb.)
    try:
        for c in client.get_clients():
            mac = normalize_mac(c.get("mac", ""))
            if not mac:
                continue
            ap_mac = c.get("ap_mac") or c.get("sw_mac") or "-"
            results[mac] = {
                "mac": mac,
                "ip": c.get("ip", "-"),
                "hostname": c.get("hostname") or c.get("name") or "-",
                "interface": f"bağlı: {ap_mac}" if ap_mac != "-" else "-",
                "status": "kablosuz" if c.get("is_wired") is False else "kablolu",
                "source": "UniFi-Client",
            }
    except Exception as e:
        print(f"UYARI: UniFi istemci listesi alınamadı: {e}")

    # UniFi'nin kendi cihazları (AP, switch, gateway)
    try:
        for d in client.get_devices():
            mac = normalize_mac(d.get("mac", ""))
            if not mac:
                continue
            results[mac] = {
                "mac": mac,
                "ip": d.get("ip", "-"),
                "hostname": d.get("name") or d.get("model") or "-",
                "interface": d.get("type", "-"),
                "status": "online" if d.get("state") == 1 else "offline",
                "source": "UniFi-Device",
            }
    except Exception as e:
        print(f"UYARI: UniFi cihaz listesi alınamadı: {e}")

    return list(results.values())