# Aynı Uygulamayı Üç Bulut Yöntemiyle Yayınlama ve Karşılaştırma

**Bulut Bilişim dersi, Proje 34** · Emre Işıkveren · Samsun Üniversitesi, Yazılım Mühendisliği · Öğretim elemanı: Enes Çelik · Aralık 2026

Demo videosu: https://youtu.be/UO7VjfgKxmY

Çalışan adresler:

- Sanal makine: http://74.152.67.52/docs (maliyet oluşturmaması için kapatıldı, istenirse yeniden açılır)
- Konteyner: https://notlar-konteyner.yellowsand-37458ef9.belgiumcentral.azurecontainerapps.io/docs
- Serverless: https://notlar-serverless-emre34.azurewebsites.net/docs

Konteyner ve serverless boşta kaldıysa ilk açılış birkaç saniye sürebilir.

## Özet

Aynı REST API (not servisi) Azure'da sanal makine, konteyner ve serverless olarak ayrı ayrı yayınlandı. Üçü de aynı kodu ve aynı yönetilen veritabanını kullandı. Yanıt süresi, ölçeklenme, cold start, maliyet ve kurulum süresi karşılaştırıldı.

| Ölçüt | Sanal makine | Konteyner | Serverless |
|---|---|---|---|
| Yanıt süresi, 100 kullanıcı (p95) | **11 ms** | 12 ms | 23 ms |
| Ani yükte ölçeklenme | Yok, 1 kopya | 32 sn'de 5 kopya (sınır 5) | **5 sn'de 38 kopya** |
| Cold start (ortanca) | **Yok** | 9,6 sn | 2,1 sn |
| Aylık maliyet, günde 1 saat trafik | 82 $ | 5 $ | **4 $** |
| Aylık maliyet, kesintisiz trafik | **82 $** | 113 $ | 188 $ |
| Yayınlama süresi (araç kurulumu hariç) | 30 dk | 55 dk | **20 dk** |

**Sonuç:** Tek bir kazanan yok. Trafik sürekli ve öngörülebilirse sanal makine, düzensiz ve ani artıyorsa serverless, ikisinin arasında esneklik isteniyorsa konteyner uygun.

## 1. Amaç

Bir uygulamayı buluta koymanın üç temel yolu, geliştirici ile sağlayıcı arasındaki iş bölümünü farklı kurar. Bu projede uygulama sabit tutulup yalnızca yayınlama yöntemi değiştirildi. Böylece ölçülen farkların mümkün olduğunca yöntemden gelmesi amaçlandı.

## 2. Uygulama ve mimari

![Sistem mimarisi](docs/img/mimari.png)

Uygulama Python 3.12 ve FastAPI ile yazıldı:

| İstek | Görevi |
|---|---|
| `GET /health` | Veritabanına gitmeden durum, yöntem ve kopya adı döner |
| `GET /notes` | Son notları listeler |
| `POST /notes` | Not ekler (201) |
| `GET /notes/{id}`, `DELETE /notes/{id}` | Tek notu getirir, siler (204); yoksa 404 |

**Tasarım kararları**

- **Tek kod tabanı:** Üç yöntem de `app/` klasörünü çalıştırır. Serverless için yalnızca `function_app.py` eklendi, FastAPI uygulamasını Functions'a bağlar.
- **Bağlantı havuzu:** Her kopya en fazla 5 veritabanı bağlantısı açıp tekrar kullanır (`app/db.py`). Serverless onlarca kopyaya çıktığında veritabanının bağlantı sınırını korur.
- **`/health` ayrı tutuldu:** Cold start ölçümüne veritabanı süresi karışmaz.
- **SQL parametreleri:** Kullanıcı verisi sorgu metnine elle eklenmez, sürücünün parametreleriyle geçirilir. SQL injection'a karşı önlemdir.

## 3. Kullanılan bulut servisleri

| Servis | Kullanım | Ayar |
|---|---|---|
| Azure Virtual Machines | 1. yöntem | Standard_D2as_v4 (2 vCPU, 8 GB), Ubuntu 24.04, uvicorn 2 işçi |
| Azure Container Apps | 2. yöntem | Kopya başına 1 vCPU ve 2 GB, 0-5 kopya |
| Azure Functions | 3. yöntem | Flex Consumption, Python 3.12 |
| Azure SQL Database | Ortak veritabanı | Basic; yük testi sırasında S3 |
| Azure Container Registry | Docker imajı | Standard |
| Cost Management, Policy | Bütçe uyarısı, izinli bölgeler | Aylık 20 $, %50 ve %90 uyarı |

**Bölge neden Belgium Central?** Öğrenci aboneliği yalnızca beş bölgeye izin veriyordu. İlk tercih olan PostgreSQL denenen dört bölgede açılamadı: Germany West Central aboneliğe kapalıydı, Austria East'te istenen boyut yoktu, Spain Central ve Belgium Central'da kapasite doluydu. Sanal makine kotası, Container Apps ve Functions'ın birlikte bulunduğu Belgium Central seçildi ve veritabanı olarak Azure SQL'e geçildi.

**Güvenlik:** Şifre depoda bulunmaz. Sanal makinede yalnızca yöneticinin okuyabildiği bir dosyada, Container Apps'te gizli değer, Functions'ta uygulama ayarı olarak tutulur. Sunucuya SSH anahtarıyla bağlanılır. Bilinen zayıflık: SQL güvenlik duvarı tüm Azure hizmetlerine açıktır ve sanal makine HTTP kullanır. Gerçek bir ürün için sanal ağ, yönetilen kimlik ve HTTPS gerekir.

## 4. Kurulum

Komutlar PowerShell içindir. `<...>` alanları doldurulmalıdır. Gerekenler: Python 3.12, Docker Desktop, Azure CLI, Azure Functions Core Tools, k6.

**Yerelde çalıştırma.** Proje klasöründe `.env` dosyası oluşturulur (`DB_SERVER`, `DB_USER`, `DB_PASSWORD`, `DB_NAME`):

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload --env-file .env
```

**Ortak kaynaklar**

```powershell
az group create --name rg-bulut-34 --location germanywestcentral
az config set defaults.location=belgiumcentral
az sql server create -g rg-bulut-34 -n <sql-sunucu> --admin-user <kullanici> --admin-password '<sifre>'
az sql server firewall-rule create -g rg-bulut-34 -s <sql-sunucu> -n azure --start-ip-address 0.0.0.0 --end-ip-address 0.0.0.0
az sql db create -g rg-bulut-34 -s <sql-sunucu> -n notlar --service-objective Basic --backup-storage-redundancy Local
```

**1. Sanal makine**

```powershell
az vm create -g rg-bulut-34 -n vm-notlar --image Ubuntu2404 --size Standard_D2as_v4 --admin-username azureuser --generate-ssh-keys
az vm open-port -g rg-bulut-34 -n vm-notlar --port 80
```

Sunucuda depo `~/notlar` klasörüne çekilir, sanal ortam kurulur, ayarlar `/etc/notlar.env` dosyasına yazılır ve [deploy/vm/notlar.service](deploy/vm/notlar.service) systemd'ye eklenir:

```bash
sudo apt update && sudo apt install -y python3-venv git
git clone https://github.com/Sponys41/Bulut-uc-yontem.git ~/notlar && cd ~/notlar
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
sudo nano /etc/notlar.env && sudo chmod 600 /etc/notlar.env
sudo cp deploy/vm/notlar.service /etc/systemd/system/
sudo systemctl daemon-reload && sudo systemctl enable --now notlar
```

**2. Konteyner**

```powershell
az acr create -g rg-bulut-34 -n <kayit> --sku Standard --admin-enabled true
az acr login -n <kayit>
docker build -t <kayit>.azurecr.io/notlar:v1 .
docker push <kayit>.azurecr.io/notlar:v1
az containerapp env create -g rg-bulut-34 -n env-notlar
az containerapp create -g rg-bulut-34 -n notlar-konteyner --environment env-notlar `
  --image <kayit>.azurecr.io/notlar:v1 --registry-server <kayit>.azurecr.io `
  --target-port 8000 --ingress external --cpu 1.0 --memory 2.0Gi --min-replicas 0 --max-replicas 5 `
  --secrets "db-password=<sifre>" `
  --env-vars "DB_SERVER=<...>" "DB_USER=<...>" "DB_NAME=notlar" "DB_PASSWORD=secretref:db-password" "DEPLOY_METHOD=konteyner"
```

**3. Serverless**

```powershell
az storage account create -g rg-bulut-34 -n <depolama> --sku Standard_LRS --allow-blob-public-access false
az functionapp create -g rg-bulut-34 -n <uygulama> --storage-account <depolama> --flexconsumption-location belgiumcentral --runtime python --runtime-version 3.12
az functionapp config appsettings set -g rg-bulut-34 -n <uygulama> --settings "DB_SERVER=<...>" "DB_USER=<...>" "DB_NAME=notlar" "DB_PASSWORD=<sifre>" "DEPLOY_METHOD=serverless"
func azure functionapp publish <uygulama> --python
```

## 5. Ölçüm yöntemi

- Testler, üç uygulamayla aynı bölgedeki ayrı bir makineden (`vm-test`) k6 ile çalıştırıldı. İlk deneme mobil internetten yapıldı, ağ dalgalanması yüzünden geçersiz sayıldı.
- **Yük testi** (`testler/yuk.js`): 5, 25 ve 100 sanal kullanıcı, 60'ar saniye, 3 tur. Her tur `/health` ve `/notes` isteği içerir; beş turda bir not eklenip silinir. Tablolarda üç turun ortancası verildi.
- **Ölçeklenme testi** (`testler/olcek.js`): En az 10 dakikalık bekleme sonrası 100 kullanıcı bir anda bağlandı, cevap veren farklı kopyalar sayıldı. Tek deneme yapıldı.
- **Cold start testi** (`testler/soguk.sh`): 20 dakika boşta bırakılan uygulamaya ilk istek, 5 tekrar.
- Yük testinde veritabanı S3 seviyesine yükseltildi, böylece darboğazın veritabanı olması önlenmek istendi.

Ham sonuçlar `sonuclar-azure/` klasöründe, grafikleri üreten kod `docs/grafikler.py` dosyasındadır.

## 6. Sonuçlar

### 6.1 Yanıt süresi

![Yanıt süresi](docs/img/yanit-suresi.png)

| 100 kullanıcı | Sanal makine | Konteyner | Serverless |
|---|---|---|---|
| Listeleme, ortanca | 5 ms | 7 ms | 13 ms |
| Listeleme, p95 | 11 ms | 12 ms | 23 ms |
| Listeleme, p99 | 23 ms | 25 ms | 61 ms |
| Not ekleme, p95 | 28 ms | 27 ms | 37 ms |
| İstek/sn | 768 | 757 | 679 |

Sanal makine en hızlısı çıktı, konteyner hemen arkasında. Serverless yaklaşık iki kat yavaş, ancak 23 ms kullanıcının fark edeceği bir süre değil. Farkın bir kısmı ağ yolundan gelebilir: sanal makineye doğrudan HTTP ile, diğer ikisine HTTPS ve Azure'un yönlendiricisi üzerinden ulaşıldı.

100 kullanıcı hiçbir yöntemi zorlamadı. Kullanıcılar turlar arasında 0,3 saniye beklediği için istek/sn değerleri azami kapasiteyi göstermez.

### 6.2 Ölçeklenme hızı

![Ölçeklenme](docs/img/olceklenme.png)

Serverless 4,9 saniyede 38 kopyaya çıktı. Konteyner, belirlenen 5 kopya sınırına 32,4 saniyede ulaştı. Tek sanal makine kendiliğinden ölçeklenmez; bunun için ayrıca Virtual Machine Scale Sets kurmak gerekir. Kopyaların gücü ve sınırları farklı olduğundan sayılar doğrudan kapasite karşılaştırması değildir.

### 6.3 Cold start

| Yöntem | İlk istek, ortanca | En kısa - en uzun |
|---|---|---|
| Sanal makine | Yok (sürekli açık) | - |
| Konteyner | 9,6 sn | 7,5 - 12,9 sn |
| Serverless | 2,1 sn | 1,9 - 2,3 sn |

Konteyner uyandıktan sonra her istek 0,03 saniyede cevaplandı. Serverless'ta beş denemenin üçünde ilk istekten sonraki istekler de yaklaşık 2 saniye sürdü. Olası açıklama, bu isteklerin henüz ısınmamış başka kopyalara gitmesidir; doğrulanmadı.

### 6.4 Azure Monitor

<img src="docs/img/dtu.png" width="58%" alt="SQL veritabanı DTU yüzdesi">

Azure Monitor'e göre veritabanı 23.12.2026 akşamındaki testlerde en fazla %44 yüklendi. Yani veritabanı darboğaz olmadı, yöntemler arasındaki farklar veritabanının tıkanmasından kaynaklanmıyor.

### 6.5 Aylık maliyet tahmini

![Maliyet tahmini](docs/img/maliyet-tahmini.png)

Tahmin, Belgium Central liste fiyatlarıyla ([Azure Retail Prices API](https://prices.azure.com/api/retail/prices), Aralık 2026) hesaplandı. Varsayım: trafik geldiği saatlerde saniyede 10 istek, tek kopya. Aylık ücretsiz kotalar düşüldü, 12 aylık öğrenci hakları düşülmedi.

| Kalem | Birim fiyat |
|---|---|
| Sanal makine D2as_v4 / genel IP / 32 GB disk | 0,104 $/saat / 0,005 $/saat / 2,40 $/ay |
| Container Apps, aktif | vCPU 0,000031 $/sn, bellek 0,000004 $/GiB-sn, 0,52 $/milyon istek |
| Container Registry, Basic (kurulumda Standard kullanıldı, tahminde yeterli olan Basic alındı) | 0,1666 $/gün |
| Functions Flex Consumption | 0,000034 $/GB-sn, 0,50 $/milyon çalıştırma |
| Azure SQL Basic (üçünde ortak, grafiğe dahil değil) | 0,161 $/gün, yaklaşık 4,90 $/ay |

Bu varsayımlarla sanal makine, ayda yaklaşık **326 saatten** fazla trafikte serverless'tan, **534 saatten** fazla trafikte konteynerden ucuz hâle geliyor. Konteynerde cold start'ı önlemek için bir kopyayı sürekli açık tutmak, az trafikte maliyeti ayda yaklaşık 30 $ artırır.

**Gerçek harcama** (Ek A) tahminin bir sınırını gösterdi: proje boyunca Functions 1,38 $ ile en pahalı kalem oldu. Olası neden, yük testlerinde onlarca kopyanın aynı anda çalışmasıdır; tahmin ise tek kopya varsayar. Bu tutar, ücretsiz kotanın öğrenci aboneliğinde uygulanmamış olabileceğini de düşündürüyor. Kota uygulanmazsa günde 1 saat trafikte serverless yaklaşık 8 $, konteyner yaklaşık 10 $ tutar; sıralama değişmez.

### 6.6 Kurulum ve bakım süresi

| Yöntem | Araç kurulumu | Yayınlama | Not |
|---|---|---|---|
| Sanal makine | - | 30 dk | İşletim sistemi, servis, port ve güncellemeler geliştiricide |
| Konteyner | 125 dk (Docker ve WSL) | 55 dk | Araç kurulumu bir kez yapılır |
| Serverless | 10 dk | 20 dk | Yalnızca kod gönderildi |

Süreler çalışma kayıtlarından 5 dakikaya yuvarlanarak tahmin edildi. Bakım yükü testte de görüldü: Ubuntu'nun otomatik güncellemesi API'yi yük testi sırasında yeniden başlattı ve o testteki isteklerin %1,91'i başarısız oldu. Diğer iki yöntemde yük testleri hatasız tamamlandı. Durdurulan sanal makinenin IP adresi ve diski de ücretlenmeye devam etti.

## 7. Hangi durumda hangi yöntem?

| Durum | Öneri | Neden |
|---|---|---|
| Sürekli ve öngörülebilir trafik | Sanal makine | En düşük gecikme, sabit ve bu durumda en düşük maliyet |
| Günde birkaç saat, düzensiz ya da ani trafik | Serverless | Boşta neredeyse ücretsiz, en hızlı ölçeklenme |
| Farklı ortamlara taşınacak, bağımlılığı çok uygulama | Konteyner | Aynı imaj her yerde çalışır, hız sanal makineye yakın |
| Gecikmeye duyarlı ama az trafikli uygulama | Konteyner, en az 1 kopya | Cold start kalkar, maliyet sanal makineden düşük |
| İşletim sistemi üzerinde tam denetim gereken iş | Sanal makine | Her ayar geliştiricide |

Bu projedeki gibi az kullanılan bir not servisi için tercihim **serverless** olurdu: en kısa sürede yayınlandı, ani yüke en hızlı uyum sağladı ve düşük trafikte en ucuzu. Bedeli, boşta kaldıktan sonraki ilk isteğin yaklaşık 2 saniye sürmesi.

## 8. Karşılaşılan başlıca sorunlar

| Sorun | Sebep | Çözüm |
|---|---|---|
| PostgreSQL dört bölgede açılamadı | Abonelik kısıtı, boyut ve kapasite eksikliği | Azure SQL Database'e geçildi |
| Ücretsiz sanal makine boyutları kapalı | Abonelik kısıtı | Kotası olan D2as_v4 seçildi, kullanılmadığında durduruldu |
| Sağlayıcı kayıtlı değil hatası | Yeni abonelikte hizmetler kapalı | `az provider register` |
| Konteynerde veritabanına bağlanılamadı | Docker, `.env` içindeki tırnakları şifrenin parçası saydı | Tırnaklar kaldırıldı |
| İlk yük testi tutarsız | Mobil internet | Test Azure içindeki bir makineye taşındı |

## 9. Sınırlılıklar

Kaynaklar eşit değildir: sanal makine 2 vCPU, konteyner kopyası 1 vCPU kullandı. Ölçeklenme testi tek denemedir. Tek bölge ve tek uygulama denendi. Maliyet tahmini 10 istek/sn varsayımına bağlıdır, gerçek kullanımda değişir.

## Ek A. Çalışan sistem ve konsol görüntüleri

Üç yöntemden eklenen notlar aynı listede görünüyor, yani üçü de aynı veritabanını kullanıyor.

<p><img src="docs/img/vm-notes.png" width="31%" alt="Sanal makine"> <img src="docs/img/konteyner-notes.png" width="31%" alt="Konteyner"> <img src="docs/img/serverless-notes.png" width="31%" alt="Serverless"></p>

Kaynak grubu (Austria East'teki PostgreSQL kaydı, 3. bölümde anlatılan başarısız denemeden kalmadır):

<img src="docs/img/kaynaklar.png" width="72%" alt="Kaynak grubu">

Harcama özeti (24.12.2026 saat 15.00, toplam yaklaşık 4,11 $; veriler ekrana gecikmeli yansıyabilir):

<img src="docs/img/maliyet.png" width="36%" alt="Harcama özeti">

## Ek B. Yapay zekâ kullanım beyanı

Bu projede Anthropic'in **Claude** adlı yapay zekâ asistanı kullanıldı:

- **Kod:** API, veritabanı katmanı, Dockerfile, Functions bağlantısı, systemd dosyası ve k6 testleri Claude tarafından yazıldı.
- **Kurulum:** Azure komutları ve hata çözümleri Claude'un yönlendirmesiyle uygulandı.
- **Analiz ve rapor:** Ölçümlerin özetlenmesi, grafikler, mimari diyagram, maliyet hesabı ve rapor taslağı Claude ile hazırlandı.

Azure hesabı, kaynakların kurulumu, yayınlama, testlerin çalıştırılması ve sonuçların toplanması öğrenci tarafından yapıldı.
