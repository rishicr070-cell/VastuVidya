import csv
import hashlib
import io
import os
import secrets
from contextlib import asynccontextmanager
from typing import Annotated
from urllib.parse import urlsplit

from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, field_validator
from psycopg import errors, sql
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from .config import DATABASE_URL, hash_password, verify_password
from .search import similarity
from .seed import TABLES

pool = ConnectionPool(DATABASE_URL, open=False, kwargs={"row_factory": dict_row}, min_size=1, max_size=5)
COOKIE = "vastu_session"
DUMMY_HASH = hash_password(secrets.token_hex(16))
SECURE_COOKIE = os.getenv("VASTU_SECURE_COOKIE") == "1"
WEB_ORIGIN = os.getenv("VASTU_WEB_ORIGIN", "http://127.0.0.1:5173")
MODES = {"semantic", "keyword"}


@asynccontextmanager
async def lifespan(app):
    pool.open(wait=True)
    yield
    pool.close()


app = FastAPI(title="VastuVidya Heritage Atlas API", version="1.0", lifespan=lifespan)


@app.exception_handler(RequestValidationError)
async def validation_error(request, exc):
    issues = [{"field": ".".join(map(str, error["loc"][1:])), "message": error["msg"]} for error in exc.errors()]
    return JSONResponse({"detail": "Please check the highlighted form values.", "issues": issues}, status_code=422)


def database():
    with pool.connection() as conn:
        yield conn


Db = Annotated[object, Depends(database)]


def ensure_same_origin(request: Request):
    if request.headers.get("X-Vastu-Request") != "1":
        raise HTTPException(403, "Reload the application and try again.")
    origin = request.headers.get("Origin")
    if origin:
        domain = urlsplit(origin).netloc
        if domain != request.headers.get("Host") and origin != WEB_ORIGIN:
            raise HTTPException(403, "Request origin is not allowed.")


def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


def session_user(request: Request, db: Db):
    token = request.cookies.get(COOKIE)
    if not token:
        return None
    return db.execute("""
        SELECT u.user_id,u.username,u.role FROM app_session s JOIN app_user u USING(user_id)
        WHERE token_hash=%s AND expires_at>now()
    """, (digest(token),)).fetchone()


def member(user=Depends(session_user)):
    if not user:
        raise HTTPException(401, "Sign in to access the workspace.")
    return user


def admin(user=Depends(member)):
    if user["role"] != "admin":
        raise HTTPException(403, "An administrator is required for this action.")
    return user


def actor(db, user):
    db.execute("SELECT set_config('vastu.actor', %s, true)", (user["username"],))


def get_all(db, query, params=()):
    return db.execute(query, params).fetchall()


@app.get("/api/health")
def health(db: Db):
    return {"status": "ok", "database": db.execute("select current_setting('server_version') AS version").fetchone()["version"]}


@app.get("/api/meta")
def meta(db: Db):
    filters = {
        "regions": "SELECT region_id AS id,region_name || ' · ' || state_country AS label FROM region ORDER BY label",
        "places": "SELECT DISTINCT state_country AS id,state_country AS label FROM region WHERE region_id IN (SELECT region_id FROM site) ORDER BY label",
        "periods": "SELECT period_id AS id,period_name AS label FROM civilization_period ORDER BY start_year",
        "types": "SELECT type_id AS id,type_name AS label,category FROM structure_type ORDER BY label",
        "materials": "SELECT material_id AS id,material_name AS label FROM material ORDER BY label",
        "sources": "SELECT source_id AS id,source_name AS label FROM water_source ORDER BY label",
        "sites": "SELECT site_id AS id,site_name AS label FROM site ORDER BY label",
        "builders": "SELECT builder_id AS id,builder_name AS label FROM ruler_builder ORDER BY label",
        "publications": "SELECT publication_id AS id,title AS label FROM publication ORDER BY label",
    }
    counts = {}
    for table in TABLES:
        counts[table] = db.execute(sql.SQL("SELECT count(*) AS total FROM {}").format(sql.Identifier(table))).fetchone()["total"]
    return {"filters": {name: get_all(db, query) for name, query in filters.items()},
            "counts": counts, "rows": sum(counts.values())}


def catalogue_rows(db, kind, place, period, material, source, kinds=None):
    return get_all(db, """
        SELECT c.*,
          coalesce((SELECT string_agg(m.material_name,' ') FROM structure_material j JOIN material m USING(material_id)
                    WHERE j.structure_id=c.structure_id),'') AS materials_text,
          coalesce((SELECT string_agg(s.source_name,' ') FROM structure_source j JOIN water_source s USING(source_id)
                    WHERE j.structure_id=c.structure_id),'') AS sources_text,
          coalesce((SELECT string_agg(e.feature_name||' '||coalesce(e.description,''),' ') FROM engineering_feature e
                    WHERE e.structure_id=c.structure_id),'') AS features_text,
          coalesce((SELECT string_agg(e.observation,' ') FROM structure_evidence e
                    WHERE e.structure_id=c.structure_id AND status='cited'),'') AS evidence_text
        FROM catalogue c
        WHERE (%(kind)s::int IS NULL OR c.type_id=%(kind)s)
          AND (%(kinds)s::int[] IS NULL OR c.type_id=ANY(%(kinds)s))
          AND (%(place)s::text IS NULL OR c.state_country=%(place)s)
          AND (%(period)s::int IS NULL OR c.period_id=%(period)s)
          AND (%(material)s::int IS NULL OR EXISTS(SELECT 1 FROM structure_material m WHERE m.structure_id=c.structure_id AND m.material_id=%(material)s))
          AND (%(source)s::int IS NULL OR EXISTS(SELECT 1 FROM structure_source s WHERE s.structure_id=c.structure_id AND s.source_id=%(source)s))
        ORDER BY CASE c.structure_id WHEN 5 THEN 0 WHEN 1 THEN 1 WHEN 14 THEN 2 WHEN 7 THEN 3 ELSE 4 END,
        c.structure_id
    """, {"kind": kind, "place": place, "period": period, "material": material, "source": source, "kinds": kinds})


@app.get("/api/structures")
def structures(db: Db, q: Annotated[str, Query(max_length=180)] = "", kind: int | None = None,
               kinds: Annotated[str | None, Query(pattern=r"^\d+(,\d+)*$", max_length=60)] = None,
               place: str | None = None, period: int | None = None, material: int | None = None, source: int | None = None,
               sort: str = "featured", mode: str = "semantic", offset: Annotated[int, Query(ge=0)] = 0,
               limit: Annotated[int, Query(ge=1, le=100)] = 9):
    if mode not in MODES:
        raise HTTPException(400, "Unsupported search mode.")
    kind_ids = [int(value) for value in kinds.split(",")] if kinds else None
    rows = catalogue_rows(db, None if q.strip() else kind, None if q.strip() else place,
                          None if q.strip() else period, None if q.strip() else material, None if q.strip() else source,
                          None if q.strip() else kind_ids)
    if q.strip():
        documents = [
            " ".join(str(row[key] or "") for key in ("structure_name", "structure_name", "site_name", "state_country",
               "period_name", "type_name", "summary", "materials_text", "sources_text", "features_text", "evidence_text"))
            + (" restoration" if row["renovated_from"] else "")
            for row in rows]
        scores = similarity(q.strip(), documents, mode == "keyword")
        for row, score in zip(rows, scores):
            row["score"] = float(score) + (1.0 if q.strip().casefold() in row["structure_name"].casefold() else 0)
        threshold = 0 if mode == "keyword" else 0.035
        candidates = {r["structure_id"] for r in catalogue_rows(db, kind, place, period, material, source, kind_ids)} if any(
            x is not None for x in (kind, place, period, material, source, kind_ids)) else None
        rows = sorted((r for r in rows if r["score"] > threshold and (candidates is None or r["structure_id"] in candidates)),
                      key=lambda r: -r["score"])
    if sort == "oldest":
        rows.sort(key=lambda r: (r["construction_year"] is None, r["construction_year"] or 0))
    if sort == "name":
        rows.sort(key=lambda r: r["structure_name"].casefold())
    total = len(rows)
    for row in rows:
        for key in ("materials_text", "sources_text", "features_text", "evidence_text"):
            row.pop(key, None)
    return {"items": rows[offset:offset + limit], "total": total, "offset": offset}


@app.get("/api/structures/{record_id}")
def detail(record_id: int, db: Db):
    row = db.execute("SELECT * FROM catalogue WHERE structure_id=%s", (record_id,)).fetchone()
    if not row:
        raise HTTPException(404, "This structure could not be found.")
    queries = {
        "materials": ("SELECT m.* FROM structure_material j JOIN material m USING(material_id) WHERE j.structure_id=%s ORDER BY material_name", (record_id,)),
        "sources": ("SELECT s.* FROM structure_source j JOIN water_source s USING(source_id) WHERE j.structure_id=%s ORDER BY source_name", (record_id,)),
        "features": ("SELECT * FROM engineering_feature WHERE structure_id=%s ORDER BY feature_no", (record_id,)),
        "references": ("SELECT r.*,j.relevance_note FROM structure_reference j JOIN treatise_reference r USING(ref_id) WHERE j.structure_id=%s ORDER BY title", (record_id,)),
        "inscriptions": ("SELECT * FROM inscription_record WHERE structure_id=%s OR site_id=%s ORDER BY record_id", (record_id, row["site_id"])),
        "evidence": ("""SELECT e.*,p.title,p.publisher,p.url FROM structure_evidence e JOIN publication p USING(publication_id)
                       WHERE structure_id=%s ORDER BY evidence_id""", (record_id,)),
        "site_evidence": ("SELECT e.*,p.title,p.publisher,p.url FROM site_evidence e JOIN publication p USING(publication_id) WHERE site_id=%s ORDER BY topic", (row["site_id"],)),
        "timeline": ("""
          WITH RECURSIVE ancestors AS (
             SELECT structure_id, renovated_from FROM water_structure WHERE structure_id=%s
             UNION SELECT w.structure_id,w.renovated_from FROM water_structure w JOIN ancestors a ON w.structure_id=a.renovated_from
          ), stages AS (
             SELECT structure_id,renovated_from FROM ancestors WHERE renovated_from IS NULL
             UNION SELECT w.structure_id,w.renovated_from FROM water_structure w JOIN stages s ON w.renovated_from=s.structure_id
          )
          SELECT c.structure_id,c.structure_name,c.construction_year,c.year_certainty,c.builder_name,c.renovated_from,c.summary,c.citation_count,
              coalesce((SELECT jsonb_agg(jsonb_build_object('title',p.title,'url',p.url)) FROM
                 (SELECT DISTINCT publication_id FROM structure_evidence WHERE structure_id=c.structure_id) j JOIN publication p USING(publication_id)), '[]') AS citations
          FROM catalogue c JOIN stages s USING(structure_id) ORDER BY c.construction_year NULLS LAST,c.structure_id
        """, (record_id,)),
    }
    return {**row, **{name: get_all(db, query, params) for name, (query, params) in queries.items()}}


@app.get("/api/sites")
def sites(db: Db):
    return get_all(db, """
        SELECT s.*,r.state_country,p.period_name,count(w.structure_id) AS structure_count,
               array_remove(array_agg(w.structure_name ORDER BY w.structure_name), NULL) AS structure_names,
               (SELECT observation FROM site_evidence e WHERE e.site_id=s.site_id AND topic='Overview'
                ORDER BY publication_id LIMIT 1) AS overview,
               (SELECT description FROM town_plan t WHERE t.site_id=s.site_id ORDER BY plan_id LIMIT 1) AS plan_description
        FROM site s JOIN region r USING(region_id) LEFT JOIN civilization_period p USING(period_id)
        LEFT JOIN water_structure w USING(site_id)
        GROUP BY s.site_id,r.state_country,p.period_name ORDER BY s.site_name
    """)


@app.get("/api/restorations")
def restoration_roots(db: Db):
    return get_all(db, """
        SELECT original.structure_id,original.structure_name,original.site_name
        FROM catalogue original
        WHERE original.renovated_from IS NULL AND EXISTS (
            SELECT 1 FROM water_structure child WHERE child.renovated_from=original.structure_id
        )
        ORDER BY original.structure_name
    """)


@app.get("/api/sites/{site_id}")
def site_detail(site_id: int, db: Db):
    record = db.execute("""SELECT s.*,r.state_country,p.period_name FROM site s JOIN region r USING(region_id)
          LEFT JOIN civilization_period p USING(period_id) WHERE s.site_id=%s""", (site_id,)).fetchone()
    if not record:
        raise HTTPException(404, "This site could not be found.")
    return {**record, "plans": get_all(db, "SELECT * FROM town_plan WHERE site_id=%s ORDER BY plan_id", (site_id,)),
            "structures": get_all(db, "SELECT * FROM catalogue WHERE site_id=%s ORDER BY structure_id", (site_id,)),
            "evidence": get_all(db, "SELECT e.*,p.title,p.publisher,p.url FROM site_evidence e JOIN publication p USING(publication_id) WHERE site_id=%s ORDER BY topic", (site_id,)),
            "inscriptions": get_all(db, "SELECT * FROM inscription_record WHERE site_id=%s ORDER BY record_id", (site_id,))}


@app.get("/api/insights")
def insights(db: Db):
    dimensions = {"period": "period_name", "type": "type_name", "region": "state_country"}
    return {name: get_all(db, sql.SQL("""SELECT coalesce({}, 'Not catalogued') AS label, count(*) AS count
          FROM catalogue GROUP BY label ORDER BY count DESC, label""").format(sql.Identifier(column)))
          for name, column in dimensions.items()}


@app.get("/api/export")
def export(db: Db):
    result = io.StringIO()
    writer = csv.writer(result)
    writer.writerow(["Structure", "Site", "Region", "Structure type", "Construction year", "Date certainty", "Cited observations"])
    for row in get_all(db, """SELECT structure_name,site_name,state_country,type_name,construction_year,year_certainty,citation_count
                             FROM catalogue ORDER BY structure_name"""):
        writer.writerow("'" + val if isinstance(val, str) and val.startswith(("=", "+", "-", "@", "\t", "\r")) else val for val in row.values())
    return Response(result.getvalue(), media_type="text/csv", headers={"Content-Disposition": 'attachment; filename="vastuvidya-catalogue.csv"'})


class Login(BaseModel):
    username: str = Field(min_length=2, max_length=64)
    password: str = Field(min_length=1, max_length=200)


@app.post("/api/session", dependencies=[Depends(ensure_same_origin)])
def login(body: Login, response: Response, db: Db):
    user = db.execute("SELECT * FROM app_user WHERE username=%s", (body.username.strip().lower(),)).fetchone()
    valid = verify_password(body.password, user["password_hash"] if user else DUMMY_HASH)
    if not user or not valid:
        raise HTTPException(401, "Username or password is incorrect.")
    token = secrets.token_urlsafe(32)
    db.execute("DELETE FROM app_session WHERE expires_at<=now()")
    db.execute("INSERT INTO app_session VALUES(%s,%s,now()+interval '8 hours')", (digest(token), user["user_id"]))
    response.set_cookie(COOKIE, token, httponly=True, samesite="lax", secure=SECURE_COOKIE, max_age=28800, path="/")
    return {"username": user["username"], "role": user["role"]}


@app.get("/api/session")
def session(user=Depends(session_user)):
    return {"user": user}


@app.delete("/api/session", dependencies=[Depends(ensure_same_origin)])
def logout(request: Request, response: Response, db: Db):
    if token := request.cookies.get(COOKIE):
        db.execute("DELETE FROM app_session WHERE token_hash=%s", (digest(token),))
    response.delete_cookie(COOKIE, path="/")
    return {"ok": True}


class StructureForm(BaseModel):
    structure_name: str = Field(min_length=2, max_length=120)
    site_id: int = Field(gt=0)
    type_id: int = Field(gt=0)
    builder_id: int | None = Field(default=None, gt=0)
    construction_year: int | None = Field(default=None, ge=-10000, le=2100)
    year_certainty: str = Field(min_length=2, max_length=80)
    renovated_from: int | None = Field(default=None, gt=0)
    condition: str | None = Field(default=None, max_length=160)
    summary: str | None = Field(default=None, max_length=2000)
    materials: list[Annotated[int, Field(gt=0)]] | None = Field(default=None, max_length=100)
    sources: list[Annotated[int, Field(gt=0)]] | None = Field(default=None, max_length=100)

    @field_validator("structure_name", "year_certainty")
    @classmethod
    def trim_required(cls, value):
        value = value.strip()
        if len(value) < 2:
            raise ValueError("Enter at least two characters.")
        return value

    @field_validator("construction_year")
    @classmethod
    def no_zero(cls, value):
        if value == 0:
            raise ValueError("Use a negative year for BCE or leave the date blank.")
        return value


def save_structure(db, form, record_id=None):
    fields = form.model_dump(exclude={"materials", "sources"})
    names = list(fields)
    try:
        with db.transaction():
            db.execute("SELECT pg_advisory_xact_lock(19432)")
            if record_id is None:
                query = sql.SQL("INSERT INTO water_structure ({}) VALUES ({}) RETURNING structure_id").format(
                    sql.SQL(",").join(map(sql.Identifier, names)), sql.SQL(",").join(sql.Placeholder() for _ in names))
                result = db.execute(query, list(fields.values())).fetchone()
            else:
                query = sql.SQL("UPDATE water_structure SET {} WHERE structure_id=%s RETURNING structure_id").format(
                    sql.SQL(",").join(sql.SQL("{}=%s").format(sql.Identifier(name)) for name in names))
                result = db.execute(query, [*fields.values(), record_id]).fetchone()
            if result:
                for junction, key, ids in (
                    ("structure_material", "material_id", form.materials),
                    ("structure_source", "source_id", form.sources),
                ):
                    if ids is None:
                        continue
                    record_key = result["structure_id"]
                    table, column = sql.Identifier(junction), sql.Identifier(key)
                    db.execute(sql.SQL("DELETE FROM {} WHERE structure_id=%s AND NOT ({} = ANY(%s))")
                               .format(table, column), (record_key, ids))
                    for related in set(ids):
                        db.execute(sql.SQL("INSERT INTO {}(structure_id,{}) VALUES(%s,%s) ON CONFLICT DO NOTHING")
                                   .format(table, column), (record_key, related))
    except errors.UniqueViolation as exc:
        raise HTTPException(409, "A structure with this name already exists at this site.") from exc
    except errors.ForeignKeyViolation as exc:
        raise HTTPException(422, "A selected record does not exist.") from exc
    except errors.CheckViolation as exc:
        raise HTTPException(422, "The restoration link would be invalid or circular.") from exc
    if not result:
        raise HTTPException(404, "This structure could not be found.")
    return result


@app.post("/api/editor/structures", status_code=201, dependencies=[Depends(ensure_same_origin)])
def add_structure(form: StructureForm, db: Db, user=Depends(member)):
    actor(db, user)
    return save_structure(db, form)


@app.put("/api/editor/structures/{record_id}", dependencies=[Depends(ensure_same_origin)])
def edit_structure(record_id: int, form: StructureForm, db: Db, user=Depends(member)):
    actor(db, user)
    return save_structure(db, form, record_id)


@app.delete("/api/editor/structures/{record_id}", dependencies=[Depends(ensure_same_origin)])
def delete_structure(record_id: int, db: Db, user=Depends(admin)):
    actor(db, user)
    try:
        result = db.execute("DELETE FROM water_structure WHERE structure_id=%s RETURNING structure_id", (record_id,)).fetchone()
    except (errors.ForeignKeyViolation, errors.CheckViolation) as exc:
        raise HTTPException(409, "This structure has dependent entries. Reassign them before deleting it.") from exc
    if not result:
        raise HTTPException(404, "This structure could not be found.")
    return {"ok": True}


class SiteForm(BaseModel):
    site_name: str = Field(min_length=2, max_length=140)
    region_id: int = Field(gt=0)
    period_id: int | None = Field(default=None, gt=0)
    site_type: str = Field(min_length=2, max_length=100)
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)

    @field_validator("site_name", "site_type")
    @classmethod
    def trim_site_text(cls, value):
        value = value.strip()
        if len(value) < 2:
            raise ValueError("Enter at least two characters.")
        return value


@app.post("/api/editor/sites", status_code=201, dependencies=[Depends(ensure_same_origin)])
def add_site(form: SiteForm, db: Db, user=Depends(member)):
    actor(db, user)
    try:
        return db.execute("""INSERT INTO site(site_name,region_id,period_id,site_type,latitude,longitude)
                          VALUES(%(site_name)s,%(region_id)s,%(period_id)s,%(site_type)s,%(latitude)s,%(longitude)s)
                          RETURNING site_id""", form.model_dump()).fetchone()
    except errors.UniqueViolation as exc:
        raise HTTPException(409, "A site with this name is already catalogued in that region.") from exc
    except errors.ForeignKeyViolation as exc:
        raise HTTPException(422, "Choose an existing region and period.") from exc


class PublicationForm(BaseModel):
    title: str = Field(min_length=2, max_length=240)
    publisher: str = Field(min_length=2, max_length=160)
    url: str = Field(min_length=10, max_length=1500)

    @field_validator("title", "publisher", "url")
    @classmethod
    def trim_publication_text(cls, value):
        value = value.strip()
        if len(value) < 2:
            raise ValueError("Enter at least two characters.")
        return value

    @field_validator("url")
    @classmethod
    def public_url(cls, value):
        parsed = urlsplit(value)
        if parsed.scheme not in {"https", "http"} or not parsed.hostname or parsed.username or any(ch.isspace() for ch in value):
            raise ValueError("Enter a public HTTP or HTTPS source URL.")
        return value


@app.post("/api/editor/publications", status_code=201, dependencies=[Depends(ensure_same_origin)])
def add_publication(form: PublicationForm, db: Db, user=Depends(member)):
    actor(db, user)
    try:
        return db.execute("""INSERT INTO publication(title,publisher,url)
                          VALUES(%(title)s,%(publisher)s,%(url)s) RETURNING publication_id""",
                          form.model_dump()).fetchone()
    except errors.UniqueViolation as exc:
        raise HTTPException(409, "This source URL is already catalogued.") from exc


class EvidenceForm(BaseModel):
    publication_id: int = Field(gt=0)
    topic: str = Field(min_length=2, max_length=90)
    observation: str = Field(min_length=4, max_length=2000)


@app.post("/api/editor/structures/{record_id}/evidence", status_code=201, dependencies=[Depends(ensure_same_origin)])
def add_evidence(record_id: int, form: EvidenceForm, db: Db, user=Depends(member)):
    actor(db, user)
    try:
        return db.execute("""INSERT INTO structure_evidence(structure_id,publication_id,topic,observation,status)
                          VALUES(%s,%s,%s,%s,'needs_review') RETURNING evidence_id""",
                          (record_id, form.publication_id, form.topic.strip(), form.observation.strip())).fetchone()
    except (errors.ForeignKeyViolation, errors.CheckViolation, errors.UniqueViolation) as exc:
        raise HTTPException(422, "Check the citation fields. That topic may already exist for the selected source.") from exc


@app.get("/api/editor/review")
def review(db: Db, user=Depends(member)):
    return {
        "evidence": get_all(db, """SELECT e.evidence_id,e.topic,e.observation,e.status,w.structure_name,w.structure_id,p.title,p.url
                                  FROM structure_evidence e JOIN water_structure w USING(structure_id) JOIN publication p USING(publication_id)
                                  WHERE e.status <> 'cited' ORDER BY e.evidence_id"""),
        "inscriptions": get_all(db, """SELECT i.*, coalesce(w.structure_name,s.site_name) AS linked_to FROM inscription_record i
                                     LEFT JOIN water_structure w USING(structure_id) LEFT JOIN site s ON i.site_id=s.site_id
                                     ORDER BY i.record_id"""),
        "uncited": get_all(db, "SELECT structure_id,structure_name,site_name FROM catalogue WHERE citation_count=0 ORDER BY structure_name"),
    }


class ReviewForm(BaseModel):
    status: str


@app.patch("/api/editor/evidence/{evidence_id}", dependencies=[Depends(ensure_same_origin)])
def review_evidence(evidence_id: int, form: ReviewForm, db: Db, user=Depends(admin)):
    if form.status not in {"cited", "needs_review", "contested"}:
        raise HTTPException(422, "Choose a valid evidence status.")
    actor(db, user)
    result = db.execute("UPDATE structure_evidence SET status=%s WHERE evidence_id=%s RETURNING evidence_id",
                        (form.status, evidence_id)).fetchone()
    if not result:
        raise HTTPException(404, "Evidence could not be found.")
    return result


@app.get("/api/editor/audit")
def audit(db: Db, user=Depends(admin)):
    return get_all(db, """SELECT audit_id,actor,table_name,operation,changed_at,
                         coalesce(current_row->>'structure_name',previous_row->>'structure_name',
                                  current_row->>'topic',previous_row->>'topic','Record') AS label
                         FROM audit_log ORDER BY audit_id DESC LIMIT 45""")

