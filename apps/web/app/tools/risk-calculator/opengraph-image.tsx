import { ImageResponse } from "next/og";

export const alt = "Ledgerline position size calculator";
export const size = { width: 1200, height: 630 };
export const contentType = "image/png";

export default function Image() {
  return new ImageResponse(
    (
      <div style={{ width: "100%", height: "100%", display: "flex", flexDirection: "column", justifyContent: "center", padding: 90, background: "#0B1017", color: "#F4F6FA" }}>
        <div style={{ display: "flex", fontSize: 34, color: "#8AB4F8" }}>Ledgerline</div>
        <div style={{ display: "flex", fontSize: 82, marginTop: 24, lineHeight: 1.05 }}>Position size calculator</div>
        <div style={{ display: "flex", fontSize: 34, marginTop: 30, color: "#9DA9B8" }}>Dollar risk · whole shares · risk to reward</div>
        <div style={{ display: "flex", fontSize: 24, marginTop: 60, color: "#7D8A9B" }}>Research tool · not investment advice</div>
      </div>
    ),
    size,
  );
}
