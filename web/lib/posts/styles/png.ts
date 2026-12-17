/**
 * Pixels in and out without a browser: an image of the model (PNG, JPEG...) decoded by resvg into RGBA, quantised
 * to a style's palette, and encoded back to PNG (zlib from Node). Used by the AI path; deterministic.
 */
import { deflateSync } from "node:zlib";
import { Resvg } from "@resvg/resvg-js";
import type { Picture } from "../types";

/** The size the model's scene is decoded and quantised at (it is drawn into the scene area with "slice"). */
export const AI_SIDE = 960;

/** The picture as RGBA, AI_SIDE x AI_SIDE, centred and cropped like CSS object-fit: cover. */
export function decode(p: Picture, side = AI_SIDE): Uint8Array {
  const href = `data:${p.mediaType};base64,${Buffer.from(p.bytes).toString("base64")}`;
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="${side}" height="${side}"><image width="${side}" height="${side}" preserveAspectRatio="xMidYMid slice" href="${href}"/></svg>`;
  return new Uint8Array(new Resvg(svg, { font: { loadSystemFonts: false } }).render().pixels);
}

const rgb = (hex: string): [number, number, number] => [parseInt(hex.slice(1, 3), 16), parseInt(hex.slice(3, 5), 16), parseInt(hex.slice(5, 7), 16)];

/**
 * Every pixel moved to the nearest palette colour (opaque). `share` is the part of the pixels that were already
 * within `tolerance` (RGB distance) of a palette colour: the palette check reads it.
 */
export function quantise(rgba: Uint8Array, palette: string[], tolerance: number): { rgba: Uint8Array; share: number } {
  const cols = palette.map(rgb);
  const out = new Uint8Array(rgba.length);
  let near = 0;
  const memo = new Map<number, [number, number]>();
  for (let i = 0; i < rgba.length; i += 4) {
    const key = (rgba[i] << 16) | (rgba[i + 1] << 8) | rgba[i + 2];
    let hit = memo.get(key);
    if (!hit) {
      let best = 0;
      let dist = Infinity;
      cols.forEach(([r, g, b], j) => {
        const d = (r - rgba[i]) ** 2 + (g - rgba[i + 1]) ** 2 + (b - rgba[i + 2]) ** 2;
        if (d < dist) [best, dist] = [j, d];
      });
      hit = [best, Math.sqrt(dist)];
      memo.set(key, hit);
    }
    if (hit[1] <= tolerance) near++;
    const [r, g, b] = cols[hit[0]];
    out.set([r, g, b, 255], i);
  }
  return { rgba: out, share: near / (rgba.length / 4) };
}

const CRC = Array.from({ length: 256 }, (_, n) => {
  let c = n;
  for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1;
  return c >>> 0;
});
function crc32(b: Uint8Array): number {
  let c = 0xffffffff;
  for (const x of b) c = CRC[(c ^ x) & 0xff] ^ (c >>> 8);
  return (c ^ 0xffffffff) >>> 0;
}
function chunk(type: string, data: Uint8Array): Buffer {
  const head = Buffer.alloc(8);
  head.writeUInt32BE(data.length, 0);
  head.write(type, 4, "latin1");
  const crc = Buffer.alloc(4);
  crc.writeUInt32BE(crc32(Buffer.concat([head.subarray(4), data])), 0);
  return Buffer.concat([head, data, crc]);
}

/** RGBA to PNG (8-bit, no filter). */
export function encodePng(rgba: Uint8Array, width: number, height: number): Uint8Array {
  const ihdr = Buffer.alloc(13);
  ihdr.writeUInt32BE(width, 0);
  ihdr.writeUInt32BE(height, 4);
  ihdr.set([8, 6, 0, 0, 0], 8);
  const raw = Buffer.alloc(height * (width * 4 + 1));
  for (let y = 0; y < height; y++) raw.set(rgba.subarray(y * width * 4, (y + 1) * width * 4), y * (width * 4 + 1) + 1);
  const sig = Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]);
  return new Uint8Array(Buffer.concat([sig, chunk("IHDR", ihdr), chunk("IDAT", deflateSync(raw)), chunk("IEND", new Uint8Array())]));
}

/** Width and height from a PNG's header; null when the bytes are not a PNG. */
export function pngSize(png: Uint8Array): { width: number; height: number } | null {
  if (png.length < 24 || png[0] !== 0x89 || png[1] !== 0x50) return null;
  const v = new DataView(png.buffer, png.byteOffset, png.byteLength);
  return { width: v.getUint32(16), height: v.getUint32(20) };
}
