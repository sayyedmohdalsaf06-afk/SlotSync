import { useId } from "react";

const designs: Record<string, [string, string, string]> = {
  "Git for Beginners": ["Development", "#bcf37c", "git"],
  "UI Design in Figma": ["Design", "#c7b9ff", "pen"],
  "SQL Fundamentals": ["Data", "#ffba8d", "db"],
  "Python Essentials": ["Development", "#97d9fa", "code"],
  "Intro to Machine Learning": ["AI & ML", "#f8afca", "chip"],
  "Web Design Basics": ["Design", "#ffe27a", "web"],
};
export const design = (title: string) =>
  designs[title] ?? ["Other", "#bae9dd", "code"];
const ink = "#17231e";
const paper = "#fffef6";
function WindowArt({ web }: { web: boolean }) {
  return (
    <g transform="rotate(-9 190 92)">
      <rect x="127" y="42" width="142" height="101" rx="11" fill={ink} />
      <rect x="120" y="35" width="142" height="101" rx="11" fill={paper} />
      <path d="M120 57H262" />
      {[134, 145, 156].map((x) => (
        <circle key={x} cx={x} cy="46" r="2.25" fill={ink} />
      ))}
      {web ? (
        <>
          <rect x="134" y="70" width="51" height="52" rx="4" fill="#ffc739" />
          <circle cx="160" cy="95" r="15" fill={paper} />
          <path d="M196 75h49m-49 11h41m-41 11h30" />
          <rect x="196" y="109" width="34" height="12" rx="6" fill={ink} />
          <path d="m241 99 36 19-15 3 8 17-9 4-8-17-10 10Z" fill={paper} />
        </>
      ) : (
        <>
          <rect x="129" y="65" width="124" height="62" rx="5" fill={ink} />
          <path
            d="m147 79 17 16-17 15m30 1h25"
            stroke="#a6e4ff"
            strokeWidth="6"
          />
        </>
      )}
    </g>
  );
}
function Graphic({ kind, color }: { kind: string; color: string }) {
  switch (kind) {
    case "git":
      return (
        <g transform="rotate(-10 190 90)">
          <rect
            x="141"
            y="40"
            width="108"
            height="108"
            rx="14"
            transform="rotate(45 195 94)"
            fill={ink}
          />
          <rect
            x="136"
            y="34"
            width="108"
            height="108"
            rx="14"
            transform="rotate(45 190 88)"
            fill={paper}
          />
          <path d="M167 42 218 93M182 57v57" strokeWidth="8" />
          {[
            [182, 57],
            [182, 114],
            [218, 93],
          ].map(([x, y]) => (
            <circle key={y} cx={x} cy={y} r="10" fill={ink} />
          ))}
        </g>
      );
    case "pen":
      return (
        <>
          <path d="M69 121Q139 -12 311 88" fill="none" />
          <path d="M84 64 296 38" strokeWidth="1.8" />
          {[
            [69, 121],
            [84, 64],
            [296, 38],
            [311, 88],
          ].map(([x, y]) => (
            <rect
              key={x}
              x={x - 5}
              y={y - 5}
              width="10"
              height="10"
              fill={paper}
            />
          ))}
          <g transform="rotate(20 190 90)">
            <path
              d="M191 25 241 103 221 131H161L141 103Z"
              fill={ink}
              transform="translate(6 4)"
            />
            <path d="M191 25 241 103 221 131H161L141 103Z" fill={paper} />
            <path d="M191 25V89" />
            <circle cx="191" cy="91" r="10" fill={color} />
            <rect x="158" y="124" width="79" height="27" rx="6" fill={ink} />
            <rect
              x="153"
              y="119"
              width="79"
              height="27"
              rx="6"
              fill="#9975f4"
            />
          </g>
        </>
      );
    case "db":
      return (
        <g transform="rotate(10 190 88)">
          {[96, 68, 40].map((y) => (
            <g key={y} transform={"translate(190 " + y + ")"}>
              <path
                d="M-57 0v30a57 20 0 0 0 114 0V0Z"
                fill={ink}
                transform="translate(5 5)"
              />
              <path d="M-57 0v30a57 20 0 0 0 114 0V0Z" fill={paper} />
              <ellipse rx="57" ry="20" fill="#ff985a" />
              <path d="M-45 20v9m7-6v9m7-7v9" strokeWidth="2" />
              <circle cx="33" cy="29" r="3" fill={ink} />
            </g>
          ))}
        </g>
      );
    case "chip":
      return (
        <g transform="rotate(-12 190 90)">
          {[0, 90, 180, 270].map((a) => (
            <g transform={"rotate(" + a + " 190 90)"} key={a}>
              {[158, 174, 190, 206, 222].map((x) => (
                <path key={x} d={"M" + x + " 23v18"} strokeWidth="5" />
              ))}
            </g>
          ))}
          <rect x="144" y="44" width="104" height="104" rx="15" fill={ink} />
          <rect x="138" y="38" width="104" height="104" rx="15" fill={paper} />
          <rect x="148" y="48" width="84" height="84" rx="10" fill={color} />
          <path
            d="M190 57Q194 87 221 90Q194 93 190 123Q186 93 159 90Q186 87 190 57"
            fill={paper}
          />
        </g>
      );
    default:
      return <WindowArt web={kind === "web"} />;
  }
}
export function Art({ title }: { title: string }) {
  const id = useId();
  const [, color, kind] = design(title);
  return (
    <div className="art" style={{ background: color }} aria-hidden="true">
      <svg
        viewBox="0 0 380 180"
        fill="none"
        stroke={ink}
        strokeWidth="3.1"
        strokeLinejoin="round"
        strokeLinecap="round"
      >
        <defs>
          <pattern id={id} width="9" height="9" patternUnits="userSpaceOnUse">
            <circle cx="2" cy="2" r="0.85" fill={ink} stroke="none" />
          </pattern>
        </defs>
        <circle
          cx="191"
          cy="90"
          r="129"
          fill={"url(#" + id + ")"}
          opacity=".28"
          stroke="none"
        />
        <ellipse
          cx="190"
          cy="94"
          rx="159"
          ry="40"
          transform={
            kind === "pen" ? "rotate(16 190 94)" : "rotate(-16 190 94)"
          }
          strokeWidth="1.5"
          opacity=".6"
        />
        <Graphic kind={kind} color={color} />
        <path
          d="M98 76q2 13 13 15-11 1-13 15-2-14-13-15 11-2 13-15M282 104q2 10 10 12-8 1-10 12-2-11-10-12 8-2 10-12"
          fill={paper}
          strokeWidth="2"
        />
        <path
          d="M277 37l6-9m2 17 12-4M103 132l-9 6m15 0-3 9"
          strokeWidth="2.6"
        />
      </svg>
    </div>
  );
}
