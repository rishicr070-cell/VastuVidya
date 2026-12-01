"""Exercise the API using the local UI origin and a disposable structure."""
import csv
import io
import json
from uuid import uuid4

import httpx
import psycopg

from backend.config import DATABASE_URL, ROOT

BASE = "http://127.0.0.1:5173"
headers = {"X-Vastu-Request": "1", "Origin": BASE}
credentials = json.loads((ROOT / ".local" / "demo-credentials.json").read_text())
report = []


def expect(response, status=200):
    assert response.status_code == status, (response.request.method, response.request.url, response.status_code, response.text[:600])
    return response


def success(label):
    report.append(label)


with httpx.Client(base_url=BASE, headers=headers, timeout=15) as visitor, \
     httpx.Client(base_url=BASE, headers=headers, timeout=15) as editor, \
     httpx.Client(base_url=BASE, headers=headers, timeout=15) as admin:
    assert expect(visitor.get("/api/health")).json()["database"].startswith("17")
    baseline = expect(visitor.get("/api/meta")).json()
    assert baseline["rows"] == sum(baseline["counts"].values())
    assert 500 <= baseline["rows"] <= 700
    success("PostgreSQL, seed totals, Vite proxy")
    all_structures = expect(visitor.get("/api/structures", params={"limit": 100})).json()
    steps = expect(visitor.get("/api/structures", params={"kinds": "1,2", "limit": 100})).json()
    assert 0 < steps["total"] < all_structures["total"]
    assert all(row["type_id"] in {1, 2} for row in steps["items"])
    sandstone = expect(visitor.get("/api/structures", params={"material": 4, "limit": 100})).json()
    assert any(row["structure_name"] == "Purana Qila Baoli" for row in sandstone["items"])
    delhi = expect(visitor.get("/api/structures", params={"place": "Delhi", "limit": 100})).json()
    assert all(row["state_country"] == "Delhi" for row in delhi["items"]) and delhi["total"] > 0
    no_match = expect(visitor.get("/api/structures", params={"q": "zzzzqabx"})).json()
    assert no_match["total"] == 0
    success("Category, material, region, and no-match filters")
    kal = expect(visitor.get("/api/structures/11")).json()
    assert [row["construction_year"] for row in kal["timeline"]] == [150, 1836, 1844]
    assert all(row["citations"] for row in kal["timeline"])
    hauz = expect(visitor.get("/api/structures/17")).json()
    assert [(row["construction_year"], row["year_certainty"]) for row in hauz["timeline"]] == [
        (None, "Early 1300s"), (None, "1350s")]
    assert any(row["status"] == "contested" for row in hauz["evidence"])
    hampi = expect(visitor.get("/api/sites/15")).json()
    assert {"Royal Enclosure Stepped Tank, Hampi", "Vitthala Temple Pushkarani, Hampi"} <= {
        row["structure_name"] for row in hampi["structures"]}
    assert expect(visitor.get("/api/structures/30")).json()["construction_year"] == 1732
    bhojtal = expect(visitor.get("/api/structures/45")).json()
    assert any(row["topic"] == "Later outlet" and "1965" in row["observation"] for row in bhojtal["evidence"])
    assert expect(visitor.get("/api/structures/999999"), 404)
    site = expect(visitor.get("/api/sites/2")).json()
    assert site["plans"] and site["structures"] and site["evidence"] and site["inscriptions"]
    site_rows = expect(visitor.get("/api/sites")).json()
    baseline_sites = [row for row in site_rows if row["site_id"] <= 36]
    assert len(baseline_sites) == 36 and all(row["overview"] for row in baseline_sites)
    bhopal = next(row for row in baseline_sites if row["site_name"] == "Bhopal")
    assert "Bhojtal (Upper Lake)" in bhopal["structure_names"] and "Kolans" in bhopal["overview"]
    for site_id in (4, 5, 6):
        archaeology = expect(visitor.get(f"/api/sites/{site_id}")).json()
        assert any("Drain" in row["structure_name"] for row in archaeology["structures"])
    export = expect(visitor.get("/api/export"))
    assert len(list(csv.reader(io.StringIO(export.text)))) == all_structures["total"] + 1
    assert sum(row["count"] for row in expect(visitor.get("/api/insights")).json()["type"]) == all_structures["total"]
    success("Recursive restoration timelines, town plans, evidence, summaries and CSV")
    expect(visitor.post("/api/editor/structures", json={"not_allowed":"anonymous"}), 401)
    expect(editor.post("/api/session", json={"username":"editor","password":"incorrect-password"}), 401)
    expect(editor.post("/api/session", json={"username":"editor","password":credentials["editor"]},
                       headers={"Origin": "https://example.com"}), 403)
    expect(editor.post("/api/session", json={"username":"editor","password":credentials["editor"]}))
    expect(admin.post("/api/session", json={"username":"admin","password":credentials["admin"]}))
    expect(editor.get("/api/editor/audit"), 403)
    success("Sign-in, same-origin writes and role access")
    temporary = {"structure_name": f"Smoke check {uuid4().hex[:10]}","site_id":9,"type_id":2,"year_certainty":"Approximate",
                 "construction_year": 1200,"renovated_from":7,"summary":"Temporary record for API verification."}
    expect(editor.post("/api/editor/structures", json={**temporary,"construction_year":0}), 422)
    expect(editor.post("/api/editor/structures", json={**temporary,"site_id":999999}), 422)
    created = expect(editor.post("/api/editor/structures",json=temporary),201).json()["structure_id"]
    path = f"/api/editor/structures/{created}"
    try:
        expect(editor.post("/api/editor/structures", json=temporary), 409)
        expect(editor.put(path, json={**temporary,"renovated_from":created}), 422)
        expect(editor.put(path,json={**temporary,"summary":"Edited by authenticated editor.","materials":[4,4],"sources":[1]}))
        updated = expect(visitor.get(f"/api/structures/{created}")).json()
        assert updated["summary"] == "Edited by authenticated editor."
        assert [row["material_id"] for row in updated["materials"]] == [4]
        assert [row["source_id"] for row in updated["sources"]] == [1]
        evidence = expect(editor.post(path+"/evidence",json={"publication_id":1,"topic":"Temporary check","observation":"A temporary observation for API verification."}),201).json()["evidence_id"]
        review = f"/api/editor/evidence/{evidence}"
        expect(editor.patch(review,json={"status":"cited"}),403)
        expect(admin.patch(review,json={"status":"cited"}))
        assert expect(visitor.get(f"/api/structures/{created}")).json()["citation_count"] == 1
        expect(editor.delete(path),403)
        log = expect(admin.get("/api/editor/audit")).json()
        assert any(row["actor"]=="editor" and row["label"]==temporary["structure_name"] for row in log)
        success("Structure writes, invalid fields, duplicate and cycle rejection, citation moderation and audit log")
    finally:
        expect(admin.delete(path))
    expect(visitor.get(f"/api/structures/{created}"),404)
    label = "Smoke check " + uuid4().hex[:10]
    publication = {"title":label,"publisher":"Test source","url":"https://example.com/"+label[-10:]}
    site_form = {"site_name":label,"region_id":1,"site_type":"Test site"}
    pub_id = site_id = None
    try:
        expect(editor.post("/api/editor/publications",json={**publication,"url":"file:///tmp/source"}),422)
        pub_id = expect(editor.post("/api/editor/publications",json=publication),201).json()["publication_id"]
        expect(editor.post("/api/editor/publications",json=publication),409)
        expect(editor.post("/api/editor/sites",json={**site_form,"latitude":91}),422)
        site_id = expect(editor.post("/api/editor/sites",json=site_form),201).json()["site_id"]
        assert expect(visitor.get(f"/api/sites/{site_id}")).json()["site_name"] == label
        success("Site and source authoring, coordinates and publication URL validation")
    finally:
        with psycopg.connect(DATABASE_URL) as conn:
            if site_id:
                conn.execute("DELETE FROM site WHERE site_id=%s AND site_name=%s", (site_id,label))
            if pub_id:
                conn.execute("DELETE FROM publication WHERE publication_id=%s AND title=%s", (pub_id,label))
    expect(editor.delete("/api/session"))
    assert expect(editor.get("/api/session")).json()["user"] is None
    expect(admin.delete("/api/session"))
    success("Admin deletion of disposable record and session end")
print("\n".join(f"PASS {line}" for line in report))

