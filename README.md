Panduan instalasi dan cara menjalankan proyek Django ini secara lokal menggunakan virtual environment (`venv`).

## Prasyarat
* [Python](https://www.python.org/downloads/)
* [Git](https://git-scm.com/)


---


## 1. Inisialisasi Pertama Kali (First-Time Setup)

Lakukan langkah ini jika kamu baru pertama kali mengambil proyek

### 1. Clone Repository
```bash
git clone [<url-repository-kamu>](https://github.com/VickyIbr/CSUI-TA_DDP1)
cd <nama-folder-proyek>
python -m venv venv
venv\Scripts\Activate.ps1
```
### 2. Menjalankan project
```bash
python manage.py runserver
```

Buka browser dan akses http://127.0.0.1:8000/


---


## 2. Menjalankan Proyek (Jika Sudah Pernah Clone)

Jika sudah pernah melakukan setup di atas sebelumnya dan ingin melanjutkan pengerjaan di lain waktu:

### 1. Pull Updated Repository
```bash
cd <nama-folder-proyek>
git pull origin main
venv\Scripts\Activate.ps1
pip install -r requirements.txt
python manage.py migrate
```
### 2. Menjalankan project
```bash
python manage.py runserver
```

Buka browser dan akses http://127.0.0.1:8000/


---


## 3. Menghentikan Server & Keluar dari Virtual Environment
```bash
deactivate
```

---
### Catatan untuk Developer
1. Selalu menggunakan venv untuk menjalankan project
2. Selalu membuat branch baru untuk perubahan serta melakukan PR ke Github
3. Selalu pull branch saat ingin melakukan perubahan kode
