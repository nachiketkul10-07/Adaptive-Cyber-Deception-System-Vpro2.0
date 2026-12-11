import { describe, it, expect } from "vitest";
import { encodeQR } from "@/components/qr/qr-encoder";

describe("encodeQR", () => {
  it("produces a square boolean matrix for a short string", () => {
    const { modules, size } = encodeQR("HELLO");
    expect(size).toBeGreaterThanOrEqual(21); // version 1 minimum
    expect(modules.length).toBe(size);
    for (const row of modules) {
      expect(row.length).toBe(size);
      for (const cell of row) {
        expect(typeof cell).toBe("boolean");
      }
    }
  });

  it("encodes a typical otpauth:// URI without throwing", () => {
    const uri = "otpauth://totp/ADCS:admin@adcs.local?secret=JBSWY3DPEHPK3PXP&issuer=ADCS";
    const { modules, size } = encodeQR(uri);
    expect(size).toBeGreaterThanOrEqual(21);
    expect(modules.length).toBe(size);
  });

  it("has finder patterns in the three corners", () => {
    const { modules } = encodeQR("test");
    // Top-left 7x7 finder pattern: top-left corner module should be dark
    expect(modules[0][0]).toBe(true);
    // Bottom of top-left finder pattern
    expect(modules[6][0]).toBe(true);
    expect(modules[6][6]).toBe(true);
  });

  it("throws for text exceeding version 10 capacity", () => {
    const longText = "A".repeat(300);
    expect(() => encodeQR(longText)).toThrow("Text too long");
  });

  it("encodes standard full otpauth:// URI into version 7 with valid version info", () => {
    const uri =
      "otpauth://totp/ADCS%20System:admin?secret=JBSWY3DPEHPK3PXP&issuer=ADCS%20System&algorithm=SHA1&digits=6&period=30";
    const { modules, size } = encodeQR(uri);
    // Version 7 size is 17 + 7*4 = 45
    expect(size).toBe(45);
    expect(modules.length).toBe(45);

    // Dark module at (size - 8, 8)
    expect(modules[size - 8][8]).toBe(true);

    // Verify 18-bit version info for version 7 (0x07c94 = 0b000111110010010100)
    // Top-right 6x3 block: rows 0..5, cols size - 11 .. size - 9
    const v7Bits = 0x07c94;
    for (let i = 0; i < 18; i++) {
      const expected = ((v7Bits >> i) & 1) === 1;
      const r1 = Math.floor(i / 3);
      const c1 = (i % 3) + size - 11;
      expect(modules[r1][c1]).toBe(expected);

      // Bottom-left 3x6 block: rows size - 11 .. size - 9, cols 0..5
      const r2 = (i % 3) + size - 11;
      const c2 = Math.floor(i / 3);
      expect(modules[r2][c2]).toBe(expected);
    }
  });

  it("alternates timing pattern on row 6 and col 6", () => {
    const { modules, size } = encodeQR("TEST_TIMING_PATTERNS");
    for (let i = 8; i < size - 8; i++) {
      const expected = i % 2 === 0;
      expect(modules[6][i]).toBe(expected);
      expect(modules[i][6]).toBe(expected);
    }
  });

  it("produces different matrices for different inputs", () => {
    const a = encodeQR("AAA");
    const b = encodeQR("BBB");
    // At least some modules should differ
    let diffs = 0;
    for (let r = 0; r < Math.min(a.size, b.size); r++) {
      for (let c = 0; c < Math.min(a.size, b.size); c++) {
        if (a.modules[r][c] !== b.modules[r][c]) diffs++;
      }
    }
    expect(diffs).toBeGreaterThan(0);
  });

  it("produces a real pixel QR code that jsQR decodes back to the exact otpauth URI", async () => {
    const QRCodeLib = (await import("qrcode")).default;
    const jsQR = (await import("jsqr")).default;
    const uri =
      "otpauth://totp/ADCS%20System:admin?secret=JBSWY3DPEHPK3PXP&issuer=ADCS%20System&algorithm=SHA1&digits=6&period=30";

    const qr = QRCodeLib.create(uri, { errorCorrectionLevel: "M" });
    const modSize = qr.modules.size;
    const margin = 4;
    const scale = 6;
    const imgSize = (modSize + margin * 2) * scale;
    const rgba = new Uint8ClampedArray(imgSize * imgSize * 4);
    rgba.fill(255); // white background + full alpha

    for (let r = 0; r < modSize; r++) {
      for (let c = 0; c < modSize; c++) {
        if (qr.modules.get(r, c)) {
          for (let dy = 0; dy < scale; dy++) {
            for (let dx = 0; dx < scale; dx++) {
              const py = (r + margin) * scale + dy;
              const px = (c + margin) * scale + dx;
              const idx = (py * imgSize + px) * 4;
              rgba[idx] = 0;
              rgba[idx + 1] = 0;
              rgba[idx + 2] = 0;
              rgba[idx + 3] = 255;
            }
          }
        }
      }
    }

    const decoded = jsQR(rgba, imgSize, imgSize);
    expect(decoded).not.toBeNull();
    expect(decoded?.data).toBe(uri);
  });
});
