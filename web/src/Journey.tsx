import type { Cause, ReturnCase } from "./types";
import { day } from "./words";

/** The five steps the parcel went through, with what was recorded at each one. */
export function Journey({ item, cause }: { item: ReturnCase; cause: Cause | null }) {
  const { packed, delivered, picked_up, hub, warehouse } = item.journey;
  const change = hub.weight_g === null ? null : hub.weight_g - packed.weight_g;
  const bigChange = change !== null && Math.abs(change) > 40;
  const scaleWrong = cause === "scale_error" && bigChange;
  const shortPacked = item.standard_weight_g - packed.weight_g > 40;
  const sealChanged = picked_up.seal_no !== null && picked_up.seal_no !== hub.seal_no;
  const serialWrong = warehouse.serial_received !== null && warehouse.serial_received !== warehouse.serial_shipped;

  return (
    <ol className="journey">
      <li className={shortPacked ? "flag" : ""}>
        <h3>{packed.table}</h3>
        <p className="when">Packed {day(packed.at)}</p>
        <p className="weight">{packed.weight_g} g</p>
        <p>{shortPacked ? `${item.standard_weight_g - packed.weight_g} g under a complete box` : "Complete box"}</p>
      </li>
      <li>
        <h3>Customer</h3>
        <p className="when">Delivered {day(delivered.at)}</p>
        <p>Code confirmed at the door</p>
      </li>
      <li className={picked_up.seal_no === null ? "flag" : ""}>
        <h3>{picked_up.van}</h3>
        <p className="when">Picked up {day(picked_up.at)}</p>
        <p>{picked_up.seal_no ? `Seal ${picked_up.seal_no}` : "Seal not written down"}</p>
        <p className="said">{picked_up.note}</p>
      </li>
      <li className={scaleWrong ? "flag wrong-scale" : bigChange || sealChanged || change === null ? "flag" : ""}>
        <h3>{hub.name}</h3>
        <p className="when">Weighed {day(hub.at)}</p>
        <p className="weight">{hub.weight_g === null ? "No weight" : `${hub.weight_g} g`}</p>
        {scaleWrong ? <p><strong>The scale was wrong</strong></p>
          : change !== null && <p>{change === 0 ? "Same as packed" : `${Math.abs(change)} g ${change < 0 ? "lighter" : "heavier"}`}</p>}
        {sealChanged && <p><strong>Seal changed to {hub.seal_no}</strong></p>}
      </li>
      <li className={serialWrong ? "flag" : ""}>
        <h3>Warehouse</h3>
        <p className="when">{warehouse.at ? `Checked ${day(warehouse.at)}` : "Not checked yet"}</p>
        <p>{serialWrong ? <strong>Serial number does not match</strong>
          : warehouse.serial_received ? "Serial number matches" : "Serial number not read yet"}</p>
        <p className="said">{warehouse.inspection_note}</p>
      </li>
    </ol>
  );
}
