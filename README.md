# Epson Mürekkep Pedi Sıfırlayıcı

Epson EcoTank yazıcıların (özellikle **L3250 / L3251** serisi ve diğer desteklenen L-serisi modellerin) USB kablosu üzerinden atık mürekkep pedi sayaçlarını okuyan ve sıfırlayan hafif masaüstü uygulaması.

## Önemli Uyarı
Bu yazılım yalnızca yazıcı anakartındaki (EEPROM) dijital sayacı sıfırlar. Yazılım sıfırlamadan önce yazıcının içindeki fiziksel atık mürekkep pedini mutlaka değiştirin veya temizleyin; aksi halde mürekkep taşması yaşanabilir.

---

## macOS Kullanımı

### 1. Hazır `.app` Paketini Çalıştırma
1. Yazıcıyı bilgisayara **USB kablosu** ile bağlayın ve açın.
2. `dist/Epson Ped Reset.app` dosyasına çift tıklayın.
   - *(macOS ilk açılışta geliştirici uyarısı verirse: **Sistem Ayarları > Gizlilik ve Güvenlik** bölümünden **Yine de Aç** seçeneğini kullanın.)*
3. **Model Seçimi** alanından modelinizi (varsayılan `L3251`) seçin ve **Yazıcıyı Oku** butonuna tıklayın.
   - *(macOS çekirdek sürücüsü USB Interface 0'ı kilitlediği için uygulama `Otomatik (Önerilen)` modunda otomatik olarak Interface 1 üzerinden bağlanır.)*
4. Sayaç değerlerini gördükten sonra **Mürekkep Pedini Sıfırla (%0)** butonuna tıklayın ve onaylayın.
5. İşlem tamamlandıktan sonra **yazıcıyı güç tuşundan kapatıp açın**.

### 2. Kaynak Koddan Çalıştırma
```bash
./run.sh
```

### 3. macOS `.app` Yeniden Derleme
```bash
./build_mac.sh
```
Çıktı `dist/Epson Ped Reset.app` içine oluşturulur.

---

## Windows `.exe` Oluşturma

PyInstaller çapraz derleme yapamadığı için macOS üzerinden doğrudan Windows `.exe` üretilemez; ancak proje bunun için hazır iki yola sahiptir:

### Yöntem 1: Windows Bilgisayar Olmadan (GitHub Actions)
1. Bu klasörü bir GitHub reposuna gönderin (`git init && git add . && git commit -m "init" && git push`).
2. GitHub'da **Actions > Build Windows EXE** iş akışı otomatik çalışacaktır (veya **Run workflow** ile manuel başlatabilirsiniz).
3. İşlem bitince **Artifacts** bölümünden `Epson-Ped-Reset-Windows` (`Epson Ped Reset.exe`) dosyasını indirin.

### Yöntem 2: Doğrudan Windows Bilgisayarda (`build_win.bat`)
1. Windows bilgisayarda Python 3.11+ kurulu olduğundan emin olun.
2. Proje klasöründeki `build_win.bat` dosyasına çift tıklayın (veya komut satırında `build_win.bat` çalıştırın).
3. Tek dosyalık çalıştırılabilir uygulama `dist\Epson Ped Reset.exe` olarak oluşturulacaktır.

---

## Lisans / Kaynaklar
Bu proje [Ircama/epson_print_conf](https://github.com/Ircama/epson_print_conf) ve `epson-usb` kütüphanesi üzerine kuruludur (`vendor/LICENSE-epson_print_conf.txt`).
