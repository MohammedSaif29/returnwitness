// Code 39, the barcode used on many shipping labels. It holds the real return number.
const CODE: Record<string, string> = {
  "0": "nnnwwnwnn", "1": "wnnwnnnnw", "2": "nnwwnnnnw", "3": "wnwwnnnnn", "4": "nnnwwnnnw",
  "5": "wnnwwnnnn", "6": "nnwwwnnnn", "7": "nnnwnnwnw", "8": "wnnwnnwnn", "9": "nnwwnnwnn",
  R: "wnnnnnwwn", U: "wwnnnnnnw", "-": "nwnnnnwnw", "*": "nwnnwnwnn",
};

export function Barcode({ text }: { text: string }) {
  const bars: { x: number; w: number }[] = [];
  let x = 10;
  for (const letter of `*${text}*`) {
    [...(CODE[letter] ?? "")].forEach((width, i) => {
      const w = width === "w" ? 3 : 1;
      if (i % 2 === 0) bars.push({ x, w });
      x += w;
    });
    x += 1;
  }
  return (
    <svg className="barcode" viewBox={`0 0 ${x + 9} 20`} width={(x + 9) * 2} height="40" aria-hidden="true" shapeRendering="crispEdges">
      {bars.map((b) => <rect key={b.x} x={b.x} y="0" width={b.w} height="20" />)}
    </svg>
  );
}
