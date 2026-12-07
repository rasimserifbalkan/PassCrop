; PassCrop installer: macros only. All behaviour is in the shared template (gelkansoft.iss, an unchanged copy of
; koruma/kurulum/gelkansoft.iss; see koruma/kurulum/README.md). Surum, Kaynak, Lisanslar, Simge and CiktiAdi come
; from derle.py on the ISCC command line.
;
; Per-user install (proje-baslama-talimatlari.md 8.3.1): the product uses no driver, service or system rule and only
; reads the photos the user opens -> PrivilegesRequired=lowest, %LOCALAPPDATA%\Programs\PassCrop, data in
; %LOCALAPPDATA%\PassCrop. It does not run in the background -> no "start with Windows" (5.14.2).

#define UrunAdi "PassCrop"
#define UrunExe "PassCrop.exe"
; [M] Permanent AppId: made once on 2026-10-12 (proje.md, identity table) and NEVER changed (an update finds the old
; install by it). The leading "{{" is Inno's escape for "{".
#define AppId "{{E9081872-8CFD-45F9-8034-514F0E1FD426}"
#define SiteKodu "passcrop"
#define KurulumTuru "kullanici"
#define Baslangic "yok"
; One-click activation link gelkansoft-passcrop:// (the program handles it: main.py, lisans.baglanti_anahtari)
#define EtkinlestirmeBagi

#include "gelkansoft.iss"
