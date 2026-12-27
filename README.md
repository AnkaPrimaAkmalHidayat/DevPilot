# DevPilot

[**Unduh DevPilot untuk Windows x64 (.zip)**](https://github.com/AnkaPrimaAkmalHidayat/DevPilot/releases/latest/download/DevPilot-windows-x64.zip)

A local dashboard to start web projects, check their ports, inspect process output and open the running app. Built for Windows x64 with a Python supervisor and a browser interface in Bahasa Indonesia.

## Mulai di Windows

1. Jalankan **DevPilot.exe** di folder yang dapat ditulisi. Dasbor terbuka di [127.0.0.1:4891](http://127.0.0.1:4891/). Biarkan aplikasi berjalan selama dipakai.
2. Pilih **Tambah proyek**, lalu pilih folder proyek atau tempel jalur lengkap dan tekan **Pindai folder**. Centang proyek yang ingin ditambahkan.
3. Pilih **Jalankan** dan tinjau perintahnya. Jika port sedang dipakai, pilih **Ubah port → Cari port kosong → Simpan**. Aplikasi yang sudah berjalan di luar DevPilot tetap dibiarkan.
4. Saat status **Berjalan**, klik **Buka** untuk mengakses server. Periksa terminal jika ada kegagalan. Klik **Hentikan** untuk menghentikan proses dan turunannya.
5. **Keluar DevPilot** mengakhiri semua proses yang dikelola. Menutup tab browser saja membiarkan DevPilot berjalan. Untuk membuka kembali dasbor, jalankan berkas yang sama atau kunjungi alamat lokal tadi.

DevPilot.exe sudah memuat Python untuk dasbornya sendiri. Setiap proyek tetap memerlukan runtime dan dependensinya masing-masing. Jalankan hanya proyek tepercaya. Skrip memiliki hak akses pengguna Windows dan bisa membaca kredensial lingkungan yang diwariskan. Periksa log sebelum membagikannya.

## Features

- Scan a selected directory up to three levels deep. Names and ports are editable. Discovery does not run application scripts.
- Search, filter, pin projects, and switch between light and dark themes. Press `/` to search.
- Inspect the current Git branch and changes, view recent output, and open a project in VS Code if its launcher is available on PATH.
- Check configured loopback ports and suggest a free alternative. An occupied port does not establish which application owns it.
- View system CPU and RAM history, per-process-tree resident memory, and elapsed time. Memory may count shared pages more than once. The terminal shows up to 400 recent lines per project per session.
- Windows process groups use Job Objects when available. Stop terminates the managed process tree. Save pending work before stopping servers.

## Supported projects

| Detected file | Launch strategy |
| --- | --- |
| package.json | Pick dev, start, serve, then preview. Use npm, pnpm, Yarn or Bun based on lockfiles. |
| app.py, main.py, server.py, run.py | Flask CLI when Flask is detected, Uvicorn for FastAPI with an app object, otherwise the Python script |
| manage.py | Django development server |
| artisan | Laravel via PHP |
| index.html | Python HTTP server on loopback |

Python projects prefer a local .venv, venv or env. For a general Node.js or Python project, the app needs to honor PORT. Check startup output if it uses a different port. Framework recognition and dependency checks are heuristic. DevPilot never installs project dependencies. The HTML server serves the selected directory, so use a dedicated public folder. Projects control their own network binding.

## Build from source

Use Python 3.11–3.13. From the project directory on Windows:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python src/devpilot.py
```

To package the executable after closing DevPilot:

```powershell
python -m pip install pyinstaller
.\build.cmd
```

Run `python -m unittest discover -s tests` for local regression tests. Only the dashboard requires psutil. Project runtimes and Git are external tools.

## Storage

The local HTTP service listens on 127.0.0.1. The project registry is saved in `.devpilot/projects.json` beside the executable or in the project root for source runs. Paths are private to that machine. The log buffer is held in RAM. The dashboard uses no cloud account or external frontend assets.

Set `DEVPILOT_HOME` for an alternate state directory, `DEVPILOT_PORT` to change the default port or `DEVPILOT_HEADLESS=1` to skip automatic browser launch. Keep the dashboard local. Do not publish the registry, raw logs, or your project environment files.
