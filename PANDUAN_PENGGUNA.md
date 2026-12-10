# Panduan Pengguna (User Guide) - Autosender WAPP

**Autosender WAPP** adalah aplikasi otomasi penjadwalan dan pengiriman sandi cuaca (**METAR**, **SPECI**, **SYNOP**, **TAFOR**, dan **WXREV**) untuk Stasiun Meteorologi Pattimura Ambon. Aplikasi ini menggunakan antarmuka grafis `customtkinter` yang terintegrasi dengan bot otomatis **Camoufox (berbasis Playwright)** untuk mengirim data ke CMSS/BMKGSoft.

---

## 1. Persiapan dan Login Pertama (Kredensial)

Sebelum menjadwalkan sandi, atur terlebih dahulu akun BMKGSoft Anda:
1. Buka menu **Kredensial** dari **Sidebar** (ikon menu `≡` di kiri atas) atau klik ikon pengaturan di pojok kanan atas.
2. Masukkan **Username** dan **Password** BMKGSoft Anda.
3. Klik **Test Koneksi** untuk memverifikasi login ke server. Jika verifikasi gagal, kredensial lama yang sudah tersimpan tidak akan tertimpa.
4. Klik **Simpan Credentials** untuk menyimpan kredensial secara aman di **Windows Credential Manager** (`keyring`, tidak disimpan plaintext di folder proyek).

> [!NOTE]
> Jika server menampilkan halaman verifikasi manusia (Cloudflare) saat mode *headless* aktif (`HEADLESS_MODE = True` di `config.py`), bot akan berhenti dan melaporkan error agar tidak melakukan *bypass* otomatis. Ubah sementara `HEADLESS_MODE = False` di `config.py`, jalankan **Test Koneksi**, selesaikan verifikasi secara manual di jendela Camoufox hingga sesi tersimpan di `%LOCALAPPDATA%\AutosenderWAPP\camoufox_profile`, lalu kembalikan ke `True`.

---

## 2. Antarmuka Utama (Dashboard)

- **Header (Atas):** Menampilkan jam **WIT** & **UTC**, status sinkronisasi waktu (**NTP SYNCED / NTP ERROR**), tombol pintas **Kredensial**, dan tombol **Bantuan** (Panduan Penggunaan).
- **Sidebar (Kiri):** Panel navigasi samping untuk membuka **Kredensial**, **Settings**, dan **Support**.
- **Input Data (Kiri Tengah):** Kolom input sandi cuaca dengan pratinjau otomatis tipe sandi dan target waktu UTC.
- **Dashboard Cards (Kanan Atas):** Statistik ringkas **Sedang Antre**, **Berhasil**, dan **Gagal** berdasarkan tanggal yang dipilih.
- **Daftar Pengiriman (Kanan Tengah):** Tabel tab **SEDANG ANTRE** dan **RIWAYAT PENGIRIMAN**.

---

## 3. Cara Mengirim Sandi

1. Tempel (*paste*) teks sandi cuaca (lengkap dengan WMO header dan diakhiri tanda `=`) pada kotak teks di panel **Input Data**.
2. Sistem otomatis mendeteksi **Tipe Sandi** (`METAR`, `SPECI`, `SYNOP`, `TAFOR`, atau `WXREV`), kode stasiun, dan **Target UTC**.
3. Klik **Proses & Jadwalkan** untuk memasukkan sandi ke tab **SEDANG ANTRE**.
4. Beberapa tipe sandi berbeda dengan `target_utc` yang sama (misalnya `METAR`, `SPECI`, `SYNOP`, dan `TAFOR` di jam yang sama) dapat dijadwalkan bersamaan dan akan dikirim **berurutan** oleh sistem.
5. Ketika `target_utc` mendekat (`PRE_SEND_LEAD_SEC = 10` detik) dan status NTP aman (`SYNCED`), bot **Camoufox** berjalan otomatis di latar belakang (`HEADLESS_MODE = True`).

> [!IMPORTANT]
> **Mode Dry-Run:** Saat ini bot menempelkan dan memverifikasi kesesuaian teks sandi pada `textarea#textarea-sandi` tanpa menekan tombol **Send** akhir.

---

## 4. Memantau Status & Riwayat

### A. Tab "SEDANG ANTRE"
- Menampilkan seluruh sandi yang berstatus `Antri` beserta hitung mundur (*countdown*) menuju waktu kirim.
- Tekan tombol **( ✕ )** pada kolom **AKSI** untuk membatalkan pengiriman sebelum waktu eksekusi tiba.

### B. Tab "RIWAYAT PENGIRIMAN"
- Menampilkan sandi yang sudah selesai (`Berhasil`, `Gagal`, atau `Dibatalkan`) dengan **paginasi 50 data per halaman** (terbaru di atas). Gunakan tombol **`◀`** dan **`▶`** di bagian bawah untuk berpindah halaman.
- **Filter Tanggal:** Pilih tanggal tertentu, **Hari Ini**, atau **Semua** untuk menelusuri riwayat transmisi.
- Tombol **( 👁 )**: Melihat detail teks sandi, waktu kirim, dan pesan error.
- Tombol **( ↻ )**: Mengulang pengiriman sandi yang berstatus `Gagal` atau `Dibatalkan`.

---

## 5. Keamanan dan Manajemen Memori

- **Akurasi Waktu (NTP Sync):** Pengiriman hanya dijalankan saat jam aplikasi tersinkron dengan server NTP (`ntp.bmkg.go.id` / `pool.ntp.org`).
- **Auto-Retry Cerdas:** Jika terjadi *timeout* atau gangguan koneksi sementara, bot melakukan *retry* otomatis dengan jeda eksponensial (maksimal `CMSS_MAX_RETRIES = 3`).
- **Pembersihan Clipboard & Memori:** Clipboard Windows otomatis dikosongkan setelah teks sandi ditempel dan diverifikasi, dan seluruh proses browser Camoufox ditutup otomatis begitu tiap pengiriman selesai sehingga pemakaian RAM kembali ke kondisi *idle* (~100 MB).
- **Rotasi Log:** Log aktivitas dicatat di `logs/autosender.log` dengan rotasi ukuran otomatis (`LOG_MAX_BYTES = 5 MB`, maksimal 3 file cadangan).
