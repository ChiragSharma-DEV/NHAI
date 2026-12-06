import type { Document, Evidence } from "@/types/api";

// Minimal 1x1 white PNG fallback if OffscreenCanvas is unavailable
const FALLBACK_PNG_BASE64 =
  "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAIAAACQd1PeAAAADElEQVR42mP8//8/AAX+Av5e2R4OAAAAAElFTkSuQmCC";

function base64ToUint8Array(base64: string): Uint8Array {
  const binary = atob(base64);
  const bytes = new Uint8Array(binary.length);
  for (let i = 0; i < binary.length; i++) {
    bytes[i] = binary.charCodeAt(i);
  }
  return bytes;
}

export async function renderMockPagePng(
  doc: Document | undefined,
  pageNo: number,
  evidencesOnPage: Evidence[]
): Promise<ArrayBuffer> {
  const pageInfo = doc?.pages.find((p) => p.no === pageNo);
  const width = pageInfo?.width_px ?? 1240;
  const height = pageInfo?.height_px ?? 1754;

  if (typeof OffscreenCanvas === "undefined") {
    return base64ToUint8Array(FALLBACK_PNG_BASE64).buffer as ArrayBuffer;
  }

  const canvas = new OffscreenCanvas(width, height);
  const ctx = canvas.getContext("2d");
  if (!ctx) {
    return base64ToUint8Array(FALLBACK_PNG_BASE64).buffer as ArrayBuffer;
  }

  // Crisp engineering sheet background
  ctx.fillStyle = "#FFFFFF";
  ctx.fillRect(0, 0, width, height);

  // Outer engineering border
  ctx.strokeStyle = "#CBD5E1";
  ctx.lineWidth = 2;
  ctx.strokeRect(24, 24, width - 48, height - 48);

  // Header band
  ctx.fillStyle = "#F1F5F9";
  ctx.fillRect(26, 26, width - 52, 96);
  ctx.strokeStyle = "#CBD5E1";
  ctx.beginPath();
  ctx.moveTo(24, 122);
  ctx.lineTo(width - 24, 122);
  ctx.stroke();

  ctx.fillStyle = "#0F172A";
  ctx.font = "bold 24px sans-serif";
  ctx.fillText(
    `NATIONAL HIGHWAYS AUTHORITY OF INDIA — MOCK DPR PAGE`,
    48,
    66
  );

  ctx.fillStyle = "#475569";
  ctx.font = "18px monospace";
  ctx.fillText(
    `${doc?.filename ?? "Uploaded Document"}  |  Doc: ${doc?.id ?? "DOC"}  |  Page ${pageNo} of ${doc?.page_count ?? 1}  [MOCK RENDER]`,
    48,
    100
  );

  // Subtle background engineering sheet guide lines
  ctx.strokeStyle = "#F1F5F9";
  ctx.lineWidth = 1;
  for (let y = 180; y < height - 80; y += 48) {
    ctx.beginPath();
    ctx.moveTo(48, y);
    ctx.lineTo(width - 48, y);
    ctx.stroke();
  }

  // Draw deterministic filler paragraphs / table grid so the page reads like a real DPR sheet
  ctx.fillStyle = "#64748B";
  ctx.font = "16px sans-serif";
  ctx.fillText(
    `Document Kind: ${doc?.kind?.toUpperCase() ?? "DOCUMENT"} — Technical Appraisal Reference Sheet (Mock)`,
    56,
    160
  );

  // Render each evidence block at its EXACT normalized bbox [x0, y0, x1, y1]
  for (const ev of evidencesOnPage) {
    if (!ev.bbox) continue;
    const [x0, y0, x1, y1] = ev.bbox;
    const rx = x0 * width;
    const ry = y0 * height;
    const rw = (x1 - x0) * width;
    const rh = (y1 - y0) * height;

    // Cell / section box
    ctx.fillStyle = ev.table_id ? "#F8FAFC" : "#FFFFFF";
    ctx.fillRect(rx, ry, rw, rh);
    ctx.strokeStyle = "#94A3B8";
    ctx.lineWidth = 1.5;
    ctx.strokeRect(rx, ry, rw, rh);

    // Header label inside evidence block
    ctx.fillStyle = "#334155";
    ctx.font = "bold 14px monospace";
    const metaLabel = ev.table_id
      ? `[${ev.id}] Table ${ev.table_id} Row ${(ev.row ?? 0) + 1}`
      : `[${ev.id}] Text Citation`;
    ctx.fillText(metaLabel, rx + 12, ry + 24);

    // Wrap raw_text inside the box
    ctx.fillStyle = "#0F172A";
    ctx.font = "17px sans-serif";
    const words = ev.raw_text.split(" ");
    let line = "";
    let lineY = ry + 52;
    const maxWidth = Math.max(120, rw - 24);

    for (const word of words) {
      const testLine = line ? `${line} ${word}` : word;
      if (ctx.measureText(testLine).width > maxWidth && line) {
        ctx.fillText(line, rx + 12, lineY);
        line = word;
        lineY += 24;
        if (lineY > ry + rh - 12) break;
      } else {
        line = testLine;
      }
    }
    if (line && lineY <= ry + rh - 10) {
      ctx.fillText(line, rx + 12, lineY);
    }
  }

  // Footer
  ctx.fillStyle = "#64748B";
  ctx.font = "14px monospace";
  ctx.fillText(
    `NHAI DPR Review Assistant (Mock Page Image) — Normalised Coordinate Grid 0.00..1.00`,
    48,
    height - 40
  );

  const blob = await canvas.convertToBlob({ type: "image/png" });
  return await blob.arrayBuffer();
}
