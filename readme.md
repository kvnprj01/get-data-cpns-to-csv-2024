# Data Scraper Formasi SSCASN

Skrip ini mengekspor formasi dari API terbaru SSCASN BKN ke CSV. API saat ini
mengambil daftar event dari `/portal/api/event`, kemudian mengambil data
formasi event dari `/portal/api/spf/{event_id}`.

## Persyaratan

- Python 3.9 atau lebih baru
- Paket `requests`

```bash
python -m pip install requests
```

## Penggunaan

Ambil formasi CPNS dari event nasional pada tahun berjalan:

```bash
python main.py --year 2026 --output formasi-cpns-2026.csv
```

Secara default, hanya `jenis_pengadaan=CPNS` yang ditulis. Untuk melihat
event yang tersedia:

```bash
python main.py --list-events
```

Pilih event tertentu:

```bash
python main.py \
  --event-id 01a1f6d0-b9de-7098-8ffc-ea929f5ad285 \
  --output formasi-cpns-2026.csv
```

Filter berdasarkan pendidikan atau lokasi:

```bash
python main.py \
  --year 2026 \
  --pendidikan "S-1 TEKNIK INFORMATIKA" \
  --lokasi "Jawa Barat" \
  --output formasi-ti-jabar-2026.csv
```

Opsi utama:

- `--year`: tahun event yang dicari.
- `--event-id`: ID event tertentu.
- `--event-name`: nama event secara persis.
- `--jenis-pengadaan`: default `CPNS`; gunakan string kosong untuk semua.
- `--pendidikan`: filter nama pendidikan; dapat diulang.
- `--lokasi`: filter teks pada lokasi formasi.
- `--api-host`: default `https://api-rekrutmen.bkn.go.id/portal/api`.
- `--output`: nama file CSV.

Environment variable yang didukung:

- `SSCASN_YEAR`
- `SSCASN_API_HOST`
- `SSCASN_JENIS_PENGADAAN`

## Format keluaran

CSV memakai encoding `utf-8-sig` agar mudah dibuka di Excel dan berisi:

- event dan tahun seleksi;
- ID formasi dan ID rekrutmen;
- instansi, jenis formasi, jabatan, dan kode jabatan;
- pendidikan dan lokasi formasi;
- jumlah kebutuhan, batas usia, serta rentang penghasilan;
- tautan detail formasi.

API mengembalikan data dalam satu respons besar, sehingga kebutuhan memori
bergantung pada jumlah formasi dalam event. Gunakan filter setelah mengambil
event bila ingin keluaran yang lebih kecil.

API SSCASN dapat berubah atau membatasi akses sewaktu-waktu. Gunakan data
secara wajar dan patuhi ketentuan penggunaan portal BKN.
