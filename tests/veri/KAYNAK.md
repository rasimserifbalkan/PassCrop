# Test görüntüleri — kaynak ve lisans

Bu klasördeki yüzler **sentetiktir** (gerçek kişi değil). Depoya gerçek kişi fotoğrafı girmez. Dosyalar yalnız testte
kullanılır; ürün paketine girmez (Faz 5 paket denetimi `tests/` klasörünün dist'te olmadığını denetler).

- **Küme:** Synthetic Faces High Quality (SFHQ), Part 3 (StyleGAN2 örneklerinden üretilmiş 1024×1024 yüzler).
- **Kaynak:** https://github.com/SelfishGene/SFHQ-dataset (indirme: Hugging Face `bitmind/SyntheticFacesHQ` aynası).
- **Lisans:** MIT — depo `LICENSE` dosyası: "MIT License, Copyright (c) 2022 David Beniaguev" (kontrol 2026-10-12).
- **Değişiklik:** 512×512'ye küçültüldü (`cv2.INTER_AREA`), JPEG kalite 90 ile yeniden kodlandı.

| Dosya | Özgün dosya | Boyut | Bayt | SHA256 |
|---|---|---|---|---|
| `sentetik_1.jpg` | `SFHQ_pt3_00000010.jpg` | 512x512 | 45563 | `da6d40016ffe9d1204cc2dd96fab2ff23a937dbc1121e761040fc65cbca0a8a5` |
| `sentetik_2.jpg` | `SFHQ_pt3_00000088.jpg` | 512x512 | 51945 | `255eedf26709fffeeec59ee5368b134569477d69df2a48a99cbd14ad16c84fcc` |
| `sentetik_3.jpg` | `SFHQ_pt3_00000236.jpg` | 512x512 | 51377 | `b1e78a9e8a4264f46d8c7621fa0252e68c3ed10ab308533f9a7a2d7d3b292a35` |
