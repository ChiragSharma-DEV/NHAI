import type { NormalizedBbox } from "@/types/frontend";

export interface ScaledRect {
  x: number;
  y: number;
  width: number;
  height: number;
}

/**
 * Scales a normalized bounding box [x0, y0, x1, y1] in 0..1 (top-left origin)
 * to pixel coordinates for a rendered page of dimensions (renderedWidth, renderedHeight).
 * Out-of-range normalized coordinates are clamped to [0, 1], and inverted boxes
 * (where x1 < x0 or y1 < y0) are normalized safely to non-negative dimensions.
 */
export function scaleNormalizedBbox(
  bbox: NormalizedBbox,
  renderedWidth: number,
  renderedHeight: number
): ScaledRect {
  if (renderedWidth <= 0 || renderedHeight <= 0) {
    return { x: 0, y: 0, width: 0, height: 0 };
  }

  const clamp01 = (v: number) => {
    if (!Number.isFinite(v)) return 0;
    return Math.min(1, Math.max(0, v));
  };

  const rawX0 = clamp01(bbox[0]);
  const rawY0 = clamp01(bbox[1]);
  const rawX1 = clamp01(bbox[2]);
  const rawY1 = clamp01(bbox[3]);

  const x0 = Math.min(rawX0, rawX1);
  const y0 = Math.min(rawY0, rawY1);
  const x1 = Math.max(rawX0, rawX1);
  const y1 = Math.max(rawY0, rawY1);

  return {
    x: x0 * renderedWidth,
    y: y0 * renderedHeight,
    width: (x1 - x0) * renderedWidth,
    height: (y1 - y0) * renderedHeight,
  };
}

export const MIN_ZOOM = 0.4;
export const MAX_ZOOM = 2.5;
export const ZOOM_STEP = 0.15;

export function clampZoom(zoom: number): number {
  if (!Number.isFinite(zoom)) return 1;
  return Math.min(MAX_ZOOM, Math.max(MIN_ZOOM, Number(zoom.toFixed(2))));
}

/**
 * Computes zoom scale so a page of naturalWidth fits inside containerWidth
 * with optional horizontal padding.
 */
export function computeFitWidthZoom(
  containerWidth: number,
  naturalWidth: number,
  paddingPx = 32
): number {
  if (containerWidth <= paddingPx || naturalWidth <= 0) return 1;
  const available = containerWidth - paddingPx;
  return clampZoom(available / naturalWidth);
}
