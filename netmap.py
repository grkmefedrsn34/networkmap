#!/usr/bin/env python3
"""
netmap.py - Ağ haritalama / keşif aracı (nmap + MikroTik + UniFi)

Yerel ağınızdaki aktif cihazları nmap ile keşfeder, isteğe bağlı olarak
MikroTik RouterOS API'den DHCP/ARP bilgisiyle ve UniFi Controller API'den
bağlı istemci/cihaz bilgisiyle zenginleştirip tek bir rapor olarak basar.

Gereksinimler:
    - Python 3.7+
    - nmap (sistem paketi)
    - pip install librouteros requests   (MikroTik/UniFi entegrasyonu için)
    - (opsiyonel) root/sudo yetkisi -> nmap'ten MAC/vendor bilgisi için şart

Kurulum (örnekler):
    Debian/Ubuntu/Kali : sudo apt install nmap
    macOS (brew)        : brew install nmap
    Windows             : https://nmap.org/download.html adresinden kurun

Kullanım:
    python3 netmap.py                      # otomatik subnet algıla, sadece nmap
    sudo python3 netmap.py                 # MAC/vendor bilgisiyle tam nmap taraması
    python3 netmap.py 192.168.1.0/24       # subneti elle belirt
    python3 netmap.py --config config.json # MikroTik/UniFi ile zenginleştirilmiş rapor

MikroTik/UniFi kullanmak için: config.example.json dosyasını config.json
olarak kopyalayıp kendi bilgilerinizi girin, ilgili "enabled" alanını true yapın.
"""

import argparse
import ipaddress
import json
import os
import shutil
import socket
import subprocess
import sys
import xml.etree.ElementTree as ET


def get_local_ip() -> srt:
    """Varsayılan ağ arayüzünün yerel IP'sini bulur (dışa paket göndermeden)."""
    s = socket.socket(socket.AF_INET,socket.SOCK_DGRAM)
    
    try:
        # 8.8.8.8'e bağlanmaya çalışmak gerçekte paket göndermez,
        # sadece işletim sisteminin hangi arayüzü seçeceğini öğrenmemizi sağlar.
        s.connect(("8.8.8.8"),80)
        ip = s.getsockname()[0]
    except Exception:
        ip = "127.0.0.1"
    finally:
        s.close()
    return ip


def guess_subnet(local_ip: str)->str:
    """
    Yerel IP'den /24 varsayımıyla subnet üretir.
    Çoğu ev/küçük ofis ağı için doğru varsayımdır; farklıysa
    scripti "python3 netmap.py 10.0.0.0/22" gibi elle subnet vererek çalıştırın.
    """
    network = ipaddress.ip_network(f"{local_ip}/24", strict=False)
    return str(network)

def run_nmap_scan(subnet: str,with_os_vendor: bool) -> str:
    """
    -sn : sadece host keşfi (port taramadan), hızlı ve daha az invaziv
    -oX - : sonucu XML olarak stdout'a yaz (parse etmesi kolay)
    """
    
    cmd = ["nmap","-sn","-oX","-",subnet]
    try:
        result = subprocess.run(cmd,capture_output=True,text=True,timeout=120)
    except FileNotFoundError:
        print("HATA: nmap bulunamadı. Lütfen önce nmap kurun.")
        sys.exit(1)
    except subprocess.TimeoutExpired:
        print("HATA: Tarama zaman aşımına uğradı (120s). Daha küçük bir subnet deneyin.")
        sys.exit(1)
    
    if result.returncode != 0:
        print("nmap hata verdi:")
        print(result.stderr)
        sys.exit(1)
        
    return result.stdout

def parse_nmap_xml(xml_output: str):
    root = ET.fromstring(xml_output)
    hosts = []
    
    for host in root.findall("host"):
        status = host.find("status")
        if status is None or status.get("state") != "up":
            continue
        
        ip_addr = None
        mac_addr = None
        vendor = None

        for addr in host.findall("address"):
            addrtype = addr.get("addrtype")
            if addrtype == "ipv4":
                ip_addr = addr.get("addr")
            elif addrtype == "mac":
                mac_addr = addr.get("addr")
                vendor = addr.get("vendor")

        hostname = None
        hostnames_el = host.find("hostnames")
        if hostnames_el is not None:
            hn = hostnames_el.find("hostname")
            if hn is not None:
                hostname = hn.get("name")

        hosts.append(
            {
                "ip": ip_addr or "?",
                "mac": mac_addr or "-",
                "vendor": vendor or "-",
                "hostname": hostname or "-",
            }
        )

    # IP'ye göre sırala
    
    def ip_key(h):
        try:
            return ipaddress.ip_address(h["ip"])
        except ValueError:
            return ipaddress.ip_address("255.255.255.255")

    hosts.sort(key=ip_key)
    return hosts


def print_table(subnet: str, hosts: list):
    print(f"\nTaranan subnet: {subnet}")
    print(f"Bulunan aktif cihaz sayısı: {len(hosts)}\n")

    if not hosts:
        print("Hiç aktif cihaz bulunamadı. Subnet doğru mu? Firewall engelliyor olabilir.")
        return

    col1, col2, col3, col4 = 16, 19, 22, 25
    print(f"{'IP ADRESİ':<{col1}} {'MAC ADRESİ':<{col2}} {'ÜRETİCİ':<{col3}} {'HOSTNAME':<{col4}}")
    print("-" * (col1 + col2 + col3 + col4))

    for h in hosts:
        vendor = h["vendor"] if len(h["vendor"]) <= col3 - 1 else h["vendor"][: col3 - 4] + "..."
        print(f"{h['ip']:<{col1}} {h['mac']:<{col2}} {vendor:<{col3}} {h['hostname']:<{col4}}")


def normalize_mac(mac: str) -> str:
    return mac.replace("-", ":").lower() if mac else ""


def load_config(path: str) -> dict:
    if not os.path.exists(path):
        print(f"UYARI: config dosyası bulunamadı: {path}")
        return {}
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def merge_sources(nmap_hosts: list, mikrotik_hosts: list, unifi_hosts: list) -> list:
    """
    Tüm kaynakları MAC adresine göre tek bir kayıt setinde birleştirir.
    nmap canlı/ölü bilgisini verir; MikroTik/UniFi hostname ve bağlantı
    detayını (hangi AP/switch'e bağlı, DHCP durumu vb.) ekler.
    """
    merged = {}

    for h in nmap_hosts:
        mac = normalize_mac(h.get("mac", ""))
        key = mac if mac and mac != "-" else f"ip:{h['ip']}"
        merged[key] = {
            "ip": h["ip"],
            "mac": mac or "-",
            "hostname": h.get("hostname", "-"),
            "vendor": h.get("vendor", "-"),
            "detail": "-",
            "sources": ["nmap"],
        }

    for extra_list, label in ((mikrotik_hosts, "MikroTik"), (unifi_hosts, "UniFi")):
        for h in extra_list:
            mac = normalize_mac(h.get("mac", ""))
            if not mac:
                continue
            if mac in merged:
                entry = merged[mac]
                if entry["hostname"] in ("-", None) and h.get("hostname", "-") != "-":
                    entry["hostname"] = h["hostname"]
                detail_bits = [f"{h.get('interface', '-')}"]
                if h.get("status") not in (None, "-"):
                    detail_bits.append(h["status"])
                entry["detail"] = " / ".join(b for b in detail_bits if b and b != "-") or "-"
                if label not in entry["sources"]:
                    entry["sources"].append(label)
            else:
                # nmap bu cihazı görmedi (ör. taramadan hemen önce ayrıldı ya da
                # ICMP/ARP'a cevap vermiyor) ama MikroTik/UniFi biliyor -> yine de listele
                merged[mac] = {
                    "ip": h.get("ip", "-"),
                    "mac": mac,
                    "hostname": h.get("hostname", "-"),
                    "vendor": "-",
                    "detail": h.get("interface", "-"),
                    "sources": [label],
                }

    def ip_key(item):
        try:
            return ipaddress.ip_address(item["ip"])
        except ValueError:
            return ipaddress.ip_address("255.255.255.255")

    return sorted(merged.values(), key=ip_key)


def print_merged_table(subnet: str, hosts: list):
    print(f"\nTaranan subnet: {subnet}")
    print(f"Toplam görülen cihaz sayısı: {len(hosts)}\n")

    if not hosts:
        print("Hiç cihaz bulunamadı.")
        return

    c_ip, c_mac, c_host, c_detail, c_src = 16, 19, 22, 26, 20
    header = f"{'IP':<{c_ip}} {'MAC':<{c_mac}} {'HOSTNAME':<{c_host}} {'DETAY':<{c_detail}} {'KAYNAK':<{c_src}}"
    print(header)
    print("-" * len(header))

    for h in hosts:
        hostname = (h["hostname"] or "-")[: c_host - 1]
        detail = (h["detail"] or "-")[: c_detail - 1]
        sources = ",".join(h["sources"])[: c_src - 1]
        print(f"{h['ip']:<{c_ip}} {h['mac']:<{c_mac}} {hostname:<{c_host}} {detail:<{c_detail}} {sources:<{c_src}}")


def main():
    parser = argparse.ArgumentParser(description="Ağ haritalama aracı (nmap + MikroTik + UniFi)")
    parser.add_argument("subnet", nargs="?", default=None, help="Örn: 192.168.1.0/24 (verilmezse otomatik algılanır)")
    parser.add_argument("--config", default=None, help="MikroTik/UniFi bilgilerini içeren config.json yolu")
    args = parser.parse_args()

    if not check_nmap_installed():
        print("HATA: 'nmap' sistemde bulunamadı.")
        print("Kurulum için: sudo apt install nmap   (Debian/Ubuntu/Kali)")
        print("              brew install nmap        (macOS)")
        print("              https://nmap.org/download.html (Windows)")
        sys.exit(1)

    is_root = hasattr(os, "geteuid") and os.geteuid() == 0

    if args.subnet:
        subnet = args.subnet
        try:
            ipaddress.ip_network(subnet, strict=False)
        except ValueError:
            print(f"HATA: '{subnet}' geçerli bir subnet/CIDR değil. Örnek: 192.168.1.0/24")
            sys.exit(1)
    else:
        local_ip = get_local_ip()
        subnet = guess_subnet(local_ip)
        print(f"Yerel IP algılandı: {local_ip}")
        print(f"Varsayılan subnet kullanılıyor: {subnet}")
        print("(Farklıysa: python3 netmap.py 192.168.X.0/24 şeklinde elle verin)\n")

    if not is_root:
        print("UYARI: root/sudo olmadan çalışıyorsunuz.")
        print("nmap'ten MAC adresi/üretici bilgisi büyük olasılıkla eksik gelecek.")
        print("Tam bilgi için: sudo python3 netmap.py\n")

    print(f"nmap ile taranıyor: {subnet} ...")
    xml_output = run_nmap_scan(subnet, with_os_vendor=is_root)
    nmap_hosts = parse_nmap_xml(xml_output)

    if not args.config:
        # Sadece nmap -> basit tablo
        print_table(subnet, nmap_hosts)
        return

    config = load_config(args.config)
    mikrotik_hosts = []
    unifi_hosts = []

    mt_cfg = config.get("mikrotik", {})
    if mt_cfg.get("enabled"):
        from mikrotik_source import get_mikrotik_data

        print(f"MikroTik sorgulanıyor: {mt_cfg.get('host')} ...")
        mikrotik_hosts = get_mikrotik_data(
            host=mt_cfg["host"],
            username=mt_cfg["username"],
            password=mt_cfg["password"],
            port=mt_cfg.get("port", 8728),
        )

    uf_cfg = config.get("unifi", {})
    if uf_cfg.get("enabled"):
        from unifi_source import get_unifi_data

        print(f"UniFi sorgulanıyor: {uf_cfg.get('base_url')} ...")
        unifi_hosts = get_unifi_data(
            base_url=uf_cfg["base_url"],
            username=uf_cfg["username"],
            password=uf_cfg["password"],
            site=uf_cfg.get("site", "default"),
            verify_ssl=uf_cfg.get("verify_ssl", False),
        )

    merged = merge_sources(nmap_hosts, mikrotik_hosts, unifi_hosts)
    print_merged_table(subnet, merged)


if __name__ == "__main__":
    main()