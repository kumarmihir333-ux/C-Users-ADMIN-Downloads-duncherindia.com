# Duncher India — Ayodhya plots

A responsive landing page and small Python inquiry server inspired by the supplied TanStack page. The server uses only the Python standard library and SQLite.

## Files

- `index.html` — page content and metadata
- `styles.css` — responsive layout, color system, and motion
- `script.js` — mobile navigation, plot selection, enquiry submission, and reveal effects
- `server.py` — serves the site and accepts enquiries at `/api/inquiries`
- `data/inquiries.sqlite3` — created automatically for saved enquiries; ignored by Git
- `assets/ayodhya-night-temple.png` — local illustrative community image
- `assets/ayodhya-temple-motion.svg` — animated temple, dusk sky, drifting clouds, and river reflections
- `media/ram-mandir-motion.mp4` — hero background video

The MP4 background plays across the full page while the content stays layered above it. The animated SVG scene remains as a fallback if the video cannot load.

## Run locally

From this folder, set an admin token and start the server:

```powershell
$env:DUNCHER_ADMIN_TOKEN = "use-a-unique-secret-at-least-32-characters-long"
python server.py
```

Open `http://127.0.0.1:8769`. The enquiry form stores name, phone, selected plot, and consent in the local SQLite database. It does not send email or messages.

To read saved enquiries, send a bearer token to the protected endpoint:

```powershell
$headers = @{ Authorization = "Bearer use-the-same-admin-token" }
Invoke-RestMethod -Headers $headers -Uri "http://127.0.0.1:8769/api/admin/inquiries"
```

The admin endpoint is disabled unless `DUNCHER_ADMIN_TOKEN` is set to a secret of at least 32 characters. Keep this token private. Before deploying, set `HOST=0.0.0.0`, use the platform-provided `PORT`, configure a persistent location with `DUNCHER_DB_PATH`, and terminate TLS at the hosting platform's HTTPS proxy. GitHub Pages cannot run this Python server; deploy the folder to a Python-capable host to receive enquiries online.

Plot sizes, prices, and community features are illustrative placeholders and must be verified.
