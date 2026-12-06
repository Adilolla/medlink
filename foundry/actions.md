# Foundry Actions

Configure function-backed or equivalent supported Actions with server-side submission criteria and native permissions:

| Action | Required effect |
|---|---|
| `ApproveTreatmentOrder` | Validate draft and catalog; set order `APPROVED`, actor, timestamp. |
| `ReserveTreatment` | Re-read exact lots/slot; atomically increment holds/bookings and create reservation; enforce request key. |
| `QuarantineLot` | Set lot `QUARANTINED`; create disruption event. |
| `FlagAffectedReservations` | Mark active holds `DISRUPTED`, release once, set order `NEEDS_REBOOK`, preserve history. |
| `ApproveRecoveryReservation` | Patient-authorized exact-match rebooking with live revalidation. |
| `FulfillReservation` | Pharmacy operator validates non-quarantined/non-expired lots and exact quantities. |
| `ApproveReplenishment` | Distributor approval reserves supplier stock only; it does not increase pharmacy on-hand. |

All writes must be action-backed. Test repeated request keys, stale options, slot capacity, lot quarantine, and authorization in the enrolled environment.
