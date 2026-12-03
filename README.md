# CampuMatch | Kolaborasi Lintas Fakultas

Platform pencarian partner dan pembentukan tim lintas 18 fakultas untuk kompetisi, riset/PKM, startup, dan proyek sosial berbasis kecocokan keahlian, ketersediaan jam mingguan, dan evaluasi rekan tim.

**Arsitektur & Tech Stack:**
- **Backend:** Django 6.1.3 (Monolith modular: `core`, `accounts`, `talents`, `projects`, `execution`, `portfolio`)
- **Styling:** Tailwind CSS v4 via `django-tailwind-cli` (standalone binary, tanpa Node.js/npm)
- **Interaktivitas:** HTMX 2.0.4 & Alpine.js 3.14.9
- **Keamanan Portofolio:** `nh3` HTML5/CSS sanitization + strict `<iframe sandbox="" srcdoc="...">` isolation

---

## Prasyarat
* [Python](https://www.python.org/downloads/) 3.12+
* [Git](https://git-scm.com/)

---

## 1. Inisialisasi Pertama Kali (First-Time Setup)

Lakukan langkah ini jika kamu baru pertama kali mengambil proyek.

### 1. Clone Repository & Aktifkan Virtual Environment
```bash
git clone https://github.com/VickyIbr/CSUI-TA_DDP1.git
cd CSUI-TA_DDP1
python -m venv venv
```

Aktifkan virtual environment:
- **Windows (PowerShell):**
  ```powershell
  venv\Scripts\Activate.ps1
  ```
- **macOS / Linux:**
  ```bash
  source venv/bin/activate
  ```

### 2. Install Dependency & Siapkan `.env`
```bash
pip install -r requirements.txt
```

Salin template environment variable menjadi `.env` (sesuaikan bila diperlukan):
- **Windows (PowerShell):**
  ```powershell
  Copy-Item .env.example .env
  ```
- **macOS / Linux:**
  ```bash
  cp .env.example .env
  ```

### 3. Migrasi Database, Seed Keahlian & Menjalankan Project
```bash
python manage.py migrate
python manage.py seed_skills
python manage.py tailwind runserver
```

> Perintah `tailwind runserver` menjalankan server Django sekaligus Tailwind CSS watcher secara otomatis (mengunduh binary standalone Tailwind CLI saat pertama kali dijalankan). Untuk build CSS satu kali tanpa watcher, jalankan `python manage.py tailwind build`.

Buka browser dan akses `http://127.0.0.1:8000/`.

---

## 2. Menjalankan Proyek (Jika Sudah Pernah Clone)

### 1. Pull Updated Repository & Sync Dependency
```powershell
git pull origin main
venv\Scripts\Activate.ps1
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_skills
```
*(Untuk macOS/Linux gunakan `source venv/bin/activate`.)*

### 2. Menjalankan Project
```bash
python manage.py tailwind runserver
```

Buka browser dan akses `http://127.0.0.1:8000/`.

---

## 3. Menjalankan Test & Menghentikan Server

Menjalankan automated tests:
```bash
python manage.py test
```

Menghentikan server dengan `Ctrl+C`, lalu keluar dari virtual environment:
```bash
deactivate
```

---

## Struktur Folder Proyek
```text
├── config/       # Konfigurasi proyek Django (settings, urls, wsgi/asgi)
├── apps/         # Aplikasi modular (core, accounts, talents, projects, execution, portfolio)
├── templates/    # HTML templates terpusat (base.html, partials/, accounts/, core/, talents/, projects/, execution/, portfolio/)
├── tailwind/     # Source CSS Tailwind (tailwind/input.css)
└── static/       # Static assets & hasil compile CSS (static/css/tailwind.css)
```

---

### Catatan untuk Developer
1. Selalu menggunakan `venv` untuk menjalankan project.
2. Selalu membuat branch baru untuk perubahan serta melakukan PR ke GitHub.
3. Selalu pull branch saat ingin melakukan perubahan kode.
