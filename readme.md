# Data Scraper Formasi SSCASN

Skrip ini mengekspor data formasi dari API publik SSCASN BKN ke CSV. Endpoint
SSCASN menggunakan versi tahun seleksi, sehingga tahun dapat diganti tanpa
mengubah kode.

## Persyaratan

- Python 3.9 atau lebih baru
- Paket `requests`

Instalasi:

```bash
python -m pip install requests
```

## Penggunaan

Contoh untuk seleksi CPNS 2026:

```bash
python main.py --year 2026 --education-code 5191063
```

Jika ingin mengambil beberapa kode pendidikan, ulangi argumennya:

```bash
python main.py --year 2026 \
  --education-code 5191063 \
  --education-code 5101017 \
  --output formasi-cpns-2026.csv
```

Argumen utama:

- `--year`: tahun endpoint SSCASN; default tahun berjalan.
- `--education-code`: kode pendidikan; dapat diulang. Default dipertahankan
  dari versi lama (`5191063`).
- `--procurement-code`: kode jenis pengadaan; default `2` (CPNS).
- `--api-host`: host API, default `https://api-sscasn.bkn.go.id`.
- `--output`: nama file CSV keluaran.

Semua opsi tersebut juga dapat diatur melalui environment variable
`SSCASN_YEAR`, `SSCASN_EDUCATION_CODES` (dipisahkan koma),
`SSCASN_PROCUREMENT_CODE`, dan `SSCASN_API_HOST`.

## Perubahan dari versi 2024

- Tidak lagi mengunci endpoint ke tahun 2024.
- Pagination berhenti berdasarkan jumlah data aktual dan metadata total.
- Ditambahkan timeout, retry backoff, validasi respons, dan pesan error.
- Beberapa kode pendidikan dapat diproses dalam satu eksekusi.
- Data duplikat disaring berdasarkan ID formasi.
- CSV memakai `utf-8-sig` dan `newline="") agar aman dibuka di Excel.
- Nama file dapat ditentukan sendiri dan kolom ID/tahun/jenis pengadaan ikut
  disimpan.

API SSCASN dapat berubah atau membatasi akses sewaktu-waktu. Gunakan data
secara wajar dan patuhi ketentuan penggunaan portal BKN.
