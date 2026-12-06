# Foundry Ontology specification

Create these object types with synthetic string primary keys: `Patient`, `Clinician`, `Consultation`, `TreatmentOrder`, `TreatmentItem`, `Product`, `Pharmacy`, `InventoryLot`, `AppointmentSlot`, `Reservation`, `ReservationLine`, `Disruption`, `SupplierStock`, `Replenishment`, and `AuditEvent`.

Minimum properties and relationships are defined in the handoff and mirrored by `data/seed/*.csv`. Use ISO-8601 UTC timestamps. Configure editable object types for operational state and links: Patient→Consultation→TreatmentOrder→TreatmentItem→Product; Pharmacy→InventoryLot→Product; Pharmacy→AppointmentSlot; Order→Reservation→ReservationLine→InventoryLot; Reservation→AppointmentSlot; Disruption→InventoryLot; Replenishment→SupplierStock and Pharmacy.

Do not claim these objects exist until created and verified in the target enrollment. Use Pipeline Builder for CSV ingestion and inspect a sample patient in Object Explorer.
