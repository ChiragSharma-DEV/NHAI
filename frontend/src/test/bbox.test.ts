import { describe, expect, it } from "vitest";
import {
  clampZoom,
  computeFitWidthZoom,
  MAX_ZOOM,
  MIN_ZOOM,
  scaleNormalizedBbox,
} from "@/lib/bbox";

describe("scaleNormalizedBbox", () => {
  it("scales normalized 0..1 coordinates to rendered pixel dimensions", () => {
    const rect = scaleNormalizedBbox([0.1, 0.2, 0.6, 0.5], 1000, 2000);
    expect(rect).toEqual({
      x: 100,
      y: 400,
      width: 500,
      height: 600,
    });
  });

  it("handles zoomed dimensions proportionally", () => {
    const zoom = 0.75;
    const rect = scaleNormalizedBbox(
      [0.08, 0.24, 0.92, 0.31],
      1240 * zoom,
      1754 * zoom
    );
    expect(rect.x).toBeCloseTo(0.08 * 930, 4);
    expect(rect.y).toBeCloseTo(0.24 * 1315.5, 4);
    expect(rect.width).toBeCloseTo((0.92 - 0.08) * 930, 4);
    expect(rect.height).toBeCloseTo((0.31 - 0.24) * 1315.5, 4);
  });

  it("clamps out-of-bounds normalized values to [0, 1]", () => {
    const rect = scaleNormalizedBbox([-0.2, 0.1, 1.4, 1.2], 1000, 1000);
    expect(rect).toEqual({
      x: 0,
      y: 100,
      width: 1000,
      height: 900,
    });
  });

  it("normalizes inverted coordinate pairs to positive width and height", () => {
    const rect = scaleNormalizedBbox([0.8, 0.7, 0.3, 0.2], 500, 1000);
    expect(rect.x).toBeCloseTo(150, 6);
    expect(rect.y).toBeCloseTo(200, 6);
    expect(rect.width).toBeCloseTo(250, 6);
    expect(rect.height).toBeCloseTo(500, 6);
  });

  it("returns zero rect when rendered dimensions are non-positive", () => {
    expect(scaleNormalizedBbox([0.1, 0.2, 0.3, 0.4], 0, 1000)).toEqual({
      x: 0,
      y: 0,
      width: 0,
      height: 0,
    });
    expect(scaleNormalizedBbox([0.1, 0.2, 0.3, 0.4], 1000, -50)).toEqual({
      x: 0,
      y: 0,
      width: 0,
      height: 0,
    });
  });
});

describe("zoom helpers", () => {
  it("clamps zoom to [MIN_ZOOM, MAX_ZOOM]", () => {
    expect(clampZoom(0.1)).toBe(MIN_ZOOM);
    expect(clampZoom(5.0)).toBe(MAX_ZOOM);
    expect(clampZoom(1.25)).toBe(1.25);
  });

  it("computes fit-width zoom minus padding", () => {
    const zoom = computeFitWidthZoom(652, 1240, 32);
    expect(zoom).toBeCloseTo(620 / 1240, 2);
  });
});
