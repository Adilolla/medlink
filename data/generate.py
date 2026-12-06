"""Generate replayable synthetic MedLink fixtures; no network or real data."""
from pathlib import Path
import csv, json
ROOT = Path(__file__).parent
SEED = ROOT / "seed"; SCENARIOS = ROOT / "scenarios"
def write(name, rows):
    with (SEED/name).open("w", newline="") as f:
        w=csv.DictWriter(f, fieldnames=rows[0].keys()); w.writeheader(); w.writerows(rows)
def main():
    SEED.mkdir(exist_ok=True); SCENARIOS.mkdir(exist_ok=True)
    write(Path("products.csv"), [{"productId":"VAC-FLU-DEMO","displayName":"Demo influenza vaccine","category":"VACCINE","requiresColdChain":"true"},{"productId":"MED-001","displayName":"Demo Medication A","category":"MEDICATION","requiresColdChain":"false"}])
    write(Path("patients.csv"), [{"patientId":"P-001","displayAlias":"Patient One","latitude":"37.0000","longitude":"-122.0000","maxTravelKm":"20","preferenceWindowStart":"2026-01-15T13:00:00Z","preferenceWindowEnd":"2026-01-15T18:00:00Z"}])
    write(Path("pharmacies.csv"), [{"pharmacyId":"NORTH","displayName":"North Pharmacy","latitude":"37.0100","longitude":"-122.0000","active":"true","offersVaccinations":"true"},{"pharmacyId":"CENTRAL","displayName":"Central Pharmacy","latitude":"37.0300","longitude":"-122.0000","active":"true","offersVaccinations":"true"},{"pharmacyId":"WEST","displayName":"West Pharmacy","latitude":"37.0500","longitude":"-122.0000","active":"true","offersVaccinations":"true"}])
    write(Path("inventory_lots.csv"), [{"lotId":"L-N-FLU","pharmacyId":"NORTH","productId":"VAC-FLU-DEMO","onHand":"2","reserved":"0","status":"AVAILABLE","expiresAt":"2026-02-14T00:00:00Z","lastUpdatedAt":"2026-01-15T13:00:00Z"},{"lotId":"L-N-MED","pharmacyId":"NORTH","productId":"MED-001","onHand":"2","reserved":"0","status":"AVAILABLE","expiresAt":"2026-02-14T00:00:00Z","lastUpdatedAt":"2026-01-15T13:00:00Z"},{"lotId":"L-C-FLU","pharmacyId":"CENTRAL","productId":"VAC-FLU-DEMO","onHand":"2","reserved":"0","status":"AVAILABLE","expiresAt":"2026-02-14T00:00:00Z","lastUpdatedAt":"2026-01-15T13:00:00Z"},{"lotId":"L-C-MED","pharmacyId":"CENTRAL","productId":"MED-001","onHand":"2","reserved":"0","status":"AVAILABLE","expiresAt":"2026-02-14T00:00:00Z","lastUpdatedAt":"2026-01-15T13:00:00Z"}])
    write(Path("appointment_slots.csv"), [{"slotId":"S-N-14","pharmacyId":"NORTH","startsAt":"2026-01-15T14:00:00Z","endsAt":"2026-01-15T14:15:00Z","capacity":"2","booked":"0","active":"true"},{"slotId":"S-C-15","pharmacyId":"CENTRAL","startsAt":"2026-01-15T15:00:00Z","endsAt":"2026-01-15T15:15:00Z","capacity":"2","booked":"0","active":"true"}])
    scenario={"scenarioId":"signature-001","demoClock":"2026-01-15T13:00:00Z","transcript":"Clinician: I am ordering the influenza vaccine for you. I am also prescribing one package of Demo Medication A.","orderId":"O-001","patientId":"P-001","orderItems":[{"itemId":"I-FLU","productId":"VAC-FLU-DEMO","quantity":1,"requiresAppointment":True},{"itemId":"I-MED","productId":"MED-001","quantity":1,"requiresAppointment":False}],"disruptionLotId":"L-N-FLU"}
    (SCENARIOS/"signature.json").write_text(json.dumps(scenario, indent=2)+"\n")
if __name__ == "__main__": main()
