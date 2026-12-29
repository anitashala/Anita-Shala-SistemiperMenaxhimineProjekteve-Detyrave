"""Teste të automatizuara për API-n (pa instalim shtesë, vetëm Python).

Ekzekutimi (backend-i duhet të jetë i ndezur):
    python tests/api_tests.py

Skripti regjistron përdorues të rinj me email unik në çdo ekzekutim, kështu që
nuk varet nga seed.py. Rezultatet shfaqen në ekran dhe ruhen në tests/test_results.txt.
"""
import json
import os
import sys
import urllib.error
import urllib.request
import uuid
from datetime import datetime

BASE = sys.argv[1].rstrip("/") if len(sys.argv) > 1 else "http://localhost:8000/api"
PASSWORD = "Test1234!"
RUN_ID = uuid.uuid4().hex[:8]
RESULTS = []


def call(method, path, body=None, token=None):
    """Dërgon një kërkesë HTTP dhe kthen (kodi_status, përgjigja_JSON)."""
    data = json.dumps(body).encode("utf-8") if body is not None else None
    request = urllib.request.Request(BASE + path, data=data, method=method)
    request.add_header("Content-Type", "application/json")
    if token:
        request.add_header("Authorization", "Bearer " + token)
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            raw = response.read().decode("utf-8")
            return response.status, (json.loads(raw) if raw else None)
    except urllib.error.HTTPError as error:
        raw = error.read().decode("utf-8")
        try:
            return error.code, json.loads(raw)
        except ValueError:
            return error.code, None
    except urllib.error.URLError as error:
        print(f"Nuk u lidh me serverin ({BASE}): {error.reason}")
        print("Kontrollo që backend-i është i ndezur (uvicorn app.main:app --reload).")
        sys.exit(1)


def data_of(response):
    return response[1] if isinstance(response[1], dict) else {}


def is_error(response, status, error=None):
    """Kontrollon kodin HTTP dhe, nëse jepet, kodin e gabimit në format-in tonë."""
    if response[0] != status:
        return False
    return error is None or data_of(response).get("error") == error


def check(test_id, scenario, expected, condition, detail=""):
    status = "PASS" if condition else "FAIL"
    RESULTS.append((test_id, scenario, expected, status))
    line = f"{test_id}  {status}  {scenario}"
    if not condition and detail:
        line += f"   -> {detail}"
    print(line)


def finish():
    passed = sum(1 for r in RESULTS if r[3] == "PASS")
    total = len(RESULTS)
    print(f"\nRezultati: {passed}/{total} PASS")

    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "test_results.txt")
    with open(path, "w", encoding="utf-8") as file:
        file.write(f"Ekzekutimi: {datetime.now():%Y-%m-%d %H:%M}\n")
        file.write(f"API: {BASE}\n\n")
        file.write("ID   | Statusi | Skenari | Rezultati i pritur\n")
        for test_id, scenario, expected, status in RESULTS:
            file.write(f"{test_id} | {status} | {scenario} | {expected}\n")
        file.write(f"\nRezultati: {passed}/{total} PASS\n")
    print(f"U ruajt te {path}")
    sys.exit(0 if passed == total else 1)


def email(role):
    return f"autotest_{RUN_ID}_{role}@test.com"


def register(role):
    return call(
        "POST",
        "/auth/register",
        {"full_name": f"Auto {role}", "email": email(role), "password": PASSWORD},
    )


def login(role, password=PASSWORD):
    return call("POST", "/auth/login", {"email": email(role), "password": password})


print(f"API: {BASE}   (ekzekutimi {RUN_ID})\n")

# ---------------------------------------------------------------- Autentikimi
r = register("owner")
owner_id = data_of(r).get("id")
check("T01", "Regjistrim me të dhëna të vlefshme", "201 dhe përdoruesi krijohet",
      r[0] == 201 and data_of(r).get("email") == email("owner"), f"status {r[0]}")

r = register("owner")
check("T02", "Regjistrim me email të dyfishtë", "409 EMAIL_ALREADY_EXISTS",
      is_error(r, 409, "EMAIL_ALREADY_EXISTS"), f"status {r[0]}")

r = call("POST", "/auth/register",
         {"full_name": "Short", "email": email("short"), "password": "123"})
check("T03", "Regjistrim me fjalëkalim shumë të shkurtër", "400 VALIDATION_ERROR",
      is_error(r, 400, "VALIDATION_ERROR"), f"status {r[0]}")

member_id = data_of(register("member")).get("id")
outsider_id = data_of(register("outsider")).get("id")

r = login("owner")
owner_token = data_of(r).get("access_token")
check("T04", "Login me kredenciale të sakta", "200 dhe kthehet token",
      r[0] == 200 and bool(owner_token), f"status {r[0]}")
member_token = data_of(login("member")).get("access_token")
outsider_token = data_of(login("outsider")).get("access_token")

if not (owner_token and member_token and outsider_token and owner_id and member_id and outsider_id):
    print("\nPërgatitja e përdoruesve dështoi; testet e tjera nuk mund të vazhdojnë.")
    finish()

wrong = login("owner", "fjalekalim-i-gabuar")
check("T05", "Login me fjalëkalim të gabuar", "401 INVALID_CREDENTIALS, pa token",
      is_error(wrong, 401, "INVALID_CREDENTIALS") and "access_token" not in data_of(wrong),
      f"status {wrong[0]}")

unknown = call("POST", "/auth/login",
               {"email": f"nuk_ekziston_{RUN_ID}@test.com", "password": PASSWORD})
check("T06", "Login me email që nuk ekziston", "401 me të njëjtin mesazh si T05",
      is_error(unknown, 401, "INVALID_CREDENTIALS")
      and data_of(unknown).get("message") == data_of(wrong).get("message"),
      f"status {unknown[0]}")

r = call("POST", "/auth/login", {"email": "' OR '1'='1", "password": "x"})
check("T07", "SQL injection te email-i i login-it", "401, pa hyrje",
      r[0] == 401 and "access_token" not in data_of(r), f"status {r[0]}")

r = call("GET", "/projects")
check("T08", "Endpoint privat pa token", "401 NOT_AUTHENTICATED",
      is_error(r, 401, "NOT_AUTHENTICATED"), f"status {r[0]}")

r = call("GET", "/projects", token="abc.def.ghi")
check("T09", "Endpoint privat me token të rremë", "401 NOT_AUTHENTICATED",
      is_error(r, 401, "NOT_AUTHENTICATED"), f"status {r[0]}")

# ------------------------------------------------------------------ Projektet
r = call("POST", "/projects", {"name": "   "}, owner_token)
check("T10", "Krijim projekti me emër bosh", "400 VALIDATION_ERROR",
      is_error(r, 400, "VALIDATION_ERROR"), f"status {r[0]}")

r = call("POST", "/projects", {"name": f"Projekt testues {RUN_ID}", "description": "Test"}, owner_token)
project_id = data_of(r).get("id")
check("T11", "Krijim projekti të vlefshëm", "201 dhe krijuesi është OWNER",
      r[0] == 201 and data_of(r).get("my_role") == "OWNER", f"status {r[0]}")
if not project_id:
    print("\nProjekti nuk u krijua; testet e tjera nuk mund të vazhdojnë.")
    finish()

sql_name = "'; DROP TABLE users; --"
r = call("POST", "/projects", {"name": sql_name}, owner_token)
still_works = login("owner")[0] == 200
check("T12", "Emër projekti me karaktere SQL ruhet si tekst i thjeshtë",
      "201, emri i pandryshuar dhe tabela users ekziston",
      r[0] == 201 and data_of(r).get("name") == sql_name and still_works, f"status {r[0]}")
if data_of(r).get("id"):
    call("DELETE", f"/projects/{data_of(r)['id']}", token=owner_token)

r = call("POST", f"/projects/{project_id}/members", {"email": email("member")}, owner_token)
check("T13", "Owner-i shton një anëtar me email", "201",
      r[0] == 201, f"status {r[0]}")

r = call("GET", f"/projects/{project_id}/tasks", token=outsider_token)
check("T14", "Jo-anëtar kërkon detyrat e projektit", "403 FORBIDDEN",
      is_error(r, 403, "FORBIDDEN"), f"status {r[0]}")

# -------------------------------------------------------------------- Detyrat
r = call("POST", "/tasks", {"project_id": project_id}, owner_token)
check("T15", "Krijim detyre pa titull", "400 VALIDATION_ERROR",
      is_error(r, 400, "VALIDATION_ERROR"), f"status {r[0]}")

r = call("POST", "/tasks", {"project_id": project_id, "title": "x" * 151}, owner_token)
check("T16", "Krijim detyre me titull 151 karaktere", "400 VALIDATION_ERROR",
      is_error(r, 400, "VALIDATION_ERROR"), f"status {r[0]}")

r = call("POST", "/tasks",
         {"project_id": project_id, "title": "Detyrë", "assigned_to": outsider_id}, owner_token)
check("T17", "Caktim detyre te dikush që nuk është anëtar", "400 ASSIGNEE_NOT_MEMBER",
      is_error(r, 400, "ASSIGNEE_NOT_MEMBER"), f"status {r[0]}")

r = call("POST", "/tasks",
         {"project_id": project_id, "title": "Detyra 1", "priority": "HIGH",
          "assigned_to": member_id, "deadline": "2026-12-31"}, owner_token)
task1 = data_of(r).get("id")
check("T18", "Krijim detyre të vlefshme të caktuar te një anëtar", "201 me status TODO",
      r[0] == 201 and data_of(r).get("status") == "TODO", f"status {r[0]}")

r = call("POST", "/tasks", {"project_id": project_id, "title": "Detyra 2 (pa caktuar)"}, owner_token)
task2 = data_of(r).get("id")
if not (task1 and task2):
    print("\nDetyrat nuk u krijuan; testet e tjera nuk mund të vazhdojnë.")
    finish()

r = call("POST", "/tasks", {"project_id": project_id, "title": "Hyrje e paautorizuar"}, outsider_token)
check("T19", "Jo-anëtar tenton të krijojë detyrë në projekt", "403 FORBIDDEN",
      is_error(r, 403, "FORBIDDEN"), f"status {r[0]}")

r = call("PATCH", f"/tasks/{task1}", {"status": "IN_PROGRESS"}, member_token)
check("T20", "Përgjegjësi i detyrës ndryshon statusin", "200 me status IN_PROGRESS",
      r[0] == 200 and data_of(r).get("status") == "IN_PROGRESS", f"status {r[0]}")

r = call("PATCH", f"/tasks/{task1}", {"status": "FINISHED"}, owner_token)
check("T21", "Ndryshim statusi me vlerë të palejuar", "400 VALIDATION_ERROR",
      is_error(r, 400, "VALIDATION_ERROR"), f"status {r[0]}")

r = call("PATCH", f"/tasks/{task2}", {"status": "DONE"}, member_token)
check("T22", "Anëtar tenton të ndryshojë detyrë që nuk i përket", "403 FORBIDDEN",
      is_error(r, 403, "FORBIDDEN"), f"status {r[0]}")

r = call("PATCH", f"/tasks/{task1}", {"title": "Ndryshim i paautorizuar"}, outsider_token)
check("T23", "Jo-anëtar tenton të ndryshojë detyrë", "403 FORBIDDEN",
      is_error(r, 403, "FORBIDDEN"), f"status {r[0]}")

r = call("DELETE", f"/tasks/{task1}", token=outsider_token)
tasks = call("GET", f"/projects/{project_id}/tasks", token=owner_token)[1] or []
check("T24", "Jo-anëtar tenton të fshijë detyrë", "403 dhe detyra mbetet në databazë",
      is_error(r, 403, "FORBIDDEN") and any(t["id"] == task1 for t in tasks), f"status {r[0]}")

r = call("PATCH", "/tasks/999999", {"status": "DONE"}, owner_token)
check("T25", "Ndryshim i detyrës me ID që nuk ekziston", "404 TASK_NOT_FOUND",
      is_error(r, 404, "TASK_NOT_FOUND"), f"status {r[0]}")

# -------------------------------------------------------------------- Komentet
r = call("POST", f"/tasks/{task1}/comments", {"content": "   "}, member_token)
check("T26", "Koment bosh", "400 VALIDATION_ERROR",
      is_error(r, 400, "VALIDATION_ERROR"), f"status {r[0]}")

comment_text = f"Koment testues {RUN_ID}"
r = call("POST", f"/tasks/{task1}/comments", {"content": comment_text}, member_token)
listed = call("GET", f"/tasks/{task1}/comments", token=owner_token)[1] or []
check("T27", "Anëtari shton koment dhe ai shfaqet në listë", "201 dhe komenti është në listë",
      r[0] == 201 and any(c["content"] == comment_text for c in listed), f"status {r[0]}")

r = call("GET", f"/tasks/{task1}/comments", token=outsider_token)
check("T28", "Jo-anëtar kërkon komentet e detyrës", "403 FORBIDDEN",
      is_error(r, 403, "FORBIDDEN"), f"status {r[0]}")

# ------------------------------------------------------------------- Dashboard
dash = call("GET", "/dashboard", token=owner_token)
tasks = call("GET", f"/projects/{project_id}/tasks", token=owner_token)[1] or []
total_by_status = sum((data_of(dash).get("by_status") or {}).values())
check("T29", "Dashboard: numrat sipas statusit përputhen me detyrat reale",
      "shuma e by_status = numri i detyrave", dash[0] == 200 and total_by_status == len(tasks),
      f"by_status={total_by_status}, detyra={len(tasks)}")

# --------------------------------------------- Rregullat e projektit dhe pastrimi
r = call("DELETE", f"/projects/{project_id}/members/{owner_id}", token=owner_token)
check("T30", "Owner-i tenton të hiqet nga projekti", "400 CANNOT_REMOVE_OWNER",
      is_error(r, 400, "CANNOT_REMOVE_OWNER"), f"status {r[0]}")

r = call("DELETE", f"/projects/{project_id}", token=member_token)
check("T31", "Anëtar (jo Owner) tenton të fshijë projektin", "403 FORBIDDEN",
      is_error(r, 403, "FORBIDDEN"), f"status {r[0]}")

r = call("DELETE", f"/projects/{project_id}/members/{member_id}", token=owner_token)
tasks = call("GET", f"/projects/{project_id}/tasks", token=owner_token)[1] or []
unassigned = next((t for t in tasks if t["id"] == task1), {}).get("assigned_to", "mungon") is None
check("T32", "Heqja e anëtarit i bën detyrat e tij të pacaktuara", "204 dhe assigned_to = null",
      r[0] == 204 and unassigned, f"status {r[0]}")

r = call("DELETE", f"/projects/{project_id}", token=owner_token)
after = call("GET", f"/projects/{project_id}/tasks", token=owner_token)
check("T33", "Fshirja e projektit fshin edhe detyrat e tij", "204 dhe projekti nuk gjendet më",
      r[0] == 204 and after[0] == 404, f"status {r[0]}, pas fshirjes {after[0]}")

# ------------------------------------------------ Mbrojtja nga brute-force
# Përdor llogari të reja (email unik për çdo ekzekutim), kështu që nuk bllokon përdoruesit e vërtetë.
# Vlera duhet të përputhet me MAX_LOGIN_ATTEMPTS të serverit (parazgjedhja 5).
MAX_ATTEMPTS = int(os.environ.get("MAX_LOGIN_ATTEMPTS", "5"))
WRONG = "FjalekalimIGabuar9!"

register("lock")
statuses = [login("lock", WRONG)[0] for _ in range(MAX_ATTEMPTS)]
check("T34", f"{MAX_ATTEMPTS} përpjekje të gabuara radhazi", "çdo përpjekje kthen 401",
      all(code == 401 for code in statuses), f"statuset {statuses}")

r = login("lock", WRONG)
check("T35", "Përpjekja pas kufirit bllokohet", "429 TOO_MANY_ATTEMPTS",
      is_error(r, 429, "TOO_MANY_ATTEMPTS"), f"status {r[0]}")

r = login("lock")
check("T36", "Fjalëkalimi i saktë refuzohet gjatë bllokimit", "429 TOO_MANY_ATTEMPTS, pa token",
      is_error(r, 429, "TOO_MANY_ATTEMPTS") and "access_token" not in data_of(r), f"status {r[0]}")

ghost = {"email": f"fantazme_{RUN_ID}@test.com", "password": WRONG}
ghost_codes = [call("POST", "/auth/login", ghost)[0] for _ in range(MAX_ATTEMPTS)]
r = call("POST", "/auth/login", ghost)
check("T37", "Email që nuk ekziston bllokohet njësoj", "401 deri te kufiri, pastaj 429 (pa zbuluar nëse email-i ekziston)",
      all(code == 401 for code in ghost_codes) and is_error(r, 429, "TOO_MANY_ATTEMPTS"),
      f"statuset {ghost_codes}, pastaj {r[0]}")

register("reset")
for _ in range(MAX_ATTEMPTS - 1):
    login("reset", WRONG)
first_ok = login("reset")
for _ in range(MAX_ATTEMPTS - 1):
    login("reset", WRONG)
second_ok = login("reset")
check("T38", "Kyçja e suksesshme e zeron numëruesin e dështimeve", "200 para dhe pas serisë së dytë të gabimeve",
      first_ok[0] == 200 and second_ok[0] == 200, f"statuset {first_ok[0]}, {second_ok[0]}")

# ------------------------------------------------ Sesioni: cookie HttpOnly dhe revokimi i token-it
def raw_call(method, path, body=None, cookie=None):
    """Si call(), por kthen edhe header-at e përgjigjes: (status, header-at, JSON)."""
    data = json.dumps(body).encode("utf-8") if body is not None else None
    request = urllib.request.Request(BASE + path, data=data, method=method)
    request.add_header("Content-Type", "application/json")
    if cookie:
        request.add_header("Cookie", cookie)
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            raw = response.read().decode("utf-8")
            return response.status, response.headers, (json.loads(raw) if raw else None)
    except urllib.error.HTTPError as error:
        raw = error.read().decode("utf-8")
        try:
            return error.code, error.headers, json.loads(raw)
        except ValueError:
            return error.code, error.headers, None


register("sess")
status, headers, body = raw_call("POST", "/auth/login", {"email": email("sess"), "password": PASSWORD})
set_cookie = headers.get("Set-Cookie", "") if headers else ""
check("T39", "Login vendos cookie HttpOnly me token-in", "200 dhe Set-Cookie: access_token=...; HttpOnly",
      status == 200 and "access_token=" in set_cookie and "httponly" in set_cookie.lower(),
      f"status {status}, Set-Cookie: {set_cookie[:60]}")

session_cookie = set_cookie.split(";")[0] if set_cookie else ""
status, _, body = raw_call("GET", "/auth/me", cookie=session_cookie)
check("T40", "Kërkesa me cookie (pa header Authorization) pranohet", "200 dhe kthehet përdoruesi i kyçur",
      status == 200 and (body or {}).get("email") == email("sess"), f"status {status}")

status, _, _ = raw_call("GET", "/auth/me")
check("T41", "Kërkesa pa cookie dhe pa token refuzohet", "401 NOT_AUTHENTICATED", status == 401, f"status {status}")

# Dy kyçje të ndara japin dy token-a të ndryshëm; çkyçja e njërit nuk duhet të prekë tjetrin
token_a = data_of(login("sess")).get("access_token")
token_b = data_of(login("sess")).get("access_token")
status, headers, _ = raw_call("POST", "/auth/logout", cookie="access_token=" + token_a)
cleared = headers.get("Set-Cookie", "") if headers else ""
check("T42", "Çkyçja kthen 204 dhe fshin cookie-n", "204 dhe Set-Cookie që e skadon access_token",
      status == 204 and "access_token=" in cleared and ("max-age=0" in cleared.lower() or "1970" in cleared),
      f"status {status}, Set-Cookie: {cleared[:80]}")

r = call("GET", "/projects", token=token_a)
check("T43", "Token-i i revokuar refuzohet pas çkyçjes", "401 NOT_AUTHENTICATED (edhe pse JWT-ja s'ka skaduar)",
      is_error(r, 401, "NOT_AUTHENTICATED"), f"status {r[0]}")

r = call("GET", "/projects", token=token_b)
check("T44", "Çkyçja revokon vetëm token-in e vet", "token-i tjetër i të njëjtit përdorues vazhdon të punojë (200)",
      r[0] == 200, f"status {r[0]}")

# ------------------------------------------------ Lejet e detyrave: statusi kundrejt administrimit
r = call("POST", "/projects", {"name": f"Projekt lejesh {RUN_ID}"}, owner_token)
perm_project = data_of(r).get("id")
call("POST", f"/projects/{perm_project}/members", {"email": email("member")}, owner_token)
r = call("POST", "/tasks", {"project_id": perm_project, "title": "Detyrë origjinale",
                            "assigned_to": member_id, "priority": "LOW"}, owner_token)
perm_task = data_of(r).get("id")


def perm_task_now():
    listed = call("GET", f"/projects/{perm_project}/tasks", token=owner_token)[1] or []
    return next((t for t in listed if t["id"] == perm_task), {})


r = call("PATCH", f"/tasks/{perm_task}", {"status": "IN_PROGRESS"}, member_token)
check("T45", "Përgjegjësi (jo Owner) ndryshon vetëm statusin", "200 me status IN_PROGRESS",
      r[0] == 200 and data_of(r).get("status") == "IN_PROGRESS", f"status {r[0]}")

r = call("PATCH", f"/tasks/{perm_task}", {"title": "Titull i ndryshuar nga përgjegjësi"}, member_token)
check("T46", "Përgjegjësi tenton të ndryshojë titullin", "403 FORBIDDEN dhe titulli mbetet i pandryshuar",
      is_error(r, 403, "FORBIDDEN") and perm_task_now().get("title") == "Detyrë origjinale", f"status {r[0]}")

r = call("PATCH", f"/tasks/{perm_task}", {"assigned_to": owner_id}, member_token)
check("T47", "Përgjegjësi tenton t'ia caktojë detyrën dikujt tjetër", "403 FORBIDDEN dhe përgjegjësi mbetet i njëjti",
      is_error(r, 403, "FORBIDDEN") and perm_task_now().get("assigned_to") == member_id, f"status {r[0]}")

r = call("PATCH", f"/tasks/{perm_task}", {"status": "DONE", "priority": "HIGH"}, member_token)
now = perm_task_now()
check("T48", "Përgjegjësi përzien statusin me fushë administrative", "403 FORBIDDEN dhe asgjë nuk ndryshon",
      is_error(r, 403, "FORBIDDEN") and now.get("status") == "IN_PROGRESS" and now.get("priority") == "LOW",
      f"status {r[0]}")

r = call("DELETE", f"/tasks/{perm_task}", token=member_token)
check("T49", "Përgjegjësi tenton ta fshijë detyrën", "403 FORBIDDEN dhe detyra mbetet",
      is_error(r, 403, "FORBIDDEN") and bool(perm_task_now()), f"status {r[0]}")

as_member = next((t for t in call("GET", f"/projects/{perm_project}/tasks", token=member_token)[1] or []
                  if t["id"] == perm_task), {})
as_owner = perm_task_now()
check("T50", "API-ja raporton lejet: përgjegjësi vetëm statusin, Owner-i gjithçka",
      "member: can_change_status=true, can_manage=false; owner: të dyja true",
      as_member.get("can_change_status") is True and as_member.get("can_manage") is False
      and as_owner.get("can_change_status") is True and as_owner.get("can_manage") is True)

r = call("PATCH", f"/tasks/{perm_task}",
         {"title": "Titull nga Owner-i", "priority": "HIGH", "assigned_to": owner_id}, owner_token)
check("T51", "Owner-i ndryshon titullin, prioritetin dhe përgjegjësin", "200 me vlerat e reja",
      r[0] == 200 and data_of(r).get("title") == "Titull nga Owner-i"
      and data_of(r).get("priority") == "HIGH" and data_of(r).get("assigned_to") == owner_id, f"status {r[0]}")

r = call("DELETE", f"/tasks/{perm_task}", token=owner_token)
check("T52", "Owner-i fshin detyrën", "204 dhe detyra nuk ekziston më",
      r[0] == 204 and not perm_task_now(), f"status {r[0]}")
call("DELETE", f"/projects/{perm_project}", token=owner_token)

# ------------------------------------------------ Editimi i projektit (PATCH)
r = call("POST", "/projects", {"name": f"Projekt për editim {RUN_ID}", "description": "Përshkrim i vjetër",
                               "deadline": "2027-06-30"}, owner_token)
edit_project = data_of(r).get("id")
call("POST", f"/projects/{edit_project}/members", {"email": email("member")}, owner_token)

r = call("PATCH", f"/projects/{edit_project}",
         {"name": "Emër i ri", "description": "Përshkrim i ri", "deadline": "2027-07-15"}, owner_token)
check("T53", "Owner-i ndryshon emrin, përshkrimin dhe afatin e projektit", "200 me vlerat e reja",
      r[0] == 200 and data_of(r).get("name") == "Emër i ri" and data_of(r).get("description") == "Përshkrim i ri"
      and str(data_of(r).get("deadline"))[:10] == "2027-07-15", f"status {r[0]}")

r = call("PATCH", f"/projects/{edit_project}", {"name": "Hakim nga anëtari"}, member_token)
check("T54", "Anëtari (jo Owner) tenton të ndryshojë projektin", "403 FORBIDDEN",
      is_error(r, 403, "FORBIDDEN"), f"status {r[0]}")

r = call("PATCH", f"/projects/{edit_project}", {"name": "   "}, owner_token)
check("T55", "Editim projekti me emër bosh", "400 VALIDATION_ERROR",
      is_error(r, 400, "VALIDATION_ERROR"), f"status {r[0]}")

r = call("PATCH", f"/projects/{edit_project}", {"deadline": None, "description": None}, owner_token)
check("T56", "Owner-i heq afatin dhe përshkrimin (null)", "200, deadline dhe description bëhen null",
      r[0] == 200 and data_of(r).get("deadline") is None and data_of(r).get("description") is None, f"status {r[0]}")

r = call("PATCH", f"/projects/{edit_project}", {"name": "Hyrje e jashtme"}, outsider_token)
check("T57", "Jo-anëtar tenton të ndryshojë projektin", "403 FORBIDDEN",
      is_error(r, 403, "FORBIDDEN"), f"status {r[0]}")
call("DELETE", f"/projects/{edit_project}", token=owner_token)

# ------------------------------------------------ Editimi i detyrës (PATCH nga Owner-i)
r = call("POST", "/projects", {"name": f"Projekt editim detyre {RUN_ID}"}, owner_token)
et_project = data_of(r).get("id")
call("POST", f"/projects/{et_project}/members", {"email": email("member")}, owner_token)
r = call("POST", "/tasks", {"project_id": et_project, "title": "Titull i vjetër", "description": "Përshkrim i vjetër",
                            "priority": "LOW", "deadline": "2027-01-10", "assigned_to": member_id}, owner_token)
et_task = data_of(r).get("id")

r = call("PATCH", f"/tasks/{et_task}",
         {"title": "Titull i ri", "description": "Përshkrim i ri", "priority": "HIGH",
          "deadline": "2027-02-20", "assigned_to": owner_id}, owner_token)
d = data_of(r)
check("T58", "Owner-i ndryshon titullin, përshkrimin, prioritetin, afatin dhe përgjegjësin",
      "200 me të pesë vlerat e reja",
      r[0] == 200 and d.get("title") == "Titull i ri" and d.get("description") == "Përshkrim i ri"
      and d.get("priority") == "HIGH" and str(d.get("deadline"))[:10] == "2027-02-20"
      and d.get("assigned_to") == owner_id, f"status {r[0]}")

r = call("PATCH", f"/tasks/{et_task}", {"deadline": None, "assigned_to": None, "description": None}, owner_token)
d = data_of(r)
check("T59", "Owner-i heq afatin, përgjegjësin dhe përshkrimin", "200, të tria bëhen null",
      r[0] == 200 and d.get("deadline") is None and d.get("assigned_to") is None and d.get("description") is None,
      f"status {r[0]}")

r = call("PATCH", f"/tasks/{et_task}", {"assigned_to": outsider_id}, owner_token)
check("T60", "Editim: caktim te dikush që nuk është anëtar", "400 ASSIGNEE_NOT_MEMBER",
      is_error(r, 400, "ASSIGNEE_NOT_MEMBER"), f"status {r[0]}")

r = call("PATCH", f"/tasks/{et_task}", {"title": "   "}, owner_token)
check("T61", "Editim: titull bosh", "400 VALIDATION_ERROR",
      is_error(r, 400, "VALIDATION_ERROR"), f"status {r[0]}")

r = call("PATCH", f"/tasks/{et_task}", {"title": "x" * 151}, owner_token)
check("T62", "Editim: titull me 151 karaktere", "400 VALIDATION_ERROR",
      is_error(r, 400, "VALIDATION_ERROR"), f"status {r[0]}")

r = call("PATCH", f"/tasks/{et_task}", {"priority": "URGENT"}, owner_token)
check("T63", "Editim: prioritet i palejuar", "400 VALIDATION_ERROR",
      is_error(r, 400, "VALIDATION_ERROR"), f"status {r[0]}")
call("DELETE", f"/projects/{et_project}", token=owner_token)

# ------------------------------------------------ Afati i detyrës nuk tejkalon afatin e projektit
r = call("POST", "/projects", {"name": f"Projekt afatesh {RUN_ID}", "deadline": "2027-06-30"}, owner_token)
dl_project = data_of(r).get("id")
call("POST", f"/projects/{dl_project}/members", {"email": email("member")}, owner_token)

r = call("POST", "/tasks", {"project_id": dl_project, "title": "Pas afatit", "deadline": "2027-07-01"}, owner_token)
check("T64", "Krijim detyre me afat pas afatit të projektit", "400 DEADLINE_AFTER_PROJECT",
      is_error(r, 400, "DEADLINE_AFTER_PROJECT"), f"status {r[0]}")

r = call("POST", "/tasks", {"project_id": dl_project, "title": "Në ditën e fundit", "deadline": "2027-06-30"}, owner_token)
boundary_task = data_of(r).get("id")
check("T65", "Afati i detyrës i barabartë me afatin e projektit lejohet", "201",
      r[0] == 201, f"status {r[0]}")

r = call("POST", "/tasks", {"project_id": dl_project, "title": "Para afatit", "deadline": "2027-05-01"}, owner_token)
early_task = data_of(r).get("id")
check("T66", "Afati i detyrës para afatit të projektit lejohet", "201",
      r[0] == 201, f"status {r[0]}")

r = call("PATCH", f"/tasks/{early_task}", {"deadline": "2027-08-15"}, owner_token)
still = next((t for t in call("GET", f"/projects/{dl_project}/tasks", token=owner_token)[1] or []
              if t["id"] == early_task), {})
check("T67", "Editim: afati i detyrës zhvendoset pas afatit të projektit",
      "400 DEADLINE_AFTER_PROJECT dhe afati mbetet i pandryshuar",
      is_error(r, 400, "DEADLINE_AFTER_PROJECT") and str(still.get("deadline"))[:10] == "2027-05-01", f"status {r[0]}")

r = call("PATCH", f"/tasks/{early_task}", {"deadline": "2027-06-15"}, owner_token)
check("T68", "Editim: afati i detyrës brenda afatit të projektit", "200",
      r[0] == 200 and str(data_of(r).get("deadline"))[:10] == "2027-06-15", f"status {r[0]}")

r = call("PATCH", f"/tasks/{early_task}", {"title": "Vetëm titulli"}, owner_token)
check("T69", "Editim pa prekur afatin nuk e rikontrollon afatin", "200",
      r[0] == 200, f"status {r[0]}")

r = call("PATCH", f"/projects/{dl_project}", {"deadline": "2027-06-20"}, owner_token)
check("T70", "Afati i projektit shkurtohet para afatit të një detyre ekzistuese",
      "400 PROJECT_DEADLINE_BEFORE_TASKS",
      is_error(r, 400, "PROJECT_DEADLINE_BEFORE_TASKS"), f"status {r[0]}")

r = call("PATCH", f"/projects/{dl_project}", {"deadline": "2027-09-01"}, owner_token)
check("T71", "Afati i projektit zgjatet", "200",
      r[0] == 200 and str(data_of(r).get("deadline"))[:10] == "2027-09-01", f"status {r[0]}")

r = call("PATCH", f"/projects/{dl_project}", {"deadline": None}, owner_token)
r2 = call("POST", "/tasks", {"project_id": dl_project, "title": "Pa kufi", "deadline": "2030-01-01"}, owner_token)
check("T72", "Projekt pa afat: detyra mund të ketë çdo afat", "200 për heqjen e afatit dhe 201 për detyrën",
      r[0] == 200 and r2[0] == 201, f"statuset {r[0]}, {r2[0]}")
call("DELETE", f"/projects/{dl_project}", token=owner_token)

# ------------------------------------------------ Kërkimi, filtrimi dhe renditja e detyrave
r = call("POST", "/projects", {"name": f"Projekt filtrash {RUN_ID}"}, owner_token)
fp = data_of(r).get("id")
call("POST", f"/projects/{fp}/members", {"email": email("member")}, owner_token)


def mk(title, priority, assignee, deadline, description=None):
    body = {"project_id": fp, "title": title, "priority": priority, "assigned_to": assignee,
            "deadline": deadline, "description": description}
    return data_of(call("POST", "/tasks", body, owner_token)).get("id")


fa = mk("Ndërtimi i login", "HIGH", member_id, "2027-03-01", "forma e kyçjes")
fb = mk("Testimi", "LOW", owner_id, "2027-01-15")
fc = mk("Dokumentacion login", "MEDIUM", None, None)
fd = mk("Prezantimi 100%", "HIGH", owner_id, "2027-02-10", "slides_final")
call("PATCH", f"/tasks/{fb}", {"status": "DONE"}, owner_token)
call("PATCH", f"/tasks/{fc}", {"status": "IN_PROGRESS"}, owner_token)


def ids(query):
    r = call("GET", f"/projects/{fp}/tasks{query}", token=owner_token)
    return [t["id"] for t in r[1]] if r[0] == 200 and isinstance(r[1], list) else None


check("T73", "Kërkim në titull", "kthen vetëm detyrat me 'login' në titull",
      ids("?q=login") == [fa, fc], f"{ids('?q=login')}")
check("T74", "Kërkim në përshkrim (pa dallim shkronjash të mëdha/vogla)", "'FORMA' gjen detyrën me përshkrim 'forma e kyçjes'",
      ids("?q=FORMA") == [fa], f"{ids('?q=FORMA')}")
check("T75", "Filtër sipas statusit", "status=DONE kthen vetëm detyrën e përfunduar",
      ids("?status=DONE") == [fb], f"{ids('?status=DONE')}")
check("T76", "Filtër sipas prioritetit", "priority=HIGH kthen dy detyrat me prioritet të lartë",
      ids("?priority=HIGH") == [fa, fd], f"{ids('?priority=HIGH')}")
check("T77", "Filtër sipas përgjegjësit dhe 'pa caktuar'", "assigned_to=<id> kthen detyrën e tij; assigned_to=none kthen të pacaktuarat",
      ids(f"?assigned_to={member_id}") == [fa] and ids("?assigned_to=none") == [fc],
      f"{ids(f'?assigned_to={member_id}')}, {ids('?assigned_to=none')}")
check("T78", "Renditje sipas afatit (më i afërti), afatet bosh në fund", "B, D, A, C",
      ids("?sort=deadline&order=asc") == [fb, fd, fa, fc], f"{ids('?sort=deadline&order=asc')}")
check("T79", "Renditje sipas afatit (më i largëti), afatet bosh prapë në fund", "A, D, B, C",
      ids("?sort=deadline&order=desc") == [fa, fd, fb, fc], f"{ids('?sort=deadline&order=desc')}")
by_priority = ids("?sort=priority&order=desc")
check("T80", "Renditje sipas prioritetit (nga e larta)", "HIGH (A, D), pastaj MEDIUM (C), pastaj LOW (B)",
      by_priority == [fa, fd, fc, fb], f"{by_priority}")
check("T81", "Renditje sipas statusit dhe titullit", "status asc: TODO, TODO, IN_PROGRESS, DONE; title asc alfabetik",
      ids("?sort=status&order=asc") == [fa, fd, fc, fb] and ids("?sort=title&order=asc") == [fc, fa, fd, fb],
      f"{ids('?sort=status&order=asc')}, {ids('?sort=title&order=asc')}")
check("T82", "Filtra të kombinuar", "priority=HIGH + assigned_to=<owner> + sort afati = vetëm D",
      ids(f"?priority=HIGH&assigned_to={owner_id}&sort=deadline") == [fd], f"{ids(f'?priority=HIGH&assigned_to={owner_id}')}")
check("T83", "Karakteri % kërkohet si tekst, jo si shenjë zëvendësuese", "q=100% gjen vetëm 'Prezantimi 100%'; q=% pa përputhje të gjera",
      ids("?q=100%25") == [fd] and ids("?q=%25") == [fd], f"{ids('?q=100%25')}, {ids('?q=%25')}")
check("T84", "Kërkim me tekst SQL injection", "pa gabim, pa rezultate dhe lista e plotë mbetet e paprekur",
      ids("?q=%27%20OR%201%3D1%20--") == [] and len(ids("") or []) == 4, f"{ids('?q=%27%20OR%201%3D1%20--')}")

bad = [call("GET", f"/projects/{fp}/tasks{q}", token=owner_token)[0]
       for q in ("?status=FINISHED", "?priority=URGENT", "?sort=password", "?order=sideways", "?assigned_to=abc")]
check("T85", "Parametra të pavlefshëm refuzohen", "400 për status, prioritet, sort, order dhe assigned_to të gabuar",
      all(code == 400 for code in bad), f"statuset {bad}")

r = call("GET", f"/projects/{fp}/tasks?status=TODO", token=outsider_token)
check("T86", "Jo-anëtar nuk i filtron detyrat e projektit", "403 FORBIDDEN",
      is_error(r, 403, "FORBIDDEN"), f"status {r[0]}")
call("DELETE", f"/projects/{fp}", token=owner_token)

# ------------------------------------------------ Integriteti: përgjegjësi është anëtar i projektit
r = call("POST", "/projects", {"name": f"Projekt integriteti {RUN_ID}"}, owner_token)
ip = data_of(r).get("id")
call("POST", f"/projects/{ip}/members", {"email": email("member")}, owner_token)
r = call("POST", "/tasks", {"project_id": ip, "title": "Për anëtarin", "assigned_to": member_id}, owner_token)
it = data_of(r).get("id")

r = call("DELETE", f"/projects/{ip}/members/{member_id}", token=owner_token)
task_after = next((t for t in call("GET", f"/projects/{ip}/tasks", token=owner_token)[1] or [] if t["id"] == it), {})
check("T87", "Heqja e anëtarit nuk lë detyra të caktuara te ai (kufizimi i databazës nuk bllokohet)",
      "204 dhe detyra mbetet, por e pacaktuar", r[0] == 204 and bool(task_after) and task_after.get("assigned_to") is None,
      f"status {r[0]}")

r = call("PATCH", f"/tasks/{it}", {"assigned_to": member_id}, owner_token)
check("T88", "Pas heqjes, detyra nuk mund t'i caktohet më ish-anëtarit", "400 ASSIGNEE_NOT_MEMBER",
      is_error(r, 400, "ASSIGNEE_NOT_MEMBER"), f"status {r[0]}")

call("POST", f"/projects/{ip}/members", {"email": email("member")}, owner_token)
call("PATCH", f"/tasks/{it}", {"assigned_to": member_id}, owner_token)
r = call("DELETE", f"/projects/{ip}", token=owner_token)
gone = call("GET", f"/projects/{ip}/tasks", token=owner_token)
check("T89", "Fshirja e projektit me detyra të caktuara punon (detyrat fshihen para anëtarëve)",
      "204 dhe projekti nuk ekziston më", r[0] == 204 and gone[0] == 404, f"status {r[0]}, pas fshirjes {gone[0]}")

# ------------------------------------------------ Dashboard: detyrat e vonuara
r = call("POST", "/projects", {"name": f"Projekt vonesash {RUN_ID}"}, owner_token)
op = data_of(r).get("id")
call("POST", f"/projects/{op}/members", {"email": email("member")}, owner_token)


def mk_task(title, deadline, assignee=None):
    return data_of(call("POST", "/tasks", {"project_id": op, "title": title, "deadline": deadline,
                                           "assigned_to": assignee}, owner_token)).get("id")


late_old = mk_task("Vonuar shumë", "2020-01-01", member_id)
late_new = mk_task("Vonuar pak", "2020-06-01")
done_late = mk_task("Vonuar por e kryer", "2020-03-01")
call("PATCH", f"/tasks/{done_late}", {"status": "DONE"}, owner_token)
future = mk_task("Në të ardhmen", "2099-01-01")
no_deadline = mk_task("Pa afat", None)


def overdue_for(token):
    r = call("GET", "/dashboard", token=token)
    return [t for t in (data_of(r).get("overdue") or []) if t["project_id"] == op] if r[0] == 200 else None


ov = overdue_for(owner_token)
check("T90", "Dashboard: detyrat e vonuara përfshijnë vetëm ato jo të përfunduara me afat të kaluar",
      "dy detyrat e vonuara; jo e kryera, jo e ardhmja, jo pa afat",
      ov is not None and {t["id"] for t in ov} == {late_old, late_new}, f"{[t['title'] for t in (ov or [])]}")

check("T91", "Detyrat e vonuara renditen nga më e vonuara", "'Vonuar shumë' para 'Vonuar pak'",
      ov is not None and [t["id"] for t in ov] == [late_old, late_new], "")

first = (ov or [{}])[0]
check("T92", "Çdo detyrë e vonuar ka të dhënat që i duhen faqes",
      "project_id, project_name, title, deadline, days_overdue > 0, assigned_to_name, is_mine",
      first.get("project_name") == f"Projekt vonesash {RUN_ID}" and first.get("title") == "Vonuar shumë"
      and str(first.get("deadline"))[:10] == "2020-01-01" and (first.get("days_overdue") or 0) > 365
      and first.get("assigned_to_name") and first.get("is_mine") is False, f"{first}")

as_member = overdue_for(member_token)
mine = next((t for t in (as_member or []) if t["id"] == late_old), {})
check("T93", "Anëtari i sheh detyrat e vonuara të projektit dhe e shënon të vetën", "2 detyra; 'Vonuar shumë' me is_mine=true",
      as_member is not None and len(as_member) == 2 and mine.get("is_mine") is True, f"{len(as_member or [])}")

check("T94", "Jo-anëtari nuk i sheh detyrat e vonuara të projektit", "asnjë nga detyrat e këtij projekti",
      overdue_for(outsider_token) == [], f"{overdue_for(outsider_token)}")

call("PATCH", f"/tasks/{late_new}", {"status": "DONE"}, owner_token)
call("PATCH", f"/tasks/{late_old}", {"deadline": "2099-12-31"}, owner_token)
check("T95", "Pasi detyra përfundon ose afati zhvendoset, ajo del nga lista e vonuarave", "lista bëhet bosh",
      overdue_for(owner_token) == [], f"{overdue_for(owner_token)}")
call("DELETE", f"/projects/{op}", token=owner_token)

# ------------------------------------------------ Njoftimet
from datetime import date, timedelta  # noqa: E402

r = call("POST", "/projects", {"name": f"Projekt njoftimesh {RUN_ID}"}, owner_token)
np_id = data_of(r).get("id")
call("POST", f"/projects/{np_id}/members", {"email": email("member")}, owner_token)


def notes(token, task_id, kind=None):
    items = data_of(call("GET", "/notifications", token=token)).get("items") or []
    return [n for n in items if n["task_id"] == task_id and (kind is None or n["type"] == kind)]


nt = data_of(call("POST", "/tasks", {"project_id": np_id, "title": "Detyrë me njoftim",
                                     "assigned_to": member_id}, owner_token)).get("id")
found = notes(member_token, nt, "ASSIGNED")
check("T96", "Caktimi i detyrës njofton përgjegjësin", "një njoftim ASSIGNED, i palexuar, me project_id",
      len(found) == 1 and found[0]["is_read"] is False and found[0]["project_id"] == np_id, f"{found}")
check("T97", "Ai që cakton detyrën nuk njoftohet", "asnjë njoftim për Owner-in",
      notes(owner_token, nt) == [], "")

call("POST", f"/tasks/{nt}/comments", {"content": "Koment nga Owner-i"}, owner_token)
check("T98", "Komenti i ri njofton përgjegjësin, jo autorin", "COMMENT për anëtarin, asgjë për Owner-in",
      len(notes(member_token, nt, "COMMENT")) == 1 and notes(owner_token, nt) == [], "")
call("POST", f"/tasks/{nt}/comments", {"content": "Përgjigje nga anëtari"}, member_token)
check("T99", "Komenti i përgjegjësit njofton krijuesin e detyrës", "COMMENT për Owner-in",
      len(notes(owner_token, nt, "COMMENT")) == 1, "")

soon = (date.today() + timedelta(days=1)).isoformat()
dt = data_of(call("POST", "/tasks", {"project_id": np_id, "title": "Afat i afërt", "deadline": soon,
                                     "assigned_to": member_id}, owner_token)).get("id")
far = data_of(call("POST", "/tasks", {"project_id": np_id, "title": "Afat i largët", "deadline": "2099-01-01",
                                      "assigned_to": member_id}, owner_token)).get("id")
first_read = notes(member_token, dt, "DEADLINE")
second_read = notes(member_token, dt, "DEADLINE")
check("T100", "Afati i afërt njofton përgjegjësin vetëm një herë", "1 njoftim DEADLINE edhe pas dy leximeve",
      len(first_read) == 1 and len(second_read) == 1, f"{len(first_read)}, {len(second_read)}")
check("T101", "Afati i largët nuk njofton", "asnjë njoftim DEADLINE", notes(member_token, far, "DEADLINE") == [], "")

target = found[0]["id"] if found else 0
r = call("POST", f"/notifications/{target}/read", token=owner_token)
check("T102", "Njoftimi i dikujt tjetër nuk mund të shënohet", "404 NOTIFICATION_NOT_FOUND",
      is_error(r, 404, "NOTIFICATION_NOT_FOUND"), f"status {r[0]}")
r = call("POST", f"/notifications/{target}/read", token=member_token)
check("T103", "Përdoruesi shënon njoftimin e vet si të lexuar", "204 dhe is_read=true",
      r[0] == 204 and notes(member_token, nt, "ASSIGNED")[0]["is_read"] is True, f"status {r[0]}")
r = call("POST", "/notifications/read-all", token=member_token)
unread = data_of(call("GET", "/notifications", token=member_token)).get("unread_count")
check("T104", "Shëno të gjitha si të lexuara", "204 dhe unread_count=0", r[0] == 204 and unread == 0,
      f"status {r[0]}, të palexuara {unread}")

r = call("GET", "/notifications")
check("T105", "Njoftimet pa kyçje", "401 NOT_AUTHENTICATED", is_error(r, 401, "NOT_AUTHENTICATED"), f"status {r[0]}")

call("DELETE", f"/projects/{np_id}/members/{member_id}", token=owner_token)
check("T106", "Pas heqjes nga projekti, njoftimet e tij nuk shfaqen", "asnjë njoftim për detyrat e projektit",
      notes(member_token, nt) == [] and notes(member_token, dt) == [], "")
call("DELETE", f"/projects/{np_id}", token=owner_token)

finish()
