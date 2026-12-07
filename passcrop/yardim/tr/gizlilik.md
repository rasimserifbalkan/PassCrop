# Gizlilik

## Fotoğrafım bir yere gönderiliyor mu?

Hayır. Fotoğraf yalnız bu bilgisayarda, bellekte işlenir. Program kullanım verisi, çökme raporu ya da istatistik
göndermez; reklam ve analitik bileşeni yoktur.

Ücretsiz sürüm internete hiç bağlanmaz. **Yardım** menüsündeki "Sık sorulan sorular (çevrimiçi)" ve "Destek iste"
komutları ile **Hakkında** penceresindeki bağlantılar, tıkladığınızda tarayıcınızı ya da e-posta programınızı açar.

## Pro etkinleştirmede ne gönderilir?

Yalnız bir Pro anahtarı girdiyseniz program lisans sunucusuna bağlanır: etkinleştirirken, sonra 30 günde bir
yenilerken ve "Bu bilgisayardan kaldır"ı seçtiğinizde. Gönderilen yalnız üç şeydir: lisans anahtarınız, ürünün adı
(`passcrop`) ve bilgisayarınızın Windows kimliğinden türetilen bir özet. Kimliğin kendisi, bilgisayar ya da kullanıcı
adınız, program sürümü ve fotoğraflarınızla ilgili hiçbir şey gönderilmez.

## Fotoğrafımın kopyası bir yerde kalıyor mu?

Hayır. PassCrop fotoğrafın kopyasını saklamaz ve geçici dosya yazmaz. Diske yalnız sizin **Kaydet** ile seçtiğiniz
dosya yazılır. Özgün dosyanız değiştirilmez.

Kaydedilen dosyaya özgün fotoğraftaki konum ve cihaz bilgisi (EXIF) aktarılmaz.

## Bilgisayarımda ne saklanır?

`%LOCALAPPDATA%\PassCrop` klasöründe:

- `ayarlar.json`: dil, tema, son seçtiğiniz ölçü, baskı çözünürlüğü, pencerenin yeri ve eklediğiniz özel ölçüler
  (ad ve milimetreler). Dosya adı ya da klasör yolu saklanmaz.
- `lisans.json`: Pro anahtarı girdiyseniz anahtar ve sunucunun verdiği etkinleştirme belgesi.
- `log` klasörü: programın teknik günlüğü (açılış, kapanış, sorun kayıtları). Günlüğe dosya adı, klasör yolu ya da
  fotoğraf içeriği yazılmaz.
- `cokme.log`: program beklenmedik biçimde kapanırsa teknik iz.

Kayıt defterinde `HKEY_CURRENT_USER\Software\Gelkansoft\PassCrop` altında tek bir değer (`SonZaman`): programın gördüğü
en ileri saat. Yalnız bir sayıdır; Pro lisansı denetlenirken saatin geri alındığını fark etmek için kullanılır.

Günlükler yalnız siz gönderirseniz bilgisayarınızdan çıkar.

Microsoft Store sürümünde Windows bu klasörü ve kayıt defteri değerini uygulamanın kendi depolama alanında tutar ve
uygulamayı kaldırdığınızda uygulamayla birlikte kaldırır.
