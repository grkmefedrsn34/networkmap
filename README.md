# netmap

> 🌱 **Open source and open to contributions!** Bug reports, feature ideas
> and pull requests are all welcome — see [CONTRIBUTING.md](CONTRIBUTING.md)
> for how to get started.

Yerel ağınızı haritalayan basit bir komut satırı aracı. `nmap` ile aktif
cihazları keşfeder; isteğe bağlı olarak **MikroTik RouterOS API** (DHCP
lease + ARP tablosu) ve **UniFi Controller API** (bağlı istemciler +
AP/switch bilgisi) ile sonuçları zenginleştirir.

## Özellikler

- Yerel IP'den subnet'i otomatik algılar (`/24` varsayımı)
- `nmap -sn` ile host discovery (IP, MAC, üretici, hostname)
- MikroTik DHCP lease + ARP tablosunu çekip MAC bazlı eşleştirir
- UniFi'den bağlı istemcileri ve UniFi cihazlarını (AP, switch, gateway) çeker
- Tüm kaynakları tek bir tabloda birleştirir, hangi cihazın nereden göründüğünü gösterir
- MikroTik/UniFi kimlik bilgilerini hiçbir yere kaydetmeden, her çalıştırmada terminalden sorar (şifre gizli girilir)

## Gereksinimler

- Python 3.7+
- [nmap](https://nmap.org/download.html) (sistem paketi — Windows'ta Npcap ile birlikte kurulur)
- `pip install -e .` ile otomatik kurulan: `librouteros`, `requests`

## Kurulum

### Linux (Debian/Ubuntu/Kali)

```bash
sudo apt install nmap
cd netmap-tool
pip install -e . --break-system-packages
```

### macOS

```bash
brew install nmap
cd netmap-tool
pip install -e .
```

### Windows

1. [nmap self-installer](https://nmap.org/download.html)'ı indirip kurun — kurulum sırasında **Npcap**'i de işaretli bırakın.
2. PowerShell/CMD'yi kapatıp yeniden açın, `nmap --version` ile kurulumu doğrulayın.
3. Paketi kurun:

   ```powershell
   cd netmap-tool
   pip install -e .
   ```

4. `netmap` komutu tanınmazsa (PATH sorunu), doğrudan modül olarak çalıştırın:

   ```powershell
   python -m netmap_tool.cli
   ```

> İzole bir kurulum istiyorsanız (`pip install -e .` yerine) her platformda `pipx install .` kullanabilirsiniz.

## Kullanım

```bash
netmap                             # otomatik subnet algıla, sadece nmap tara
sudo netmap                        # MAC/üretici bilgisiyle tam tarama (Linux/macOS)
netmap 192.168.1.0/24              # subneti elle belirt

netmap --mikrotik                  # MikroTik bilgisini terminalden sor, sonuca ekle
netmap --unifi                     # UniFi controller bilgisini terminalden sor, sonuca ekle
sudo netmap --mikrotik --unifi     # ikisi birden + tam nmap taraması

netmap --config config.json        # bilgileri sormak yerine kayıtlı bir dosyadan oku (otomasyon için)
```

Windows'ta admin yetkisi gereken taramalar için PowerShell'i **"Yönetici olarak çalıştır"** ile açıp `sudo` olmadan aynı komutları kullanın.

### MikroTik için hazırlık

Router'da API servisini açın ve salt-okunur bir kullanıcı oluşturun (tam yetkili admin hesabını script'e vermeyin):

```
/ip service enable api
/user group add name=readonly policy=api,read
/user add name=netmap-ro group=readonly password=GÜÇLÜ_BİR_ŞİFRE
```

`netmap --mikrotik` çalıştırıldığında router IP'si, port (varsayılan 8728), kullanıcı adı ve şifre sorulur.

### UniFi için hazırlık

Controller adresini hazır edin:
- UDM / UDM-Pro / UDM-SE: `https://<controller-ip>`
- Klasik Cloud Key / self-hosted controller: `https://<controller-ip>:8443`

`netmap --unifi` çalıştırıldığında controller adresi, site adı (varsayılan `default`), kullanıcı adı ve şifre sorulur. Controller'lar genelde self-signed sertifika kullandığı için SSL doğrulaması varsayılan olarak kapalıdır; sadece güvendiğiniz yerel ağdan eriştiğinizden emin olun.

### Çıktı örneği (MikroTik/UniFi ile birleştirilmiş)

```
IP               MAC                 HOSTNAME               DETAY                      KAYNAK
----------------------------------------------------------------------------------------------
192.168.1.1      aa:bb:cc:dd:ee:01   MikroTik-Router        -                          nmap,MikroTik
192.168.1.10     aa:bb:cc:dd:ee:02   calisma-laptop         ether1 / bound             nmap,MikroTik
192.168.1.25     aa:bb:cc:dd:ee:03   iphone-gorkem          bağlı: aa:bb:cc:...        UniFi-Client
```

## config.json ile otomasyon (opsiyonel)

Her seferinde bilgi girmek istemiyorsanız `config.example.json` dosyasını `config.json` olarak kopyalayıp doldurabilirsiniz:

```bash
cp config.example.json config.json
```

**`config.json`'u asla paylaşmayın veya git'e eklemeyin** — şifreler düz metin olarak durur. `.gitignore`'a eklemeyi unutmayın.

## Proje yapısı

```
netmap-tool/
├── pyproject.toml              # paket tanımı, 'netmap' komutunu kaydeder
├── config.example.json         # örnek config (kopyalayıp doldurun)
├── README.md
└── netmap_tool/
    ├── __init__.py
    ├── cli.py                  # ana komut, argparse, nmap + birleştirme mantığı
    ├── mikrotik_source.py      # RouterOS API entegrasyonu
    └── unifi_source.py         # UniFi Controller API entegrasyonu
```

## Yasal uyarı

Bu araç **yalnızca yönetiminden sorumlu olduğunuz veya tarama için yazılı izniniz olan ağlarda** kullanılmalıdır. Başka birinin ağını izinsiz taramak, bulunduğunuz ülkenin bilişim suçları mevzuatına (Türkiye'de TCK md. 243-245) göre suç teşkil edebilir.

## Contributing

This project is open source and under active development. Whether it's a
bug report, a new integration (another router/controller vendor), a
documentation fix, or just an idea — see [CONTRIBUTING.md](CONTRIBUTING.md)
for details on how to get involved.
