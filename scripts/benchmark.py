"""Small measured synthetic comparison; intentionally transparent, not a clinical claim."""
import json, sys
from datetime import datetime, timezone, timedelta
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parents[1] / "packages"))
from domain import *

def main():
    now = datetime(2026,1,15,13,tzinfo=timezone.utc)
    patient=Patient("P",37,-122,20,now,now+timedelta(hours=6))
    pharmacies=[Pharmacy("N", "North",37.01,-122,True,True),Pharmacy("C","Central",37.03,-122,True,True)]
    successes=0; baseline=0; distances=[]
    for i in range(20):
        order=TreatmentOrder(f"O-{i}","P","CL",[OrderItem(f"I-{i}","MED",1,False)])
        approve_order(order,"CL",{"MED":Product("MED","Demo")})
        lots=[InventoryLot(f"N-{i}","N","MED",1 if i<10 else 0,0,Status.AVAILABLE,now+timedelta(days=5),now),InventoryLot(f"C-{i}","C","MED",1,0,Status.AVAILABLE,now+timedelta(days=5),now)]
        options=rank_matches(order,patient,pharmacies,lots,[],now)
        if options:
            successes += 1; distances.append(options[0].distance_km)
        if lots[0].on_hand > lots[0].reserved: baseline += 1
    result={"orders":20,"medlink_exact_match_success":successes,"nearest_only_baseline_success":baseline,"mean_distance_km":round(sum(distances)/len(distances),3),"synthetic_only":True,"caveat":"small deterministic fixture; not a real-world outcome"}
    print(json.dumps(result, indent=2))
if __name__ == "__main__": main()
