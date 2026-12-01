# VastuVidya

VastuVidya is a water heritage atlas for the Indian subcontinent and a relational database project. The atlas brings together historic stepwells, tanks, reservoirs, canals, drainage systems, and town plans, with source citations for individual sites and structures. The current seed has **700 catalogue records across 19 relations**, including **36 sites, 57 water structures, and 77 source publications**. Accounts, sessions, and audit events are stored separately.

## Explore the atlas

- **Explore atlas** searches and browses the structure catalogue. Filter by structure type, place, period, material, or water source, and sort by relevance, date, or name.
- **Heritage sites** shows site profiles, linked structures, town plans, and historical evidence where available. Structure pages include engineering features, materials, water sources, inscriptions, and cited observations.
- **Restoration timeline** follows successive interventions using PostgreSQL recursive queries. The database guards against cycles in restoration links.
- **Data insights** groups structures by type, region, or period and offers a catalogue CSV download.
- **Editor workspace** lets editors and administrators add or edit structures, add sites and publications, attach evidence, and view the review queue. Administrators can change evidence status, delete structures, and view the audit log.

**Smart search** ranks catalogue text locally using TF-IDF, truncated SVD, and a vocabulary that normalizes terms such as *baoli*, *vav*, and *stepwell*. **Keyword** mode ranks by token overlap. The fixed 16-question evaluation returned the following results on the local catalogue.

| Mode | Hit@5 | Hit@1 | MRR@5 |
| --- | ---: | ---: | ---: |
| Smart search | 16/16 | 14/16 | 0.922 |
| Keyword | 15/16 | 13/16 | 0.856 |

## Run locally on Windows

The bundled launcher uses **Windows x64**, **PowerShell 7**, **Python 3.12 or later**, and **Node.js 22 or later** with npm. The first run downloads the application dependencies and embedded PostgreSQL 17.

Double-click [Start VastuVidya.bat](Start%20VastuVidya.bat) to launch the atlas and open it in your browser. Keep the launcher window open while using the atlas. To start from a terminal at the project root, run:

```powershell
pwsh -File scripts/start.ps1
```

| Service | Local address |
| --- | --- |
| Atlas | http://127.0.0.1:5173 |
| FastAPI and interactive API docs | http://127.0.0.1:8000/docs |
| API health through the frontend proxy | http://127.0.0.1:5173/api/health |
| Project-local PostgreSQL | 127.0.0.1:55432 |

The launcher creates the Python environment in `.venv/` and initializes and seeds the local database on first use. Open **Editor workspace** and sign in as `admin` or `editor` using the generated passwords in `.local/demo-credentials.json`. The database, API logs, and credentials live under `.local/`. Use `pwsh -File scripts/start.ps1 -ApiOnly` to start the database and API without Vite.

## Use an existing PostgreSQL server

Create an empty database and set `DATABASE_URL` to its connection string in your shell. For editor access, set `VASTU_ADMIN_PASSWORD` and/or `VASTU_EDITOR_PASSWORD` before the first load. Each password needs at least 12 characters, and the seed creates only the accounts with a supplied password.

```powershell
python -m venv .venv
./.venv/Scripts/python.exe -m pip install -r backend/requirements.txt
npm.cmd ci
./.venv/Scripts/python.exe -m backend.seed --load
./.venv/Scripts/python.exe -m uvicorn backend.app:app --host 127.0.0.1 --port 8000
```

Run `npm.cmd run dev -- --strictPort` in a second terminal at the project root. Vite proxies `/api` requests to FastAPI on port 8000. For a different frontend origin, set `VASTU_WEB_ORIGIN` in the API process to the exact browser origin. Set `VASTU_SECURE_COOKIE=1` when serving the application over HTTPS. The bundled database uses trust authentication on loopback for local development.

## Data, provenance, and updates

- [Original database workbook](VastuVidya_Database.xlsx) is the starting point for the importer. The text files in [data/](data/) contain source registers, site profiles, research additions, and evidence transcriptions.
- [Catalogue seed](data/seed.json) is a reproducible snapshot. The [corrected workbook](data/VastuVidya_Catalogue_Corrected.xlsx) accompanies the current snapshot. The [first catalogue export](data/VastuVidya_Catalogue.xlsx) and [site research export](data/VastuVidya_Catalogue_Researched.xlsx) preserve earlier versions. The [cleanup journal](data/CLEANUP.md) records each round of changes.
- The current seed applies [source corrections](backend/catalogue_corrections.py) that distinguish Hampi’s Royal Enclosure stepped tank from the Vitthala Temple pushkarani, revise Hauz Khas and Bhandarej dating, and expand the evidence for Bhojtal, Dholavira, and Rakhigarhi. Related observations from the same publication are combined where appropriate.
- The interface distinguishes dated or uncertain claims, cited observations, imported inscriptions, and thematic references. Generated artwork is labeled as illustration. Historical claims are sourced in the catalogue. [Illustration credits](frontend/public/images/ASSET-CREDITS.md)

Run these commands from the project root with Python dependencies installed.

| Command | Purpose |
| --- | --- |
| `./.venv/Scripts/python.exe -m backend.seed` | Rebuilds the dataset in memory and prints table counts and cleanup details. |
| `./.venv/Scripts/python.exe -m backend.seed --export-json` | Regenerates `data/seed.json` from the workbook and research inputs. |
| `./.venv/Scripts/python.exe -m backend.seed --load` | Creates the schema and loads the latest seed into an empty database. |
| `./.venv/Scripts/python.exe -m backend.seed --apply-research` | Applies the research additions and source corrections to a compatible older database. |
| `./.venv/Scripts/python.exe -m backend.seed --apply-corrections` | Applies the source corrections to a database that already has the site research update. |

An existing local database is reused at startup. The update commands check catalogue records before applying changes and may require reconciliation if source records have been edited. Take a database backup before updating an existing catalogue.

The optional [workbook export script](scripts/export-workbook.mjs) uses `data/seed.json` and requires `@oai/artifact-tool` separately from the app’s npm dependencies. If that package is installed outside this project, point `VASTU_ARTIFACT_NODE_MODULES` to the directory containing the package installation’s `node_modules`. Generate a workbook with `node scripts/export-workbook.mjs --output data/VastuVidya_Catalogue_Corrected.xlsx`. Add `--preview` to write sheet previews under `.local/workbook-previews/`.

## Architecture and repository layout

| Path | Contents |
| --- | --- |
| [frontend/](frontend/) | React 19 and TypeScript atlas and editor UI, built with Vite. |
| [backend/app.py](backend/app.py) | FastAPI public catalogue and authenticated editor endpoints. |
| [backend/schema.sql](backend/schema.sql) | PostgreSQL catalogue and operational tables, relational constraints, indexes, catalogue view, and audit and restoration triggers. |
| [backend/search.py](backend/search.py) | Keyword and scikit-learn search ranking. |
| [backend/seed.py](backend/seed.py) | Source workbook import, catalogue cleanup, seed export, database initialization, and update entry point. |
| [scripts/](scripts/) | Windows launchers, database setup, verification, and workbook export. |
| [VastuVidya_ER_Diagram.pdf](VastuVidya_ER_Diagram.pdf) | Project entity-relationship diagram. |
| [Project synopsis](VastuVidya_Synopsis.docx), [two-page synopsis](VastuVidya_Synopsis_2pages.docx) | Academic project documentation. |

The public API exposes health, filter metadata, structures, sites, restoration chains, insights, and CSV export under `/api`. Editor operations use `/api/session` for cookie-based sign-in and `/api/editor/*` for writes, review, and audit. See the running API’s [OpenAPI docs](http://127.0.0.1:8000/docs) for endpoint parameters and request schemas.

## Build and verify

```powershell
npm.cmd run build
```

The build runs TypeScript checks and outputs static frontend files to `frontend/dist/`. A static host needs to route `/api` to the FastAPI service.

With the Windows demo running, use a second terminal at the project root:

```powershell
$env:PYTHONIOENCODING = 'utf-8'
./.venv/Scripts/python.exe -m scripts.smoke_test
./.venv/Scripts/python.exe -m scripts.evaluate_search
```

The smoke test checks the PostgreSQL connection, Vite proxy, filters, detail pages, restoration chains, CSV, role permissions, editor forms, citations, and the audit log. It uses the generated local credentials, creates and removes temporary catalogue records, and leaves audit entries. The search evaluation compares both modes on a fixed set of catalogue questions.
