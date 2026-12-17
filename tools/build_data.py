"""Builds the ReturnWitness sample data. Everything here is made up.

Run from the project folder:  python3 tools/build_data.py

The answers to the unseen returns are not in this file. They are in answers_SECRET/,
which only the data and testing member should open.
"""
import json
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
IST = "+05:30"
# Nothing in the past data may be known after this moment (just before the live demo note).
CUTOFF = datetime(2026, 12, 17, 9, 0)

# sku: (name, standard packed weight in grams, serial prefix)
PRODUCTS = {
    "VA14": ("Veltro A14 5G phone", 480, "VA14"),
    "VTB8": ("Veltro Tab 8 tablet", 690, "VTB8"),
    "VBUD": ("Veltro Buds Pro earbuds", 140, "VBUD"),
    "NPB2": ("Nuvo 20000 mAh power bank", 460, "NPB2"),
    "OSW2": ("Orbi S2 smartwatch", 210, "OSW2"),
    "KTRM": ("Kiva beard trimmer", 330, "KTRM"),
    "KDRY": ("Kiva hair dryer", 620, "KDRY"),
}


def iso(t):
    return t.strftime("%Y-%m-%dT%H:%M:00") + IST


def make(cid, hub_at, customer, area, sku, table, packed_g, van, hub, hub_g, reason,
         pickup_note, inspection, seal="same", serial="same", packed_on=None,
         checked_on=None, decision=None, outcome=None):
    """Turn one hand-written row into a full return record.

    seal:   "same", "changed", or "missing" (pickup seal was never written down)
    serial: "same", "pending" (not inspected yet), or the different serial received
    """
    name, standard_g, prefix = PRODUCTS[sku]
    n = int(cid.split("-")[1]) + {"R": 0, "U": 500, "F": 800}[cid[0]]
    hub_t = datetime.strptime("2026-" + hub_at, "%Y-%m-%d %H:%M")
    packed_t = (datetime.strptime("2026-" + packed_on, "%Y-%m-%d").replace(hour=11, minute=n % 60)
                if packed_on else (hub_t - timedelta(days=9)).replace(hour=11, minute=n % 60))
    checked_t = (datetime.strptime("2026-" + checked_on, "%Y-%m-%d %H:%M") if checked_on
                 else (hub_t + timedelta(days=1)).replace(hour=14, minute=(n * 7) % 60))
    shipped = f"{prefix}-{(n * 7919) % 900000 + 100000}"
    seal_no = f"S{(n * 4271) % 90000 + 10000}"
    record = {
        "case_id": cid,
        "order_id": f"NS-{21000 + n * 13}",
        "customer": customer,
        "area": area,
        "product": name,
        "sku": sku,
        "standard_weight_g": standard_g,
        "customer_reason": reason,
        "journey": {
            "packed": {"at": iso(packed_t), "table": table, "weight_g": packed_g},
            "delivered": {"at": iso((packed_t + timedelta(days=2)).replace(hour=16)), "otp_confirmed": True},
            "picked_up": {"at": iso(hub_t - timedelta(hours=5)), "van": van,
                          "seal_no": None if seal == "missing" else seal_no, "note": pickup_note},
            "hub": {"at": iso(hub_t), "name": hub, "weight_g": hub_g,
                    "seal_no": f"S{(n * 6733) % 90000 + 10000}" if seal == "changed" else seal_no},
            "warehouse": {"at": None if serial == "pending" else iso(checked_t),
                          "serial_shipped": shipped,
                          "serial_received": None if serial == "pending" else (shipped if serial == "same" else serial),
                          "inspection_note": inspection},
        },
    }
    if decision:
        status, cause, why, evidence = decision
        decided = checked_t + timedelta(hours=2)
        record["decision"] = {"at": iso(decided), "by": "returns desk", "status": status,
                              "cause": cause, "why": why, "evidence_used": evidence}
        record["outcome"] = None
        if outcome:
            days, final_status, final_cause, how = outcome
            known_at = decided + timedelta(days=days)
            if known_at < CUTOFF:  # otherwise the case is still open
                record["outcome"] = {"at": iso(known_at), "status": final_status,
                                     "cause": final_cause, "how_we_know": how}
    return record


H3, H7, H9 = "Hub 3", "Hub 7", "Hub 9"
T1, T2, T3 = "Table 1", "Table 2", "Table 3"


def fine(why, *evidence):
    """A normal return that was accepted and stayed accepted."""
    return dict(decision=("genuine", "none", why, list(evidence)),
                outcome=(3, "genuine", "none", "Refund paid, item restocked. No later complaint."))


PAST = [
    make("R-095", "11-03 18:10", "Ananya Rao", "Kukatpally", "VBUD", T1, 141, "Van 4", H3, 139,
         "Left earbud has lower volume.", "Box sealed. Customer handed it over at the gate.",
         "Both buds and case present. Left bud is faint, confirmed on test phone.",
         **fine("Fault confirmed, serial and weight match.", "serial", "hub_weight:Hub 3")),
    make("R-096", "11-04 19:25", "Nikhil Bansal", "Gachibowli", "VA14", T3, 482, "Van 8", H9, 476,
         "Phone not switching on.", "Sealed box. Customer in a hurry.",
         "Phone is dead and screen is cracked under the film. Serial is not ours for this order.",
         serial="VA14-300417",
         decision=("suspicious", "customer", "Returned phone has a different serial number.", ["serial", "inspection"]),
         outcome=(8, "suspicious", "customer", "Customer agreed it was an old phone. Old phone sent back, no refund.")),
    make("R-097", "11-05 17:40", "Imran Sheikh", "Uppal", "NPB2", T1, 461, "Van 6", H7, 459,
         "Bought two by mistake.", "Unopened.", "Unopened, shrink wrap intact.",
         **fine("Unopened and weight matches.", "hub_weight:Hub 7", "inspection")),
    make("R-098", "11-06 20:05", "Lakshmi Devi", "Miyapur", "VA14", T1, 479, "Van 12", H3, 338,
         "Screen has a yellow tint.", "Box full and sealed, customer showed me charger and phone.",
         "Phone present, serial matches. Charger and cable missing. Tape on the side looks newer than the rest.",
         seal="changed",
         decision=("suspicious", "customer", "Charger and cable missing, box is 141 g light.", ["hub_weight:Hub 3", "inspection"]),
         outcome=(9, "genuine", "courier", "Pickup seal and hub seal numbers were different. Courier accepted the claim and paid.")),
    make("R-099", "11-07 16:30", "Joseph Mathew", "Secunderabad", "OSW2", T2, 211, "Van 8", H9, 210,
         "Strap colour looks different from the photo.", "Sealed.", "Like new, strap unworn.",
         **fine("Unused, serial and weight match.", "serial", "inspection")),
    make("R-100", "11-09 18:50", "Pooja Agarwal", "Banjara Hills", "KDRY", T3, 622, "Van 4", H3, 618,
         "Did not like it.", "Customer said used once only.",
         "Hair in the filter, cord has wear, smells burnt. Serial matches.",
         decision=("suspicious", "customer", "Item was clearly used many times before return.", ["inspection"]),
         outcome=(4, "suspicious", "customer", "Customer accepted a partial refund for a used item.")),
    make("R-101", "11-10 17:15", "Sneha Reddy", "LB Nagar", "KTRM", T1, 331, "Van 6", H7, 333,
         "Gift, he already has one.", "Not opened.", "Unopened.",
         **fine("Unopened and weight matches.", "hub_weight:Hub 7", "inspection")),
    make("R-102", "11-11 20:20", "Arjun Nair", "Miyapur", "VTB8", T3, 691, "Van 12", H3, 548,
         "Tablet heats up while charging.", "All items inside, sealed in front of customer.",
         "Tablet present, serial matches. Adapter and cover missing. Two layers of tape on the bottom.",
         seal="changed",
         decision=("unclear", "unknown", "Adapter missing but customer says everything was inside.", ["hub_weight:Hub 3", "inspection"]),
         outcome=(6, "genuine", "courier", "Seal was changed between pickup and hub. Courier paid for the adapter and cover.")),
    make("R-103", "11-12 18:35", "Tanya Mehra", "Kondapur", "VA14", T1, 480, "Van 6", H7, 471,
         "Camera is blurry.", "Sealed box, normal.",
         "This is a display dummy with a metal plate inside, not a phone. No serial on it.",
         serial="NONE-DUMMY",
         decision=("suspicious", "customer", "A dummy phone was returned.", ["serial", "inspection"]),
         outcome=(10, "suspicious", "customer", "Delivery video shows a working phone being opened. Refund refused.")),
    make("R-104", "11-13 17:05", "Fatima Begum", "Tolichowki", "VBUD", T2, 140, "Van 8", H9, 141,
         "Does not fit my ears.", "Sealed.", "Clean, tips unused. All parts present.",
         **fine("All parts present, serial matches.", "serial", "inspection")),
    make("R-105", "11-14 19:55", "Rohit Verma", "Nizampet", "VA14", T3, 483, "Van 12", H3, 352,
         "Battery drains fast.", "Phone, charger, cable checked and sealed.",
         "Phone present, serial matches. No charger in the box. Seal sticker is not the pickup one.",
         seal="changed",
         decision=("genuine", "courier", "Seal was changed after pickup, same as earlier cases with this van.", ["seal", "hub_weight:Hub 3"]),
         outcome=(5, "genuine", "courier", "Courier accepted the claim.")),
    make("R-106", "11-16 18:00", "Divya Teja", "Uppal", "KDRY", T1, 619, "Van 6", H7, 621,
         "Plug does not fit my socket.", "Sealed.", "Unused, all parts present.",
         **fine("Unused and weight matches.", "hub_weight:Hub 7", "inspection")),
    make("R-107", "11-17 20:40", "Kiran Kumar", "Bachupally", "VA14", T1, 481, "Van 4", H3, 389,
         "Speaker crackles.", "Raining heavily, finished pickup quickly.",
         "Phone present, serial matches. Charger not in box. Carton is damp and torn at one corner.",
         seal="missing",
         decision=("unclear", "unknown", "Charger missing, but the pickup seal was never written down and the carton was torn.",
                   ["hub_weight:Hub 3", "seal", "inspection"]),
         outcome=(7, "unclear", "unknown", "Could not prove where the charger was lost. Cost shared with the courier.")),
    make("R-108", "11-18 16:45", "Meera Iyer", "Begumpet", "OSW2", T3, 209, "Van 8", H9, 211,
         "Wanted the bigger size.", "Sealed.", "Unused.",
         **fine("Unused, serial matches.", "serial", "inspection")),
    make("R-109", "11-20 18:25", "Rakesh Goud", "Kompally", "VA14", T1, 478, "Van 4", H3, 480,
         "Phone hangs a lot.", "Sealed.",
         "Same model but older unit, scratches near the port. Serial belongs to order NS-20418 that we delivered in August to another customer.",
         serial="VA14-118254",
         decision=("suspicious", "customer", "Serial belongs to a phone sold to someone else in August.", ["serial", "inspection"]),
         outcome=(9, "suspicious", "customer", "Customer said a cousin gave him the old phone. Refund refused.")),
    make("R-110", "11-21 17:50", "Swathi Naidu", "Ameerpet", "VA14", T2, 398, "Van 8", H9, 397,
         "Charger was not in the box when I opened it.", "Customer upset, says charger never came.",
         "Phone present, serial matches. No charger.",
         decision=("suspicious", "customer", "Charger missing from the returned box.", ["hub_weight:Hub 9", "inspection"]),
         outcome=(6, "genuine", "warehouse", "Box was already 82 g light when it left Table 2. We never packed the charger.")),
    make("R-111", "11-23 18:15", "Harish Chandra", "Nagole", "VA14", T2, 399, "Van 6", H7, 400,
         "No charger inside, please replace.", "Box opened neatly, customer says charger missing.",
         "Phone present, serial matches. Charger slot is empty and the plastic there is still flat, never pressed.",
         decision=("unclear", "unknown", "Charger missing. Customer says it never came.", ["hub_weight:Hub 7", "inspection"]),
         outcome=(4, "genuine", "warehouse", "Packed weight shows the charger was left out at Table 2.")),
    make("R-112", "11-24 17:20", "Geeta Sharma", "Madhapur", "KTRM", T1, 329, "Van 4", H3, 330,
         "Changed my mind.", "Sealed.", "Unopened.",
         **fine("Unopened and weight matches.", "hub_weight:Hub 3", "inspection")),
    make("R-113", "11-25 19:10", "Sameer Khan", "Manikonda", "VA14", T2, 397, "Van 12", H3, 396,
         "Charger missing.", "Sealed, customer says charger was never there.",
         "Phone present, serial matches. No charger.",
         decision=("genuine", "warehouse", "Packed weight was already 83 g light at Table 2.", ["packed_weight:Table 2", "inspection"]),
         outcome=(2, "genuine", "warehouse", "Charger sent to customer with an apology.")),
    make("R-114", "11-26 18:30", "Bhavana Patil", "Begumpet", "VA14", T2, 400, "Van 8", H9, 398,
         "Phone is fine but charger did not come, want refund.", "Sealed.",
         "Phone present, serial matches, hardly used. No charger.",
         decision=("genuine", "warehouse", "Same pattern as the other Table 2 boxes from that week.", ["packed_weight:Table 2"]),
         outcome=(2, "genuine", "warehouse", "Refund paid in full.")),
    make("R-115", "11-29 17:35", "Vikram Joshi", "Jubilee Hills", "OSW2", T3, 212, "Van 8", H9, 207,
         "Watch stopped syncing.", "Sealed.",
         "Copy of the Orbi watch. Logo font is wrong and there is no serial on the back.",
         serial="NONE-COPY",
         decision=("suspicious", "customer", "A copy was returned instead of our watch.", ["serial", "inspection"]),
         outcome=(8, "suspicious", "customer", "Customer stopped replying after we sent photos.")),
    make("R-116", "12-01 18:05", "Revathi Krishnan", "Uppal", "NPB2", T1, 462, "Van 6", H7, 460,
         "Too heavy to carry.", "Sealed.", "Light use, works, all parts present.",
         **fine("Works, serial and weight match.", "serial", "hub_weight:Hub 7")),
    make("R-117", "12-05 17:25", "Daniel Prakash", "Kukatpally", "VBUD", T2, 139, "Van 4", H3, 141,
         "Case does not charge.", "Sealed.", "Charging fault confirmed. All parts present.",
         **fine("Fault confirmed, serial matches.", "serial", "inspection")),
    # The three returns the live demo reopens.
    make("R-118", "12-08 18:40", "Asha Kulkarni", "Uppal", "VA14", T1, 481, "Van 6", H7, 279,
         "Network keeps dropping.", "Sealed. Customer packed everything while I waited.",
         "Phone present and serial matches. Did not count accessories, shift was ending.",
         decision=("suspicious", "customer", "Hub 7 recorded the parcel 202 g lighter than packed. Accessories are probably missing.",
                   ["hub_weight:Hub 7"])),
    make("R-119", "12-08 19:05", "Naveen Chowdary", "Miyapur", "KDRY", T3, 621, "Van 12", H3, 619,
         "Too noisy.", "Sealed.", "Used once or twice, clean. All parts present.",
         **fine("All parts present, weight matches.", "hub_weight:Hub 3", "inspection")),
    make("R-120", "12-09 17:30", "Ritika Saxena", "Hitech City", "VA14", T1, 479, "Van 8", H9, 481,
         "Not happy with the camera.", "Sealed.",
         "Back cover is a different shade. Serial does not match this order.",
         serial="VA14-562903",
         decision=("suspicious", "customer", "Returned phone has a different serial number.", ["serial", "inspection"]),
         outcome=(4, "suspicious", "customer", "Phone was from another shop. Sent back to customer, refund refused.")),
    make("R-121", "12-10 18:20", "Mohammed Irfan", "Nagole", "NPB2", T3, 462, "Van 6", H7, 263,
         "Stops charging at 60 percent.", "Box heavy, sealed.",
         "Power bank present, serial matches. Cable pouch not checked separately.",
         decision=("suspicious", "customer", "Hub 7 recorded the parcel 199 g lighter than packed.", ["hub_weight:Hub 7"])),
    make("R-122", "12-10 16:55", "Sunita Pillai", "Secunderabad", "KTRM", T2, 330, "Van 8", H9, 328,
         "Blade pulls hair.", "Sealed.", "Used, blade is dull from the factory. All parts present.",
         **fine("Fault confirmed, serial matches.", "serial", "inspection")),
    make("R-123", "12-11 18:45", "Aditya Rathod", "Banjara Hills", "OSW2", T1, 210, "Van 4", H3, 208,
         "Not needed any more.", "Customer said never worn.",
         "Strap is stretched and there is sweat staining. Step count on the watch shows 41 days of use.",
         decision=("suspicious", "customer", "Worn for weeks and returned as unused.", ["inspection"]),
         outcome=(3, "suspicious", "customer", "Customer accepted a partial refund.")),
    make("R-124", "12-11 19:15", "Varun Malhotra", "LB Nagar", "VA14", T1, 482, "Van 6", H7, 281,
         "Phone restarts by itself.", "Sealed box.",
         "Phone present but serial is different from the one we shipped. Accessories not counted.",
         serial="VA14-447710",
         decision=("suspicious", "customer", "Hub 7 recorded the parcel 201 g light, and the serial number does not match.",
                   ["hub_weight:Hub 7", "serial"])),
    make("R-125", "12-11 17:00", "Priya Menon", "Begumpet", "VTB8", T3, 689, "Van 8", H9, 691,
         "Ordered the wrong storage size.", "Unopened.", "Unopened.",
         **fine("Unopened and weight matches.", "hub_weight:Hub 9", "inspection")),
    make("R-126", "12-12 18:10", "Charan Teja", "Nizampet", "VA14", T3, 480, "Van 12", H3, 478,
         "Found it cheaper.", "Sealed, checked phone and charger.", "Barely used. Phone, charger and cable present.",
         **fine("Everything present, seal and weight match.", "seal", "hub_weight:Hub 3")),
    make("R-127", "12-12 19:30", "Kavitha Raman", "Hitech City", "VBUD", T1, 141, "Van 8", H9, 119,
         "Sound is bad.", "Sealed.",
         "Case present and serial matches, but both earbuds are missing. Two coins wrapped in tissue inside.",
         decision=("suspicious", "customer", "Earbuds were replaced with coins and the seal was not touched.", ["inspection", "seal", "hub_weight:Hub 9"]),
         outcome=(3, "suspicious", "customer", "Customer sent the earbuds back after seeing our photos.")),
    make("R-128", "12-13 17:45", "Salman Qureshi", "Kukatpally", "KDRY", T1, 618, "Van 4", H3, 620,
         "Wife did not like the colour.", "Sealed.", "Unused.",
         **fine("Unused and weight matches.", "hub_weight:Hub 3", "inspection")),
    make("R-129", "12-13 18:20", "Deepika Rao", "Madhapur", "OSW2", T3, 210, "Van 8", H9, 211,
         "I ordered black, got pink.", "Sealed.",
         "Pink watch, unused. Serial matches the one we shipped, so the wrong colour was picked here.",
         decision=("genuine", "warehouse", "Serial matches, so we packed the wrong colour.", ["serial", "inspection"]),
         outcome=(1, "genuine", "warehouse", "Black watch sent the next day.")),
    make("R-130", "12-14 17:10", "Srinivas Murthy", "Miyapur", "NPB2", T2, 459, "Van 12", H3, 461,
         "Getting two, need only one.", "Sealed.", "Unopened.",
         **fine("Unopened and weight matches.", "hub_weight:Hub 3", "inspection")),
    make("R-131", "12-14 18:55", "Gaurav Bhatia", "Gachibowli", "VA14", T3, 481, "Van 8", H9, 475,
         "Phone is dead.", "Sealed.",
         "Dead phone with a cracked screen under the film. Looks familiar.",
         serial="VA14-300417",
         decision=("suspicious", "customer", "Serial does not match this order.", ["serial", "inspection"]),
         outcome=(1, "suspicious", "customer", "Same dead phone we sent back in case R-096, now from a different account.")),
    make("R-132", "12-15 19:40", "Nandini Hegde", "Bachupally", "VTB8", T1, 690, "Van 4", H3, 611,
         "Touch not working on one side.", "Forgot to note the seal, sorry.",
         "Tablet present, serial matches, touch fault confirmed. Cover missing.",
         seal="missing",
         decision=("unclear", "unknown", "Cover missing and no pickup seal to check.", ["hub_weight:Hub 3", "seal"]),
         outcome=(1, "unclear", "unknown", "Fault refunded. Cover cost not charged to anyone.")),
    make("R-133", "12-15 16:35", "Thomas George", "Secunderabad", "KTRM", T3, 331, "Van 8", H9, 332,
         "Received as a gift twice.", "Sealed.", "Unopened.",
         **fine("Unopened and weight matches.", "hub_weight:Hub 9", "inspection")),
    make("R-134", "12-15 18:05", "Ayesha Siddiqui", "Manikonda", "VBUD", T2, 140, "Van 4", H3, 138,
         "Connection drops on calls.", "Sealed.", "All parts present. Drops on our test phone too.",
         **fine("Fault confirmed, serial matches.", "serial", "inspection")),
]


def note(nid, at, author, text):
    return {"note_id": nid, "at": f"2026-{at}:00{IST}", "author": author, "text": text}


NOTES = [
    note("N-01", "11-05T09:30", "Packing supervisor", "Diwali rush this week. Extra evening shift on Tables 1 and 3."),
    note("N-02", "11-09T10:15", "Hub 9 manager", "CCTV at Hub 9 gate was down from 7 to 9 November. Working now."),
    note("N-03", "11-12T09:00", "Packing supervisor", "Two temporary staff start on Table 2 today, regular team is on leave."),
    note("N-04", "11-15T18:40", "Returns desk", "Third box from Van 12 with a changed seal. Customers are saying everything was inside at pickup. Raised with courier."),
    note("N-05", "11-18T08:50", "Hub 3 manager", "Heavy rain last evening, some cartons got wet. Torn cartons are kept on the side rack."),
    note("N-06", "11-20T10:05", "Packing supervisor",
         "Table 2 pe naye log charger daalna bhool rahe the, 12 se 19 November tak. Aaj se checklist lagayi hai, ab theek hai."),
    note("N-07", "11-20T17:30", "Courier account manager", "Driver on Van 12 has been removed. New driver from 21 November. We accept the open claims."),
    note("N-08", "11-25T11:20", "Maintenance", "Hub 3 scale checked with test weights. Correct to within 2 g."),
    note("N-09", "11-28T16:10", "Returns desk", "All old Table 2 charger complaints closed. Chargers sent to customers."),
    note("N-10", "12-02T12:00", "Maintenance", "Hub 9 scale checked with test weights. Correct to within 3 g."),
    note("N-11", "12-03T08:20", "Hub 7 manager", "Power cut at Hub 7 last night, came back with a surge. Printer and lights restarted, work is normal."),
    note("N-12", "12-07T15:45", "Packing supervisor", "Label printer on Table 3 is printing faintly. Ribbon changed."),
    note("N-13", "12-10T18:00", "Returns desk", "Short of inspectors this week. Some phones are only being checked for serial number, not accessories."),
    note("N-14", "12-12T09:40", "Hub 9 manager", "New gate timing at Hub 9, last van in by 8 pm."),
    note("N-15", "12-15T17:15", "Returns desk", "Same dead Veltro phone has come back from two different accounts. Please always check old serial numbers."),
]

# Not loaded into memory beforehand. Someone types this in during the demo.
LIVE_NOTE = note("L-01", "12-17T09:10", "Maintenance",
                 "Hub 7 weighing scale replaced yesterday evening. The old one was reading about 200 g low since 3 December. "
                 "Our 1 kg test weight showed 800 g on it.")

UNSEEN = [
    make("U-01", "12-09 18:30", "Pranav Desai", "Uppal", "KDRY", T3, 620, "Van 6", H7, 415,
         "Switch is loose.", "Sealed, customer packed it properly.",
         "Dryer present, serial matches, loose switch confirmed. Nozzle not checked."),
    make("U-02", "12-14 18:15", "Shalini Gupta", "Nagole", "VTB8", T1, 692, "Van 6", H7, 497,
         "Screen flickers.", "Box full, sealed.",
         "Tablet present and serial matches. Flicker confirmed. Did not list accessories."),
    make("U-03", "12-17 14:20", "Manish Tandon", "LB Nagar", "VA14", T1, 480, "Van 6", H7, 271,
         "Do not like the phone.", "Sealed.",
         "Phone present, serial matches. Charger, cable and case are not in the box. Seal was not broken.",
         checked_on="12-17 18:10"),
    make("U-04", "12-12 18:50", "Ishita Kapoor", "Uppal", "VA14", T3, 479, "Van 6", H7, 281,
         "Too slow.", "Sealed.", "Serial is different from the one we shipped. Corner is dented.",
         serial="VA14-338206"),
    make("U-05", "12-10 17:15", "Padma Venkatesh", "Ameerpet", "VA14", T2, 398, "Van 8", H9, 399,
         "There was no charger in my box. I was travelling so returning late.", "Customer says charger never came.",
         "Phone present, serial matches. No charger.", packed_on="11-18"),
    make("U-06", "12-13 17:55", "Karthik Subramaniam", "Begumpet", "VA14", T2, 481, "Van 8", H9, 397,
         "Charger was missing.", "Sealed.", "Phone present, serial matches. No charger. Seal was not broken.",
         packed_on="12-04"),
    make("U-07", "12-16 19:20", "Zoya Ansari", "Kukatpally", "VTB8", T3, 690, "Van 5", H3, 531,
         "Battery swells slightly.", "Tablet, adapter and cover checked with customer, then sealed.",
         "Tablet present, serial matches. Adapter and cover missing. Fresh tape over the old tape.", seal="changed"),
    make("U-08", "12-16 18:00", "Lokesh Yadav", "Nizampet", "VA14", T1, 482, "Van 12", H3, 480,
         "Camera not good.", "Sealed.", "Back cover is a different shade. Serial does not match this order.",
         serial="VA14-562903"),
    make("U-09", "12-16 17:10", "Elizabeth Varghese", "Secunderabad", "OSW2", T2, 209, "Van 8", H9, 210,
         "Too small for my wrist.", "Sealed.", "Unused, all parts present."),
    make("U-10", "12-16 20:05", "Farooq Ahmed", "Bachupally", "NPB2", T3, 461, "Van 4", H3, None,
         "Not charging my laptop.", "Phone battery died, could not note the seal.",
         "Waiting for inspection.", seal="missing", serial="pending"),
]


# Written after the agent's rules were final, committed, and only then scored. Once.
FRESH = [
    make("F-01", "12-05 17:40", "Harish Menon", "LB Nagar", "KTRM", T1, 331, "Van 6", H7, 129,
         "Motor makes a loud noise.", "Sealed box.",
         "Trimmer present, serial matches, noise confirmed. Comb not checked."),
    make("F-02", "12-11 18:05", "Deepika Reddy", "Uppal", "VTB8", T2, 689, "Van 6", H7, 491,
         "Speaker crackles.", "Customer taped it in front of me.",
         "Tablet present, serial matches. Crackle confirmed. Box contents not listed."),
    make("F-03", "12-15 19:10", "Sameer Qadri", "Nagole", "NPB2", T3, 460, "Van 6", H7, 259,
         "Bought the wrong size.", "Sealed.", "Power bank present, serial matches. Works."),
    make("F-04", "12-10 18:40", "Rohit Agarwal", "Uppal", "VA14", T1, 481, "Van 6", H7, 196,
         "Found a better price.", "Sealed.",
         "Phone present, serial matches. No charger in the box. Seal was not broken."),
    make("F-05", "12-01 18:00", "Meena Pillai", "LB Nagar", "VA14", T3, 479, "Van 6", H7, 396,
         "Heats up.", "Sealed.", "Phone present, serial matches. No charger in the box. Seal was not broken."),
    make("F-06", "12-14 17:30", "Vivek Chandra", "Ameerpet", "VBUD", T2, 141, "Van 8", H9, 140,
         "Poor sound.", "Small box, sealed.", "Earbuds look older. Serial does not match this order.",
         serial="VBUD-614852"),
    make("F-07", "12-15 18:20", "Sneha Kulkarni", "Miyapur", "VA14", T1, 480, "Van 12", H3, 397,
         "Signal is weak.", "Phone and charger seen, then sealed.",
         "Phone present, serial matches. No charger. Seal sticker is not the one from pickup.", seal="changed"),
    make("F-08", "12-12 16:50", "Reuben Mathew", "Kukatpally", "KDRY", T3, 621, "Van 5", H3, 619,
         "Got one as a gift already.", "Sealed.", "Unused, all parts present."),
    make("F-09", "12-06 17:25", "Aisha Begum", "Miyapur", "VA14", T2, 397, "Van 4", H3, 398,
         "No charger in the box.", "Customer says it came like this.",
         "Phone present, serial matches. No charger.", packed_on="11-16"),
    make("F-10", "12-15 17:45", "Naveen Goud", "Begumpet", "VTB8", T1, 690, "Van 8", H9, 612,
         "Touch does not respond.", "Raining, seal number not noted.",
         "Tablet present, serial matches. Adapter missing.", seal="missing"),
]


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("wrote", path.relative_to(ROOT))


if __name__ == "__main__":
    save(ROOT / "data/past_returns.json", PAST)
    save(ROOT / "data/notes.json", NOTES)
    save(ROOT / "data/live_demo_note.json", LIVE_NOTE)
    save(ROOT / "data/unseen_returns.json", UNSEEN)
    save(ROOT / "data/fresh_returns.json", FRESH)
