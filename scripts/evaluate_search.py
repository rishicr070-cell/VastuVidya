"""Compare catalogue search modes on a fixed set of example questions."""
from statistics import mean

import httpx

CASES = [
    ("Rani ki Vav", {"Rani ki Vav"}),
    ("Harappan sanitation channels", {"Mohenjo-daro Drainage System", "Bailey Underground Drainage"}),
    ("What captured surface runoff at the Harappan castle?", {"Castle Runoff Collection"}),
    ("Underground channels at the Bailey", {"Bailey Underground Drainage"}),
    ("Which wells are hewn out of rock in Junagadh?", {"Adi Kadi Vav", "Navghan Kuvo"}),
    ("cotton restoration at Kallanai", {"Grand Anicut (Cotton restoration)"}),
    ("Who supplied Siri Fort with water?", {"Hauz-i-Alai (Hauz Khas Tank)"}),
    ("Which Delhi baoli has a sulphur spring?", {"Gandhak ki Baoli"}),
    ("Where is the circular stepwell near the Ashokan pillar?", {"Feroz Shah Kotla Baoli"}),
    ("What stored water for the city of Jaisalmer?", {"Gadsisar Lake"}),
    ("irrigation channels from Ramappa Lake", {"Ramappa Irrigation Canals"}),
    ("geometry of the Abhaneri stepwell", {"Chand Baori"}),
    ("rockcut vav", {"Adi Kadi Vav", "Navghan Kuvo"}),
    ("restored Kaveri weir", {"Kallanai (Grand Anicut)", "Grand Anicut (Cotton restoration)", "Grand Anicut (1840s remodelling)"}),
    ("a jhalra in the city of Jodhpur", {"Toorji ka Jhalra"}),
    ("water supply beside the dargah", {"Nizamuddin Baoli"}),
]


def evaluate():
    with httpx.Client(base_url="http://127.0.0.1:5173", timeout=15) as client:
        metrics = {}
        for mode in ("keyword","semantic"):
            ranks = []
            for query, expected in CASES:
                response = client.get("/api/structures",params={"q":query,"mode":mode,"limit":5})
                response.raise_for_status()
                names = [row["structure_name"] for row in response.json()["items"]]
                rank = next((index for index,name in enumerate(names,1) if name in expected),0)
                ranks.append(rank)
                print(f"{mode:8} | {rank or '—':>2} | {query}")
            metrics[mode] = (sum(rank > 0 for rank in ranks), sum(rank == 1 for rank in ranks), mean(1/rank if rank else 0 for rank in ranks))
        print("\nMode         Hit@5       Hit@1       MRR@5")
        for mode,(found, first, mrr) in metrics.items():
            print(f"{mode:10}   {found:2}/{len(CASES)}        {first:2}/{len(CASES)}       {mrr:.3f}")


if __name__ == "__main__":
    evaluate()

