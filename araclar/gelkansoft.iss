; Gelkansoft ortak kurulum sablonu v1.2.1 -- DEGISTIRME. Kaynak: gelkansoft.com/koruma/kurulum/gelkansoft.iss
; Kural kaynagi: proje-baslama-talimatlari.md 8.3. Degisiklikler: koruma/kurulum/DEGISIKLIKLER.md
;
; Urun bu dosyayi DEGISTIRMEDEN kendi araclar/ klasorune kopyalar; kendi araclar/kurulum.iss'i makrolari tanimlar ve
; bunu #include eder (ornek: koruma/kurulum/ornek/). Uruna ozgu temizlik urun dosyasinda, Inno olay oznitelikleriyle
; (bildirimden ONCEKI satirda <event('CurUninstallStepChanged')>) yazilir; bu dosyadaki olaylarin yerine gecmez, yanina eklenir.
; DIKKAT: bu dosya [Code] bolumuyle biter. #include'dan sonraki ilk satir bir bolum basligi ([Code], [Files] ...) olmali;
; araya yazilan ";" yorumu Pascal kodu sayilir ve derleme "'BEGIN' expected" ile durur.
;
; Zorunlu makrolar:
;   UrunAdi      gorunen ad, kurulum klasoru, Baslat menusu ("PasteGuard")
;   UrunExe      ana exe ("PasteGuard.exe")
;   AppId        ILK yayindaki yazimla BIREBIR ("{{4CBC59B2-E1C2-4E3E-A172-46D3AA6FF511}"). Hic degismez: guncelleme
;                ve kaldirma buna baglidir. Yazimi degisirse (parantez dahil) Windows onu baska program sayar.
;   SiteKodu     gelkansoft.com/<site kodu>/ ("pasteguard")
;   KurulumTuru  "kullanici" (yonetici gerekmez) | "bilgisayar" (yonetici gerekir)  -- 8.3.1
;   Baslangic    "run"     : "Windows ile baslat" = HKCU\...\Run degeri, ad = UrunAdi (yalniz kullanici kurulumu;
;                            program Ayarlar'daki anahtarla AYNI ad ve degeri yazmali)
;                "program" : kurulum exe'yi --baslangici-kur ile, kaldirma --baslangici-kaldir ile cagirir (zamanlanmis
;                            gorev gibi yonetici isteyen yontemler; exe iki bayragi da bilip cikis kodu 0 ile donmeli)
;                "yok"     : secenek gosterilmez
;   Surum        "1.2.0" (yalniz rakam ve nokta), Kaynak: Nuitka .dist klasoru -- ikisi de derle.py'den /D ile
;   Lisanslar    konsolide ucuncu taraf lisans metni dosyasi (THIRD-PARTY-LICENSES.md olarak kurulur). 8.3.2: LGPL
;                bilesenlerin (Qt, WinDivert) lisans metni kurulumla gider -- v1.0.1'den beri ZORUNLU
; Istege bagli:
;   VeriAdi      veri klasoru ve kayit defteri adi, varsayilan UrunAdi (%LOCALAPPDATA% ya da %ProgramData% altinda)
;   BaslangicArg "run" degerinde exe'den sonra gelen arguman ("--tepsi")
;   Simge        kurulum programinin .ico dosyasi
;   CiktiKlasoru, CiktiAdi (varsayilan <UrunAdi>-Setup-<Surum>)
;   EtkinlestirmeBagi  tanimliysa (deger onemsiz) "gelkansoft-<SiteKodu>://" URL semasi kaydedilir: anahtar e-postasindaki
;                tek tik etkinlestirme bagi programi "<exe>" "%1" ile acar (v1.1.0). YALNIZ program bagi isliyorsa tanimla
;                (lisans_istemcisi 1.1.0 baglanti_anahtari + Lisans penceresini doldurma); kaldirmada anahtar silinir.
;   KorunacakVeriDosyasi  veri klasorunde bu adla dosya varsa kaldirma "verileri sil" sorusunu SORMAZ, veri kalir (v1.2.0).
;                Kurtarma bilgisi tasiyan urun icin (PlugLedger: geri alinamamis USB politikasi). Urun, kendi kaldirma
;                olayinda isi basariyla geri alinca dosyayi siler; alamazsa birakir ve kullaniciya kendisi soyler.

#define GelkansoftKurulumSurumu "1.2.0"

#ifndef UrunAdi
  #error UrunAdi tanimli degil (koruma/kurulum/README.md)
#endif
#ifndef UrunExe
  #error UrunExe tanimli degil
#endif
#ifndef AppId
  #error AppId tanimli degil: ilk yayindaki yazimla birebir
#endif
#ifndef SiteKodu
  #error SiteKodu tanimli degil
#endif
#ifndef KurulumTuru
  #error KurulumTuru tanimli degil: kullanici ya da bilgisayar
#endif
#ifndef Baslangic
  #error Baslangic tanimli degil: run, program ya da yok
#endif
#ifndef Surum
  #error Surum tanimli degil: derle.py ile derleyin (/DSurum=...)
#endif
#ifndef Kaynak
  #error Kaynak tanimli degil: derle.py ile derleyin (/DKaynak=...)
#endif
#ifndef Lisanslar
  #error Lisanslar tanimli degil: ucuncu taraf lisans metni kurulumla gitmeli (8.3.2)
#endif
#ifndef VeriAdi
  #define VeriAdi UrunAdi
#endif
#ifndef CiktiAdi
  #define CiktiAdi UrunAdi + "-Setup-" + Surum
#endif

#if KurulumTuru == "kullanici"
  #define Yetki "lowest"
  #define VeriKoku "{localappdata}"
#elif KurulumTuru == "bilgisayar"
  #define Yetki "admin"
  #define VeriKoku "{commonappdata}"
#else
  #error KurulumTuru yalniz kullanici ya da bilgisayar olabilir
#endif

#if Baslangic != "run" && Baslangic != "program" && Baslangic != "yok"
  #error Baslangic yalniz run, program ya da yok olabilir
#endif
#if Baslangic == "run" && KurulumTuru != "kullanici"
  #error Baslangic=run yalniz kullanici kurulumunda: yonetici kurulumunda HKCU kurulumu yapan kullanicinindir
#endif

[Setup]
AppId={#AppId}
AppName={#UrunAdi}
AppVersion={#Surum}
AppVerName={#UrunAdi} {#Surum}
AppPublisher=Gelkansoft
AppPublisherURL=https://gelkansoft.com/{#SiteKodu}/
AppSupportURL=https://gelkansoft.com/{#SiteKodu}/
AppContact=support@gelkansoft.com
VersionInfoVersion={#Surum}
VersionInfoCompany=Gelkansoft
VersionInfoProductName={#UrunAdi}
VersionInfoDescription={#UrunAdi} Setup
; Dosya ozelliklerinde telif satiri (VersionInfoCopyright buradan gelir). Bos surum bilgisi, imzasiz
; dosyalarda antivirus yapay ogrenme tespitini artiran sinyallerden biri (v1.0.2)
AppCopyright=Copyright (C) Gelkansoft
PrivilegesRequired={#Yetki}
; Kullanici kurulumunda %LOCALAPPDATA%\Programs\<Urun>, yonetici kurulumunda C:\Program Files\<Urun> (64 bit kip)
DefaultDirName={autopf}\{#UrunAdi}
DefaultGroupName={#UrunAdi}
DisableProgramGroupPage=yes
DisableWelcomePage=no
UninstallDisplayIcon={app}\{#UrunExe}
UninstallDisplayName={#UrunAdi}
OutputBaseFilename={#CiktiAdi}
#ifdef CiktiKlasoru
OutputDir={#CiktiKlasoru}
#endif
#ifdef Simge
SetupIconFile={#Simge}
#endif
Compression=lzma2/max
SolidCompression=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
WizardStyle=modern
ShowLanguageDialog=auto
LanguageDetectionMethod=uilanguage
; Calisan program dosyalarini acik tutar: kurulum kapatmayi sorar (Restart Manager), sormadan kapatmaz
CloseApplications=yes
RestartApplications=no

[Languages]
; Ilk dil, Windows dili eslesmezse kullanilir: Turkce olmayan her sistemde Ingilizce
Name: "en"; MessagesFile: "compiler:Default.isl"
Name: "tr"; MessagesFile: "compiler:Languages\Turkish.isl"

[Messages]
; Uzun sozlesme sayfasi yerine bir cumle ve baglanti (8.3.2)
en.WelcomeLabel2=This will install [name/ver] on your computer.%n%nBy installing you accept the terms of use: https://gelkansoft.com/terms.html
tr.WelcomeLabel2=Bilgisayarınıza [name/ver] kurulacak.%n%nKurarak kullanım koşullarını kabul etmiş olursunuz: https://gelkansoft.com/tr/kosullar.html
; Kaldirma lisans sunucusundaki koltugu bosaltmaz (ag gerekir): kullaniciya bir cumleyle (8.3.3)
en.ConfirmUninstall=Remove %1?%n%nIf you are moving to another computer, first choose Help → License… → "Remove from this computer" in the program. Otherwise this computer keeps one of your 3 places until it has been unused for 90 days.
tr.ConfirmUninstall=%1 kaldırılsın mı?%n%nBilgisayar değiştiriyorsanız önce programda Yardım → Lisans… → "Bu bilgisayardan kaldır"ı seçin. Yoksa bu bilgisayar, 90 gün kullanılmayana kadar 3 bilgisayarlık hakkınızdan birini tutar.
; Inno'nun Turkish.isl'i hazir sayfasinda "Sonraki" diyor, dugme "Kur" (CsvDrill buldu, 2026-10-08) (v1.2.1)
tr.ReadyLabel2a=Kuruluma başlamak için Kur düğmesine, ayarları gözden geçirip değiştirmek için Önceki düğmesine tıklayın.
tr.ReadyLabel2b=Kuruluma başlamak için Kur düğmesine tıklayın.

[CustomMessages]
en.MasaustuGorevi=Create a desktop shortcut
tr.MasaustuGorevi=Masaüstü kısayolu oluştur
en.BaslangicGorevi=Start with Windows
tr.BaslangicGorevi=Windows ile başlat
en.DahaYeniKurulu=A newer version of %1 (%2) is already installed. The older version (%3) cannot be installed over it.
tr.DahaYeniKurulu=Bu bilgisayarda %1 programının daha yeni bir sürümü (%2) kurulu. Eski sürüm (%3) onun üzerine kurulamaz.
en.CalisiyorKapat=%1 is running. It will be closed to continue.
tr.CalisiyorKapat=%1 çalışıyor. Devam etmek için kapatılacak.
en.VerileriSil=Do you also want to delete your %1 settings and data (license included)?%n%nIf you choose No, everything is kept for a later reinstall.
tr.VerileriSil=%1 ayarlarınızı ve verilerinizi (lisans dahil) de silmek ister misiniz?%n%nHayır derseniz yeniden kurduğunuzda her şey olduğu gibi kalır.

[Tasks]
; Ikisi de istege bagli ve kapali: kullanici istemedikce Windows'tan bir sey istenmez
Name: "masaustu"; Description: "{cm:MasaustuGorevi}"; Flags: unchecked
#if Baslangic != "yok"
Name: "baslangic"; Description: "{cm:BaslangicGorevi}"; Flags: unchecked
#endif

[Files]
Source: "{#Kaynak}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "{#Lisanslar}"; DestDir: "{app}"; DestName: "THIRD-PARTY-LICENSES.md"; Flags: ignoreversion

[Icons]
Name: "{group}\{#UrunAdi}"; Filename: "{app}\{#UrunExe}"
Name: "{group}\{cm:UninstallProgram,{#UrunAdi}}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#UrunAdi}"; Filename: "{app}\{#UrunExe}"; Tasks: masaustu

#if Baslangic == "run"
  ; Inno parametresinde tirnak iki kez yazilir: deger "<app>\<exe>" [arguman]
  #ifdef BaslangicArg
    #define RunDegeri """""{app}\" + UrunExe + """""" + " " + BaslangicArg
  #else
    #define RunDegeri """""{app}\" + UrunExe + """"""
  #endif
[Registry]
; Programin Ayarlar'daki "Windows ile baslat" anahtariyla ayni ad ve deger: ayar ekrani durumu dogru gosterir.
; Kaldirirken [Code] siler (kullanici sonradan Ayarlar'dan actiysa da), yalniz bu kopyayi baslatiyorsa.
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "{#UrunAdi}"; ValueData: "{#RunDegeri}"; Tasks: baslangic
#endif

#ifdef EtkinlestirmeBagi
[Registry]
; Tek tik etkinlestirme semasi. HKA: yonetici kurulumunda HKLM, kullanici kurulumunda HKCU (Classes).
Root: HKA; Subkey: "Software\Classes\gelkansoft-{#SiteKodu}"; ValueType: string; ValueName: ""; ValueData: "URL:{#UrunAdi}"; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\gelkansoft-{#SiteKodu}"; ValueType: string; ValueName: "URL Protocol"; ValueData: ""
Root: HKA; Subkey: "Software\Classes\gelkansoft-{#SiteKodu}\DefaultIcon"; ValueType: string; ValueName: ""; ValueData: "{app}\{#UrunExe},0"
Root: HKA; Subkey: "Software\Classes\gelkansoft-{#SiteKodu}\shell\open\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#UrunExe}"" ""%1"""
#endif

[Run]
#if Baslangic == "program"
Filename: "{app}\{#UrunExe}"; Parameters: "--baslangici-kur"; Tasks: baslangic; Flags: runhidden waituntilterminated
#endif
; postinstall girdisi kurulumu baslatan kullanici olarak calisir; shellexec: yonetici isteyen exe de acilir
Filename: "{app}\{#UrunExe}"; Description: "{cm:LaunchProgram,{#UrunAdi}}"; Flags: nowait postinstall skipifsilent shellexec

#if Baslangic == "program"
[UninstallRun]
; Dosyalar silinmeden once, gorev kurulumda secilmemis olsa da (kullanici sonradan acmis olabilir)
Filename: "{app}\{#UrunExe}"; Parameters: "--baslangici-kaldir"; Flags: runhidden waituntilterminated; RunOnceId: "BaslangiciKaldir"
#endif

[UninstallDelete]
; Yalniz program klasoru. Veri klasoru yalniz kullanici "Evet" derse silinir ([Code]).
Type: filesandordirs; Name: "{app}"

[Code]
const
  GK_RUN_ANAHTARI = 'Software\Microsoft\Windows\CurrentVersion\Run';

function GkKaldirmaAnahtari(): String;
begin
  // Inno'nun kendi kaydi: AppId sabitleri acilmis hali + _is1 (AppId'deki yazim neyse o)
  Result := 'Software\Microsoft\Windows\CurrentVersion\Uninstall\' + ExpandConstant('{#AppId}') + '_is1';
end;

function GkVeriKlasoru(): String;
begin
  Result := ExpandConstant('{#VeriKoku}\{#VeriAdi}');
end;

function GkCalisiyor(): Boolean;
var
  Kod: Integer;
begin
  // find, tasklist sureci listelediyse 0 ile cikar
  Exec(ExpandConstant('{cmd}'), '/C tasklist /NH /FI "IMAGENAME eq {#UrunExe}" | find /I "{#UrunExe}"',
    '', SW_HIDE, ewWaitUntilTerminated, Kod);
  Result := (Kod = 0);
end;

// Once kibarca, 3 sn sonra zorla; taskkill surec bitmeden doner, bu yuzden 10 sn'ye kadar beklenir
// (yoksa kilitli exe {app} icinde kalir).
procedure GkKapat();
var
  Kod, I: Integer;
begin
  Exec(ExpandConstant('{sys}\taskkill.exe'), '/IM {#UrunExe}', '', SW_HIDE, ewWaitUntilTerminated, Kod);
  I := 0;
  while GkCalisiyor() and (I < 15) do
  begin
    Sleep(200);
    I := I + 1;
  end;
  if GkCalisiyor() then
    Exec(ExpandConstant('{sys}\taskkill.exe'), '/F /IM {#UrunExe}', '', SW_HIDE, ewWaitUntilTerminated, Kod);
  I := 0;
  while GkCalisiyor() and (I < 50) do
  begin
    Sleep(200);
    I := I + 1;
  end;
end;

// 8.3.2: eski surum yenisinin uzerine kurulmaz. HKA: yonetici kurulumunda HKLM, kullanici kurulumunda HKCU.
function GkSurumKontrolu(): Boolean;
var
  Kurulu: String;
  KuruluSurum, BuSurum: Int64;
begin
  Result := True;
  if RegQueryStringValue(HKA, GkKaldirmaAnahtari(), 'DisplayVersion', Kurulu) then
    if StrToVersion(Kurulu, KuruluSurum) and StrToVersion('{#Surum}', BuSurum) then
      if ComparePackedVersion(KuruluSurum, BuSurum) > 0 then
      begin
        SuppressibleMsgBox(FmtMessage(CustomMessage('DahaYeniKurulu'), ['{#UrunAdi}', Kurulu, '{#Surum}']),
          mbError, MB_OK, IDOK);
        Result := False;
      end;
end;

function InitializeSetup(): Boolean;
begin
  Result := GkSurumKontrolu();
end;

// Calisan program kaldirmadan once kapatilir; sessiz kaldirma disinda once sorulur (iptal edilebilir)
function InitializeUninstall(): Boolean;
begin
  Result := True;
  if GkCalisiyor() then
  begin
    if not UninstallSilent() then
      Result := (MsgBox(FmtMessage(CustomMessage('CalisiyorKapat'), ['{#UrunAdi}']), mbInformation, MB_OKCANCEL) = IDOK);
    if Result then
      GkKapat();
  end;
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
#if Baslangic == "run"
var
  Deger: String;
#endif
begin
#if Baslangic == "run"
  // Run degeri yalniz BU kurulu kopyayi baslatiyorsa silinir; kaynak kopyayi ya da baska kopyayi gosteren deger bizim degil
  if CurUninstallStep = usUninstall then
    if RegQueryStringValue(HKCU, GK_RUN_ANAHTARI, '{#UrunAdi}', Deger) then
      if Pos(Uppercase('"' + ExpandConstant('{app}') + '\{#UrunExe}"'), Uppercase(Deger)) = 1 then
        RegDeleteValue(HKCU, GK_RUN_ANAHTARI, '{#UrunAdi}');
#endif
  // 8.3.3: kullanici verisi yalniz acik "Evet" ile; varsayilan Hayir; sessiz kaldirma hic silmez
  if (CurUninstallStep = usPostUninstall) and not UninstallSilent() then
#ifdef KorunacakVeriDosyasi
    // Kurtarma bilgisi duruyorsa veri silinmez ve sorulmaz: "Evet" tek tikla makineyi kurtarmasiz birakirdi
    if not FileExists(GkVeriKlasoru() + '\{#KorunacakVeriDosyasi}') then
#endif
    if DirExists(GkVeriKlasoru()) or RegKeyExists(HKCU, 'Software\Gelkansoft\{#VeriAdi}') then
      if MsgBox(FmtMessage(CustomMessage('VerileriSil'), ['{#UrunAdi}']), mbConfirmation,
                MB_YESNO or MB_DEFBUTTON2) = IDYES then
      begin
        DelTree(GkVeriKlasoru(), True, True, True);
        RegDeleteKeyIncludingSubkeys(HKCU, 'Software\Gelkansoft\{#VeriAdi}');
      end;
end;
