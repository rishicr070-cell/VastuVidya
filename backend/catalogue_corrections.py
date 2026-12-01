"""Source corrections for the December heritage catalogue review."""

from collections import Counter

import psycopg

from .config import DATABASE_URL

SOURCES = {
    "royal": ("Indian Archaeology 1984–85: A Review, Royal Enclosure STR-4", "Archaeological Survey of India",
              "https://nmma.nic.in/nmma/NAS1/nmma_doc/IAR/Indian%20Archaeology%201984-85%20A%20Review.pdf#page=35"),
    "vitthala": ("Periodic Reporting Cycle 3: Group of Monuments at Hampi", "UNESCO World Heritage Centre",
                 "https://whc.unesco.org/document/217892#page=3"),
    "bhopal": ("District Census Handbook: Bhopal, Physical Features", "Census of India",
               "https://censusindia.gov.in/nada/index.php/catalog/686/download/2392/DH_2011_2327_PART_A_DCHB_BHOPAL.pdf#page=26"),
    "gates": ("Bhoj Wetland case study, R8174 final report", "A. Wanganeo / UK research archive",
              "https://assets.publishing.service.gov.uk/media/57a08c66ed915d3cfd00137c/R8174Wanganeofinal.pdf#page=6"),
    "intach": ("Hauz Khas Complex", "Indian National Trust for Art and Cultural Heritage",
               "https://artsandculture.google.com/story/hauz-khascomplex-indian-national-trust-for-art-and-cultural-heritage/1AVRRTKIvRMA8A"),
    "dhola-plan": ("Dholavira labelled site plan, January 2020", "Archaeological Survey of India / UNESCO",
                   "https://whc.unesco.org/document/189006"),
    "nath": ("Excavations at Rakhigarhi 1997–98 to 1999–2000, Chapter 5", "Amarendra Nath / Archaeological Survey of India",
             "https://www.rarebooksocietyofindia.org/book_archive/196174216674_10153813006761675.pdf#page=111"),
}
STRUCTURE_UPDATES = {
    14: {
        "structure_name": "Royal Enclosure Stepped Tank, Hampi",
        "construction_year": None,
        "year_certainty": "Date not securely documented",
        "summary": "The Royal Enclosure pushkarani is the square stepped tank identified as STR-4 by the Archaeological Survey of India. Dressed basalt blocks form five descending landings above a granite-paved floor.",
    },
    17: {
        "construction_year": None,
        "year_certainty": "Early 1300s",
        "summary": "Alauddin Khalji’s reservoir supplied Siri. INTACH dates construction to the early 1300s, while other catalogue sources give different years.",
    },
    18: {
        "construction_year": None,
        "year_certainty": "1350s",
        "summary": "INTACH dates Firuz Shah Tughlaq’s restoration of the tank’s water supply to the 1350s. The same account connects his reign to a madrasa beside the tank.",
    },
    30: {
        "construction_year": 1732,
        "year_certainty": "Reported by the Dausa district survey",
        "summary": "The Dausa district survey dates Bhandarej Baodi to 1732 and describes a five-storey stepwell with carvings of animals and birds.",
    },
}
VITTHALA = dict(structure_name="Vitthala Temple Pushkarani, Hampi", site_id=15, type_id=7,
                builder_id=None, construction_year=None, year_certainty="Date not securely documented",
                renovated_from=None, condition=None, image_key="tank",
                summary="The stepped tank of the Vitthala Temple complex has a central Vasantotsava pavilion, wells, and a network of water channels, as documented by UNESCO.")
FEATURE_UPDATE = {
    "feature_name": "Stepped basalt landings",
    "description": "ASI identifies dressed basalt blocks in the five descending landings and rectangular granite slabs at the bottom.",
}
EVIDENCE = (
    (14, "royal", "Overview",
     "ASI identifies this as STR-4 in the Royal Enclosure. Its excavation report records a square plan about 22 m on each side, a depth of 7 m, five landings, dressed basalt blocks, and granite paving at the bottom."),
    ("vitthala", "vitthala", "Overview", VITTHALA["summary"]),
    (45, "bhopal", "Later outlet",
     "The District Census Handbook dates the Bhadbhada Dam to 1965 and places it at the south-east corner of Bhojtal, controlling outflow to the Kaliasot River. It is documented as a later outlet-control work. Its physical relationship to the original embankment remains unconfirmed."),
    (45, "gates", "Outlet gates",
     "The lake-management study records the installation of 11 radial gates at Bhadbhada in 1963. This is separate from the 1965 construction date given in the district census handbook. The cited sources do not establish how the two dates relate."),
    (17, "intach", "Overview", STRUCTURE_UPDATES[17]["summary"]),
    (18, "intach", "Restoration chronology", STRUCTURE_UPDATES[18]["summary"]),
    (20, "dhola-plan", "Plan identification", "The Archaeological Survey of India plan labels the large reservoir east of the Castle as East Reservoir."),
    (21, "dhola-plan", "Reservoir labels", "The plan map marks five southern basins as SR1, SR2, SR3, SR4 and SR5. It shows them as a series south of the Castle."),
    (22, "dhola-plan", "Plan labels", "C1 is the water chute at the origin of the east–west storm-water drain. C7 identifies the Castle storm-water drain."),
    (23, "dhola-plan", "Precinct identification", "The plan distinguishes the Bailey from the Castle. B1, B2 and B3 identify the Bailey granary, bead workshop and north gate respectively. The drainage terminus is the reservoir in the western part of the Bailey."),
    (56, "nath", "RGR-1 public drain", "In RGR-1 squares N10–N12, the Period I public drain ran north–south along the mound’s natural slope. Excavators recorded one course of chamfered brick and paving made with fired brick fragments. The passage establishes orientation rather than a confirmed terminal outlet."),
)

# Each group combines related observations of the same structure and publication.
# Keep the original sentences and provenance while freeing rows for the new records.
COMBINED = (
    (8, 9), (10, 11, 12, 13), (14, 15, 16, 17),
    (18, 19), (20, 21, 22), (23, 24),
    (25, 26), (27, 28), (37, 38), (39, 40), (45, 46, 47), (132, 133, 134),
)


def revise(dataset, add):
    publications = {key: add(dataset["publication"], "publication_id", title=title, publisher=publisher, url=url)
                    for key, (title, publisher, url) in SOURCES.items()}
    by_id = {record["structure_id"]: record for record in dataset["water_structure"]}
    for key, changes in STRUCTURE_UPDATES.items():
        by_id[key].update(changes)
    vitthala = add(dataset["water_structure"], "structure_id", **VITTHALA)
    feature = next(row for row in dataset["engineering_feature"] if (row["structure_id"], row["feature_no"]) == (14, 1))
    feature.update(FEATURE_UPDATE)
    rows = {row["evidence_id"]: row for row in dataset["structure_evidence"]}
    for first, *others in COMBINED:
        item = rows[first]
        for key in others:
            old = rows.pop(key)
            if (old["structure_id"], old["publication_id"], old["status"]) != (item["structure_id"], item["publication_id"], item["status"]):
                raise ValueError("Cannot combine observations with different provenance.")
            item["observation"] += " " + old["observation"]
    dataset["structure_evidence"] = list(rows.values())
    for record, source, topic, observation in EVIDENCE:
        add(dataset["structure_evidence"], "evidence_id", structure_id=vitthala if record == "vitthala" else record,
            publication_id=publications[source], topic=topic, observation=observation, status="cited")


def apply_live(before, after):
    """Update only matching catalogue rows, preserving unrelated editorial work."""
    results = Counter()
    previous = {row["evidence_id"]: row for row in before["structure_evidence"]}
    revised = {row["evidence_id"]: row for row in after["structure_evidence"]}
    old_structures = {row["structure_id"]: row for row in before["water_structure"]}
    new_structures = {row["structure_id"]: row for row in after["water_structure"]}
    with psycopg.connect(DATABASE_URL) as conn:
        conn.execute("SELECT pg_advisory_xact_lock(19431)")
        publication_ids = dict(conn.execute("SELECT url, publication_id FROM publication"))
        for title, publisher, url in SOURCES.values():
            if url not in publication_ids:
                publication_ids[url] = conn.execute("""
                    INSERT INTO publication(title,publisher,url) VALUES(%s,%s,%s) RETURNING publication_id
                """, (title, publisher, url)).fetchone()[0]
                results["publications"] += 1
        sources = {row["publication_id"]: publication_ids[row["url"]] for row in after["publication"]}
        structure_ids = {}
        for key in {14, 17, 18, 30, 56} | {previous[group[0]]["structure_id"] for group in COMBINED}:
            old, new = old_structures[key], new_structures[key]
            match = conn.execute("""
                SELECT structure_id, structure_name, construction_year, year_certainty, summary FROM water_structure
                WHERE site_id=%s AND structure_name IN (%s,%s)
            """, (old["site_id"], old["structure_name"], new["structure_name"])).fetchall()
            if len(match) != 1:
                raise ValueError(f"Unable to uniquely match catalogue structure {old['structure_name']}.")
            live_id, *current = match[0]
            structure_ids[key] = live_id
            fields = ("structure_name", "construction_year", "year_certainty", "summary")
            if key not in STRUCTURE_UPDATES:
                continue
            old_values = [old[field] for field in fields]
            new_values = [new[field] for field in fields]
            if any(value not in (original, target) for value, original, target in zip(current, old_values, new_values)):
                raise ValueError(f"Editor changes require review for {old['structure_name']}.")
            if current != new_values:
                conn.execute("""
                    UPDATE water_structure SET structure_name=%s,construction_year=%s,year_certainty=%s,summary=%s
                    WHERE structure_id=%s
                """, (*new_values, live_id))
                results["structures_updated"] += 1
        for key in (20, 21, 22, 23):
            row = old_structures[key]
            structure_ids[key] = conn.execute("SELECT structure_id FROM water_structure WHERE site_id=%s AND structure_name=%s",
                                             (row["site_id"], row["structure_name"])).fetchone()[0]
        inserted = conn.execute("""
            INSERT INTO water_structure (structure_name,site_id,type_id,year_certainty,summary,image_key)
            VALUES (%(structure_name)s,%(site_id)s,%(type_id)s,%(year_certainty)s,%(summary)s,%(image_key)s)
            ON CONFLICT(site_id,structure_name) DO NOTHING RETURNING structure_id
        """, VITTHALA).fetchone()
        if inserted:
            results["structures_added"] += 1
        vitthala = next(key for key, row in new_structures.items() if row["structure_name"] == VITTHALA["structure_name"])
        structure_ids[vitthala] = (inserted or conn.execute("""
            SELECT structure_id FROM water_structure WHERE site_id=%(site_id)s AND structure_name=%(structure_name)s
        """, VITTHALA).fetchone())[0]
        results["features_updated"] = conn.execute("""
            UPDATE engineering_feature SET feature_name=%s,description=%s
            WHERE structure_id=%s AND feature_no=1 AND feature_name='Stepped granite sides'
        """, (FEATURE_UPDATE["feature_name"], FEATURE_UPDATE["description"], structure_ids[14])).rowcount

        for first, *others in COMBINED:
            item = previous[first]
            structure_id = structure_ids[item["structure_id"]]
            publication_id = sources[item["publication_id"]]
            same_source = dict(conn.execute("""
                SELECT topic, observation FROM structure_evidence
                WHERE structure_id=%s AND publication_id=%s AND status='cited'
            """, (structure_id, publication_id)))
            existing = same_source.get(item["topic"])
            if existing == revised[first]["observation"] and all(previous[key]["topic"] not in same_source for key in others):
                continue
            if existing != item["observation"] or any(same_source.get(previous[key]["topic"]) != previous[key]["observation"] for key in others):
                raise ValueError(f"Editor changes require review before combining evidence for structure {structure_id}.")
            conn.execute("""
                UPDATE structure_evidence SET observation=%s WHERE structure_id=%s AND publication_id=%s AND topic=%s
            """, (revised[first]["observation"], structure_id, publication_id, item["topic"]))
            results["observations_combined"] += conn.execute("""
                DELETE FROM structure_evidence WHERE structure_id=%s AND publication_id=%s AND topic=ANY(%s)
            """, (structure_id, publication_id, [previous[key]["topic"] for key in others])).rowcount
        for key in revised.keys() - previous.keys():
            row = revised[key]
            results["observations_added"] += conn.execute("""
                INSERT INTO structure_evidence(structure_id,publication_id,topic,observation,status)
                VALUES(%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING
            """, (structure_ids[row["structure_id"]], sources[row["publication_id"]],
                  row["topic"], row["observation"], row["status"])).rowcount
    return dict(results)
