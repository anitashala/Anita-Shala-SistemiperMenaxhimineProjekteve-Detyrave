# Sistem për Menaxhimin e Projekteve dhe Detyrave

Aplikacion web për menaxhimin e projekteve dhe detyrave të ekipeve të vogla: regjistrim dhe kyçje, projekte me anëtarë, detyra me status, prioritet dhe përgjegjës, komente dhe dashboard.

Praktikë Profesionale – Semestri V, viti akademik 2026/2027 · Programi: Dizajn Softueri · Studentja: Anita Shala · Profesori: Prof. Ass. Dr. Endrit Fetahi

## Versioni online

- Aplikacioni: https://taskmanager-frontend-bw9a.onrender.com
- API (Swagger): https://taskmanager-l5ms.onrender.com/docs
- Llogari për demonstrim: `ana@test.com`, fjalëkalimi `Test1234!`
- Shënim: shërbimi falas në Render fiket kur nuk përdoret, ndaj hapja e parë mund të zgjasë rreth një minutë.

## Teknologjitë

Backend: Python, FastAPI, JWT dhe bcrypt. Databaza: MySQL (TiDB Cloud në versionin online). Frontend: HTML, CSS dhe JavaScript pa framework. Hosting: Render.

## Ku ndodhet kodi

Kodi i projektit ndodhet te dosja `project-task-manager/project-task-manager/`:

- `backend/` – API, shërbimet, skema e databazës dhe testet (`tests/api_tests.py`, 33 teste)
- `frontend/` – faqet, stilet dhe JavaScript
- `README.md` – udhëzimet e plota për ekzekutim lokal: [hap udhëzimet](project-task-manager/project-task-manager/README.md)

## Raportet teknike

Raportet 1 deri në 4 janë në këtë dosje si skedarë Word. Raporti 4 përmban testimin, sigurinë, deployment-in dhe plan demonstrimi.