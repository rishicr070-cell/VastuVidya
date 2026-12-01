import json
import os
from collections import Counter
from pathlib import Path

import psycopg
from openpyxl import load_workbook
from psycopg import sql

from .config import DATABASE_URL, ROOT, hash_password
from .catalogue_corrections import apply_live, revise

TABLES = (
    "civilization_period", "region", "dynasty", "ruler_builder", "site", "town_plan",
    "structure_type", "water_structure", "material", "structure_material", "water_source",
    "structure_source", "engineering_feature", "treatise_reference", "structure_reference",
    "inscription_record", "publication", "site_evidence", "structure_evidence",
)
COLUMN_ORDER = {
    "water_structure": ["structure_id", "structure_name", "site_id", "type_id", "builder_id", "construction_year",
                        "year_certainty", "renovated_from", "condition", "summary", "image_key"],
    "inscription_record": ["record_id", "structure_id", "site_id", "language", "script", "approx_date", "summary", "verification_status"],
}
DATA = ROOT / "data"


def clean_text(value):
    if isinstance(value, str):
        return " ".join(value.split()) or None
    return value


def file_rows(*names):
    for name in names:
        for line in (DATA / name).read_text(encoding="utf-8").splitlines():
            if line.strip() and not line.startswith("#"):
                yield line.strip().split("|")


def add(rows, key, **values):
    row = {key: max((row[key] for row in rows), default=0) + 1, **values}
    rows.append(row)
    return row[key]


def prepare(include_research=True, include_corrections=True):
    book = load_workbook(ROOT / "VastuVidya_Database.xlsx", read_only=True)
    dataset = {}
    edits = Counter()
    for sheet in list(book)[1:]:
        headers, *values = sheet.values
        records = []
        for row in values:
            if all(value is None for value in row):
                continue
            fields = {column: clean_text(value) for column, value in zip(headers, row)}
            edits["whitespace_values_normalized"] += sum(fields[column] != value for column, value in zip(headers, row))
            records.append(fields)
        dataset[sheet.title.lower()] = records
    book.close()
    for plan in dataset["town_plan"]:
        plan["has_citadel"] = {"Yes": True, "No": False}.get(plan["has_citadel"])
    for inscription in dataset["inscription_record"]:
        sid = inscription["structure_id"]
        inscription["site_id"] = None
        inscription["verification_status"] = "needs_review" if "Illustrative" in inscription["verification_status"] else "imported"
        if inscription["record_id"] in (1, 2, 3, 6, 7, 11, 13, 14, 15):
            inscription["site_id"] = dataset["water_structure"][sid - 1]["site_id"]
            inscription["structure_id"] = None
            edits["inscriptions_reassigned_to_site"] += 1
    for row in dataset["structure_reference"]:
        if not row["relevance_note"].lower().startswith("thematic"):
            row["relevance_note"] = "Thematic link: " + row["relevance_note"]
    stories = {
        1: ("A brick-lined basin at Mohenjo-daro and one of the most recognizable hydraulic works of the Indus civilization.", "harappan"),
        2: ("An urban network of drainage channels in the planned Harappan settlement at Mohenjo-daro.", "harappan"),
        3: ("A reservoir network that collected seasonal water within the fortified Harappan city of Dholavira.", "harappan"),
        5: ("An eleventh-century stepwell at Patan, with a stepped descent, successive pavilions and richly worked sculpture.", "stepwell"),
        7: ("A deep stepped well at Abhaneri, defined by geometric flights of stairs and a pavilion on its fourth side.", "hero"),
        11: ("The Grand Anicut is a historic diversion structure on the Kaveri associated with irrigation in the delta.", "tank"),
        14: ("A stepped water court within the monumental landscape of the Vijayanagara capital.", "tank"),
        17: ("A reservoir built to supply nearby Siri Fort. The original construction date varies between catalogue sources.", "tank"),
        18: ("A later restoration stage associated in the original workbook with the Tughlaq period.", "tank"),
        19: ("A nineteenth-century remodelling associated with Arthur Cotton, retained to track the older structure’s later history.", "tank"),
    }
    for row in dataset["water_structure"]:
        summary, image = stories.get(row["structure_id"], (None, None))
        row.update(summary=summary, image_key=image)
        if row["structure_id"] == 17:
            row["year_certainty"] = "Sources differ"
        if row["structure_id"] in {18, 19}:
            row["year_certainty"] = "Approximate restoration stage"
    dataset.update(publication=[], structure_evidence=[], site_evidence=[])
    publication_ids = {}
    for key, title, publisher, url in file_rows("sources.txt", "additional-sources.txt", "more-sources.txt"):
        publication_ids[key] = add(dataset["publication"], "publication_id", title=title, publisher=publisher, url=url)
    state_regions = {"Rajasthan": "Rajasthan heritage towns", "Delhi": "Delhi heritage precincts",
                     "Gujarat": "Gujarat heritage towns", "Madhya Pradesh": "Central Indian plateau",
                     "Telangana": "Telangana heritage landscape", "Uttar Pradesh": "Agra heritage landscape"}
    region_ids = {}

    def note(structure_id, source, topic, observation):
        add(dataset["structure_evidence"], "evidence_id", structure_id=structure_id,
            publication_id=publication_ids[source], topic=topic, observation=observation,
            status="contested" if topic == "Date discrepancy" else "cited")

    for target, source, topic, observation in file_rows("original-evidence.txt", "additional-evidence.txt"):
        note(int(target), source, topic, observation)
    for parts in file_rows("expansion.txt", "additional-structures.txt", "more-structures.txt"):
        if parts[0].isdigit():
            note(int(parts[0]), *parts[1:])
            continue
        if not parts[0].startswith("@"):
            note(structure_id, *parts)
            continue
        name, place, state, kind, year, _source = parts
        if place.startswith("#"):
            site_id = int(place[1:])
        else:
            if state not in region_ids:
                region_ids[state] = add(dataset["region"], "region_id", region_name=state_regions[state],
                                        state_country=state, climate_zone="Not catalogued")
            existing = next((row for row in dataset["site"] if row["site_name"] == place), None)
            site_id = existing["site_id"] if existing else add(dataset["site"], "site_id",
                site_name=place, period_id=None, region_id=region_ids[state], site_type="Heritage precinct",
                latitude=None, longitude=None)
        kind = int(kind)
        structure_id = add(dataset["water_structure"], "structure_id", structure_name=name[1:],
            site_id=site_id, type_id=kind, builder_id=None, construction_year=int(year) if year else None,
            year_certainty="Approximate" if year else "Not dated", renovated_from=19 if "1840s remodelling" in name else None,
            condition=None, summary=None, image_key=None)
    # Use selected site-level statements from surveyed sources for independent source retrieval.
    for place, source, topic, observation in file_rows("site-evidence.txt"):
        dataset["site_evidence"].append(dict(site_id=int(place), publication_id=publication_ids[source],
                                             topic=topic, observation=observation))
    for row in dataset["water_structure"][19:]:
        first = next(r for r in dataset["structure_evidence"] if r["structure_id"] == row["structure_id"])
        row["summary"] = first["observation"]
    # A directly cited sandstone observation is reflected in the material filter.
    sandstone = next(row["material_id"] for row in dataset["material"] if row["material_name"].lower() == "sandstone")
    for row in dataset["water_structure"]:
        if row["structure_name"] == "Purana Qila Baoli":
            dataset["structure_material"].append(dict(structure_id=row["structure_id"], material_id=sandstone))
    if include_research:
        for key, title, publisher, url in file_rows("research-sources.txt"):
            publication_ids[key] = add(dataset["publication"], "publication_id", title=title, publisher=publisher, url=url)
        for place, source, topic, observation in file_rows("site-profiles.txt"):
            dataset["site_evidence"].append(dict(site_id=int(place), publication_id=publication_ids[source],
                                                 topic=topic, observation=observation))
        for name, site, kind, description in file_rows("research-structures.txt"):
            add(dataset["water_structure"], "structure_id", structure_name=name, site_id=int(site), type_id=int(kind),
                builder_id=None, construction_year=None, year_certainty="Not dated", renovated_from=None,
                condition=None, summary=description, image_key="harappan")
        by_name = {row["structure_name"]: row for row in dataset["water_structure"]}
        by_id = {str(row["structure_id"]): row for row in dataset["water_structure"]}
        for target, source, topic, observation in file_rows("research-structure-evidence.txt"):
            row = by_id[target] if target.isdigit() else by_name[target]
            note(row["structure_id"], source, topic, observation)
            if topic == "Overview":
                row["summary"] = observation
        if include_corrections:
            revise(dataset, add)
    return dataset, dict(edits)


def counts(dataset):
    return {table: len(records) for table, records in dataset.items()}


def merge_research(dataset):
    """Apply the sourced additions to an existing catalogue without resetting editor data."""
    previous, _ = prepare(include_research=False)
    old_structures = {row["structure_id"]: row for row in previous["water_structure"]}
    additions = Counter()
    with psycopg.connect(DATABASE_URL) as conn:
        conn.execute("SELECT pg_advisory_xact_lock(19431)")
        expected_sites = {row["site_id"]: row["site_name"] for row in previous["site"]}
        live_sites = dict(conn.execute("SELECT site_id,site_name FROM site"))
        if any(live_sites.get(site_id) != name for site_id, name in expected_sites.items()):
            raise ValueError("Live site names differ from the baseline. Match the research records before importing.")

        live_publications = {}
        for row in dataset["publication"]:
            result = conn.execute("""
                INSERT INTO publication(title,publisher,url) VALUES(%(title)s,%(publisher)s,%(url)s)
                ON CONFLICT(url) DO NOTHING RETURNING publication_id
            """, row).fetchone()
            if result:
                additions["publications"] += 1
            else:
                result = conn.execute("SELECT publication_id FROM publication WHERE url=%(url)s", row).fetchone()
            live_publications[row["publication_id"]] = result[0]

        live_structures = {}
        for row in dataset["water_structure"]:
            original = old_structures.get(row["structure_id"])
            if original:
                result = conn.execute("""
                    SELECT structure_id FROM water_structure
                    WHERE structure_id=%(structure_id)s AND site_id=%(site_id)s AND structure_name=%(structure_name)s
                """, row).fetchone()
                if result and row["summary"] != original["summary"]:
                    changes = conn.execute("""
                        UPDATE water_structure SET summary=%(summary)s
                        WHERE structure_id=%(structure_id)s AND summary IS NOT DISTINCT FROM %(original_summary)s
                    """, {**row, "original_summary": original["summary"]})
                    additions["summaries"] += changes.rowcount
            else:
                result = conn.execute("""
                    INSERT INTO water_structure(structure_name,site_id,type_id,year_certainty,summary,image_key)
                    VALUES(%(structure_name)s,%(site_id)s,%(type_id)s,%(year_certainty)s,%(summary)s,%(image_key)s)
                    ON CONFLICT(site_id,structure_name) DO NOTHING RETURNING structure_id
                """, row).fetchone()
                if result:
                    additions["structures"] += 1
                else:
                    result = conn.execute("""
                        SELECT structure_id FROM water_structure
                        WHERE site_id=%(site_id)s AND structure_name=%(structure_name)s
                    """, row).fetchone()
            if result:
                live_structures[row["structure_id"]] = result[0]

        for row in dataset["site_evidence"][len(previous["site_evidence"]):]:
            change = conn.execute("""
                INSERT INTO site_evidence(site_id,publication_id,topic,observation)
                VALUES(%(site_id)s,%(publication_id)s,%(topic)s,%(observation)s) ON CONFLICT DO NOTHING
            """, {**row, "publication_id": live_publications[row["publication_id"]]})
            additions["site_observations"] += change.rowcount
        for row in dataset["structure_evidence"][len(previous["structure_evidence"]):]:
            if target := live_structures.get(row["structure_id"]):
                change = conn.execute("""
                    INSERT INTO structure_evidence(structure_id,publication_id,topic,observation,status)
                    VALUES(%(structure_id)s,%(publication_id)s,%(topic)s,%(observation)s,%(status)s)
                    ON CONFLICT DO NOTHING
                """, {**row, "structure_id": target, "publication_id": live_publications[row["publication_id"]]})
                additions["structure_observations"] += change.rowcount
            else:
                additions["skipped_edited_or_missing_structures"] += 1
    return dict(additions)


def bootstrap(dataset):
    with psycopg.connect(DATABASE_URL) as conn:
        conn.execute("SELECT pg_advisory_xact_lock(19431)")
        if conn.execute("SELECT to_regclass('water_structure')").fetchone()[0]:
            raise SystemExit("Database already populated. Use a fresh database for a new seed.")
        conn.execute((Path(__file__).parent / "schema.sql").read_text(encoding="utf-8"))
        with conn.cursor() as cursor:
            for table in TABLES:
                rows = dataset[table]
                for row in rows:
                    names = list(row)
                    query = sql.SQL("INSERT INTO {} ({}) VALUES ({})").format(
                        sql.Identifier(table), sql.SQL(", ").join(map(sql.Identifier, names)),
                        sql.SQL(", ").join(sql.Placeholder() for _ in names))
                    cursor.execute(query, list(row.values()))
                for column in rows[0]:
                    sequence = cursor.execute("SELECT pg_get_serial_sequence(%s, %s)", (table, column)).fetchone()[0]
                    if sequence:
                        cursor.execute("SELECT setval(%s, %s)", (sequence, max(row[column] for row in rows)))
        for username, env_name, role in (("admin", "VASTU_ADMIN_PASSWORD", "admin"), ("editor", "VASTU_EDITOR_PASSWORD", "editor")):
            if password := os.getenv(env_name):
                if len(password) < 12:
                    raise ValueError(f"{env_name} requires at least 12 characters.")
                conn.execute("INSERT INTO app_user(username, password_hash, role) VALUES (%s,%s,%s)",
                             (username, hash_password(password), role))


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--export-json", action="store_true")
    parser.add_argument("--load", action="store_true")
    parser.add_argument("--apply-research", action="store_true")
    parser.add_argument("--apply-corrections", action="store_true")
    args = parser.parse_args()
    data, edits = prepare()
    print(json.dumps({"tables": counts(data), "catalogue_rows": sum(counts(data).values()), "cleanup": edits}, indent=2))
    if args.export_json:
        (DATA / "seed.json").write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if args.load:
        bootstrap(data)
    if args.apply_research:
        research, _ = prepare(include_corrections=False)
        print(json.dumps(merge_research(research), indent=2))
        print(json.dumps(apply_live(research, data), indent=2))
    elif args.apply_corrections:
        research, _ = prepare(include_corrections=False)
        print(json.dumps(apply_live(research, data), indent=2))

