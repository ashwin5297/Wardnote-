# Wardnote · Samarkan identitas dalam catatan klinis di laptop

[Wardnote](../../README.md) · [English](en.md) · [中文（简体）](zh.md) · [हिन्दी](hi.md) · [Español](es.md) · [العربية](ar.md) · [Français](fr.md) · [বাংলা](bn.md) · [Português](pt.md) · [Bahasa Indonesia](id.md) · [اردو](ur.md)

Profesi langka dan rute menuju desa dapat mengungkap identitas seseorang meskipun nama dan nomor rekam medis sudah disamarkan. Coba hapus keterangan jembatan dalam contoh fiktif ini sambil mempertahankan dosis dan jadwal kontrol.

![Perbandingan catatan fiktif dengan teks usulan yang menyoroti jembatan di desa terpencil](../images/review-id.png)

## Jalankan mode rumah sakit

[Unduh ZIP](https://github.com/ashwin5297/Wardnote-/archive/refs/heads/main.zip) dan ekstrak berkasnya. Pasang Python 3.10 atau versi lebih baru. Buka terminal di folder yang berisi `app.py` dan jalankan perintah sesuai sistem Anda.

**Windows PowerShell**

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe check_offline.py
.\.venv\Scripts\python.exe app.py ui --hospital-mode
```

**macOS / Linux**

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python check_offline.py
.venv/bin/python app.py ui --hospital-mode
```

Buka [127.0.0.1:8765](http://127.0.0.1:8765) dan pilih **Bahasa Indonesia** pada **Final review language**. Sebagian menu masih dalam bahasa Inggris. Catatan klinis tidak diterjemahkan. Untuk gambar, pasang paket lokal Tesseract `ind` dan cocokkan hasilnya dengan gambar asli.

## Coba dengan catatan fiktif

Pilih **Import documents → Paste text**, tempel catatan berikut lalu klik **Extract text**.

```text
Nama pasien: Contoh Fiktif
Nomor rekam medis: EX-ID-91
Alamat: Jalan Rekaan
Telepon: 0000000000
Tanggal lahir: 04/07/1931
Usia: 94
Pekerjaan: pembuat jam | Dosis: metformin 500 mg
Rute: jembatan di desa terpencil
Rencana: Tidak ada muntah. Kontrol dalam 48 jam.
```

1. Tinjau usia dan pekerjaan secara terpisah. Samarkan keduanya dengan memilih **Tinjau temuan → Samarkan data pribadi → Terapkan keputusan**.
2. Klik **Bandingkan dan setujui**. Pilih frasa **jembatan di desa terpencil** dalam teks usulan, lalu klik **Samarkan → Terapkan perubahan**. Rute diganti dengan `<PRIVATE>`. Teks asli tetap utuh.
3. Pastikan metformin 500 mg, keterangan tidak ada muntah dan kontrol dalam 48 jam tetap ada. Bandingkan kembali setelah setiap perubahan. Hanya peninjau berwenang yang boleh menyelesaikan empat pemeriksaan dan memilih **Setujui catatan**. Jika ragu, lewati catatan tersebut.

Untuk riset obat, ekspor kutipan yang sudah diperiksa sebagai CSV atau JSON. Untuk melatih MedGemma, tinjau seluruh percakapan sebelum menggunakan JSONL.

## Lindungi informasi pasien

Mode rumah sakit menonaktifkan AI eksternal dan penyalinan di aplikasi. Simpan unduhan di folder terenkripsi tanpa sinkronisasi awan. Menghapus sesi tidak menghapus unduhan. Uji formulir rumah sakit dengan data fiktif. Jangan mengunggah data pasien ke GitHub.

[README](../../README.md) · [User guide (English)](../user-guide.md) · [JSONL](../../examples/synthetic-languages.jsonl)
