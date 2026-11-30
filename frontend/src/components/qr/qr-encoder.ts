/**
 * Minimal QR code encoder for TOTP provisioning URIs.
 *
 * Produces a Module matrix (boolean[][]) for a given string using
 * byte-mode encoding with the smallest version that fits.
 *
 * Limitations:
 *  – Byte mode only (ISO 8859-1 / UTF-8 encoded)
 *  – Error correction level M (15 % recovery)
 *  – Versions 1-10 (up to ~271 bytes – plenty for otpauth:// URIs)
 *
 * References:
 *  – ISO/IEC 18004:2015 (QR code specification)
 *  – https://www.thonky.com/qr-code-tutorial/
 */

// ---------- Galois Field GF(256) arithmetic ----------

const EXP = new Uint8Array(512);
const LOG = new Uint8Array(256);
{
  let x = 1;
  for (let i = 0; i < 255; i++) {
    EXP[i] = x;
    LOG[x] = i;
    x = (x << 1) ^ (x & 128 ? 0x11d : 0);
  }
  for (let i = 255; i < 512; i++) EXP[i] = EXP[i - 255];
}

function gfMul(a: number, b: number): number {
  return a === 0 || b === 0 ? 0 : EXP[LOG[a] + LOG[b]];
}

// ---------- Reed-Solomon error-correction ----------

function rsGeneratorPoly(degree: number): Uint8Array {
  let g = new Uint8Array([1]);
  for (let i = 0; i < degree; i++) {
    const next = new Uint8Array(g.length + 1);
    for (let j = 0; j < g.length; j++) {
      next[j] ^= gfMul(g[j], EXP[i]);
      next[j + 1] ^= g[j];
    }
    g = next;
  }
  return g;
}

function rsEncode(data: Uint8Array, ecCount: number): Uint8Array {
  const gen = rsGeneratorPoly(ecCount);
  const result = new Uint8Array(ecCount);
  for (let i = 0; i < data.length; i++) {
    const coeff = data[i] ^ result[0];
    result.copyWithin(0, 1);
    result[ecCount - 1] = 0;
    if (coeff !== 0) {
      for (let j = 0; j < ecCount; j++) {
        result[j] ^= gfMul(gen[ecCount - 1 - j], coeff);
      }
    }
  }
  return result;
}

// ---------- QR capacity tables (versions 1-10, EC level M) ----------

// Total codewords, EC codewords per block, number of blocks (group 1, group 2)
interface VersionInfo {
  totalCodewords: number;
  ecPerBlock: number;
  group1Blocks: number;
  group1DataCw: number;
  group2Blocks: number;
  group2DataCw: number;
  alignmentPatterns: number[];
}

const VERSION_TABLE: VersionInfo[] = [
  /* v1  */ { totalCodewords: 26, ecPerBlock: 10, group1Blocks: 1, group1DataCw: 16, group2Blocks: 0, group2DataCw: 0, alignmentPatterns: [] },
  /* v2  */ { totalCodewords: 44, ecPerBlock: 16, group1Blocks: 1, group1DataCw: 28, group2Blocks: 0, group2DataCw: 0, alignmentPatterns: [6, 18] },
  /* v3  */ { totalCodewords: 70, ecPerBlock: 26, group1Blocks: 1, group1DataCw: 44, group2Blocks: 0, group2DataCw: 0, alignmentPatterns: [6, 22] },
  /* v4  */ { totalCodewords: 100, ecPerBlock: 18, group1Blocks: 2, group1DataCw: 32, group2Blocks: 0, group2DataCw: 0, alignmentPatterns: [6, 26] },
  /* v5  */ { totalCodewords: 134, ecPerBlock: 24, group1Blocks: 2, group1DataCw: 43, group2Blocks: 0, group2DataCw: 0, alignmentPatterns: [6, 30] },
  /* v6  */ { totalCodewords: 172, ecPerBlock: 16, group1Blocks: 4, group1DataCw: 27, group2Blocks: 0, group2DataCw: 0, alignmentPatterns: [6, 34] },
  /* v7  */ { totalCodewords: 196, ecPerBlock: 18, group1Blocks: 4, group1DataCw: 31, group2Blocks: 0, group2DataCw: 0, alignmentPatterns: [6, 22, 38] },
  /* v8  */ { totalCodewords: 242, ecPerBlock: 20, group1Blocks: 2, group1DataCw: 38, group2Blocks: 2, group2DataCw: 39, alignmentPatterns: [6, 24, 42] },
  /* v9  */ { totalCodewords: 292, ecPerBlock: 24, group1Blocks: 3, group1DataCw: 36, group2Blocks: 2, group2DataCw: 37, alignmentPatterns: [6, 26, 46] },
  /* v10 */ { totalCodewords: 346, ecPerBlock: 28, group1Blocks: 4, group1DataCw: 36, group2Blocks: 1, group2DataCw: 37, alignmentPatterns: [6, 28, 50] },
];

function dataCapacity(vi: VersionInfo): number {
  return vi.group1Blocks * vi.group1DataCw + vi.group2Blocks * vi.group2DataCw;
}

// ---------- Encode text → byte-mode data codewords ----------

function encodeData(text: string, version: number): Uint8Array {
  const vi = VERSION_TABLE[version - 1];
  const capacity = dataCapacity(vi);
  const bytes = new TextEncoder().encode(text);
  const charCountBits = version <= 9 ? 8 : 16;

  // Bit stream
  const bits: number[] = [];
  const pushBits = (val: number, len: number) => {
    for (let i = len - 1; i >= 0; i--) bits.push((val >> i) & 1);
  };

  // Mode indicator: byte (0100)
  pushBits(0b0100, 4);
  // Character count
  pushBits(bytes.length, charCountBits);
  // Data
  for (const b of bytes) pushBits(b, 8);
  // Terminator (up to 4 zero bits)
  const maxBits = capacity * 8;
  for (let i = 0; i < 4 && bits.length < maxBits; i++) bits.push(0);
  // Pad to byte boundary
  while (bits.length % 8 !== 0) bits.push(0);
  // Pad codewords
  const padBytes = [0xec, 0x11];
  let padIdx = 0;
  while (bits.length < maxBits) {
    pushBits(padBytes[padIdx % 2], 8);
    padIdx++;
  }

  // Convert bits → bytes
  const codewords = new Uint8Array(capacity);
  for (let i = 0; i < capacity; i++) {
    let byte = 0;
    for (let b = 0; b < 8; b++) byte = (byte << 1) | bits[i * 8 + b];
    codewords[i] = byte;
  }
  return codewords;
}

// ---------- Interleave data + EC codewords ----------

function interleaveCodewords(data: Uint8Array, version: number): Uint8Array {
  const vi = VERSION_TABLE[version - 1];
  const blocks: { data: Uint8Array; ec: Uint8Array }[] = [];

  let offset = 0;
  for (let g = 0; g < 2; g++) {
    const count = g === 0 ? vi.group1Blocks : vi.group2Blocks;
    const size = g === 0 ? vi.group1DataCw : vi.group2DataCw;
    for (let i = 0; i < count; i++) {
      const blockData = data.slice(offset, offset + size);
      const ec = rsEncode(blockData, vi.ecPerBlock);
      blocks.push({ data: blockData, ec });
      offset += size;
    }
  }

  const result: number[] = [];
  // Interleave data
  const maxDataLen = Math.max(...blocks.map((b) => b.data.length));
  for (let i = 0; i < maxDataLen; i++) {
    for (const block of blocks) {
      if (i < block.data.length) result.push(block.data[i]);
    }
  }
  // Interleave EC
  for (let i = 0; i < vi.ecPerBlock; i++) {
    for (const block of blocks) {
      result.push(block.ec[i]);
    }
  }

  return new Uint8Array(result);
}

// ---------- Matrix placement ----------

type Matrix = (boolean | null)[][];

function createMatrix(size: number): Matrix {
  return Array.from({ length: size }, () => Array(size).fill(null));
}

function setModule(matrix: Matrix, row: number, col: number, value: boolean): void {
  if (row >= 0 && row < matrix.length && col >= 0 && col < matrix.length) {
    matrix[row][col] = value;
  }
}

function placeFinderPattern(matrix: Matrix, row: number, col: number): void {
  for (let r = -1; r <= 7; r++) {
    for (let c = -1; c <= 7; c++) {
      const rr = row + r;
      const cc = col + c;
      if (rr < 0 || rr >= matrix.length || cc < 0 || cc >= matrix.length) continue;
      const inOuter = r === 0 || r === 6 || c === 0 || c === 6;
      const inInner = r >= 2 && r <= 4 && c >= 2 && c <= 4;
      const inSeparator = r === -1 || r === 7 || c === -1 || c === 7;
      setModule(matrix, rr, cc, !inSeparator && (inOuter || inInner));
    }
  }
}

function placeAlignmentPattern(matrix: Matrix, row: number, col: number): void {
  for (let r = -2; r <= 2; r++) {
    for (let c = -2; c <= 2; c++) {
      const isEdge = Math.abs(r) === 2 || Math.abs(c) === 2;
      const isCenter = r === 0 && c === 0;
      setModule(matrix, row + r, col + c, isEdge || isCenter);
    }
  }
}

function placeTimingPatterns(matrix: Matrix): void {
  const size = matrix.length;
  for (let i = 8; i < size - 8; i++) {
    const on = i % 2 === 0;
    if (matrix[6][i] === null) matrix[6][i] = on;
    if (matrix[i][6] === null) matrix[i][6] = on;
  }
}

function reserveFormatInfo(matrix: Matrix): void {
  const size = matrix.length;
  // Around top-left finder
  for (let i = 0; i <= 8; i++) {
    if (matrix[8][i] === null) matrix[8][i] = false;
    if (matrix[i][8] === null) matrix[i][8] = false;
  }
  // Around top-right finder
  for (let i = 0; i <= 7; i++) {
    if (matrix[8][size - 1 - i] === null) matrix[8][size - 1 - i] = false;
  }
  // Around bottom-left finder
  for (let i = 0; i <= 7; i++) {
    if (matrix[size - 1 - i][8] === null) matrix[size - 1 - i][8] = false;
  }
  // Dark module
  matrix[size - 8][8] = true;
}

const VERSION_INFO_STRINGS: Record<number, number> = {
  7: 0x07c94,
  8: 0x085bc,
  9: 0x09a99,
  10: 0x0a4d3,
};

function reserveVersionInfo(matrix: Matrix, version: number): void {
  if (version < 7) return;
  const size = matrix.length;
  for (let i = 0; i < 18; i++) {
    // Top-right 6x3 block
    const r1 = Math.floor(i / 3);
    const c1 = (i % 3) + size - 11;
    matrix[r1][c1] = false;

    // Bottom-left 3x6 block
    const r2 = (i % 3) + size - 11;
    const c2 = Math.floor(i / 3);
    matrix[r2][c2] = false;
  }
}

function writeVersionInfo(matrix: boolean[][], version: number): void {
  if (version < 7) return;
  const size = matrix.length;
  const bits = VERSION_INFO_STRINGS[version];
  if (!bits) return;
  for (let i = 0; i < 18; i++) {
    const mod = ((bits >> i) & 1) === 1;
    matrix[Math.floor(i / 3)][(i % 3) + size - 11] = mod;
    matrix[(i % 3) + size - 11][Math.floor(i / 3)] = mod;
  }
}

// ---------- Format info (EC level M, mask pattern) ----------

// Format strings for EC level M (00), masks 0-7 per ISO/IEC 18004
const FORMAT_STRINGS_M = [
  0x5412, 0x5125, 0x5e7c, 0x5b4b, 0x45f9, 0x40ce, 0x4f97, 0x4aa0,
];

function writeFormatInfo(matrix: Matrix, mask: number): void {
  const size = matrix.length;
  const bits = FORMAT_STRINGS_M[mask];

  // Vertical (col 8)
  for (let i = 0; i < 15; i++) {
    const mod = ((bits >> i) & 1) === 1;
    if (i < 6) {
      matrix[i][8] = mod;
    } else if (i < 8) {
      matrix[i + 1][8] = mod;
    } else {
      matrix[size - 15 + i][8] = mod;
    }
  }

  // Horizontal (row 8)
  for (let i = 0; i < 15; i++) {
    const mod = ((bits >> i) & 1) === 1;
    if (i < 8) {
      matrix[8][size - i - 1] = mod;
    } else if (i < 9) {
      matrix[8][15 - i] = mod;
    } else {
      matrix[8][15 - i - 1] = mod;
    }
  }

  // Dark module (always dark)
  matrix[size - 8][8] = true;
}

// ---------- Mask patterns ----------

type MaskFn = (row: number, col: number) => boolean;

const MASK_FUNCTIONS: MaskFn[] = [
  (r, c) => (r + c) % 2 === 0,
  (r) => r % 2 === 0,
  (_, c) => c % 3 === 0,
  (r, c) => (r + c) % 3 === 0,
  (r, c) => (Math.floor(r / 2) + Math.floor(c / 3)) % 2 === 0,
  (r, c) => ((r * c) % 2) + ((r * c) % 3) === 0,
  (r, c) => (((r * c) % 2) + ((r * c) % 3)) % 2 === 0,
  (r, c) => (((r + c) % 2) + ((r * c) % 3)) % 2 === 0,
];

// ---------- Data placement ----------

function placeData(matrix: Matrix, data: Uint8Array): void {
  const size = matrix.length;
  let bitIndex = 0;
  const totalBits = data.length * 8;
  let upward = true;

  for (let col = size - 1; col >= 1; col -= 2) {
    if (col === 6) col = 5; // Skip timing pattern column
    const rows = upward
      ? Array.from({ length: size }, (_, i) => size - 1 - i)
      : Array.from({ length: size }, (_, i) => i);

    for (const row of rows) {
      for (const c of [col, col - 1]) {
        if (matrix[row][c] === null) {
          const bit = bitIndex < totalBits ? ((data[bitIndex >> 3] >> (7 - (bitIndex & 7))) & 1) === 1 : false;
          matrix[row][c] = bit;
          bitIndex++;
        }
      }
    }
    upward = !upward;
  }
}

// ---------- Penalty scoring ----------

function penaltyScore(matrix: boolean[][]): number {
  const size = matrix.length;
  let score = 0;

  // Rule 1: consecutive same-color modules in row/col
  for (let r = 0; r < size; r++) {
    let count = 1;
    for (let c = 1; c < size; c++) {
      if (matrix[r][c] === matrix[r][c - 1]) {
        count++;
        if (count === 5) score += 3;
        else if (count > 5) score += 1;
      } else {
        count = 1;
      }
    }
  }
  for (let c = 0; c < size; c++) {
    let count = 1;
    for (let r = 1; r < size; r++) {
      if (matrix[r][c] === matrix[r - 1][c]) {
        count++;
        if (count === 5) score += 3;
        else if (count > 5) score += 1;
      } else {
        count = 1;
      }
    }
  }

  // Rule 2: 2x2 blocks of same color
  for (let r = 0; r < size - 1; r++) {
    for (let c = 0; c < size - 1; c++) {
      const val = matrix[r][c];
      if (val === matrix[r][c + 1] && val === matrix[r + 1][c] && val === matrix[r + 1][c + 1]) {
        score += 3;
      }
    }
  }

  // Rule 3: finder-like patterns (simplified)
  // Rule 4: dark/light balance
  let dark = 0;
  for (let r = 0; r < size; r++) {
    for (let c = 0; c < size; c++) {
      if (matrix[r][c]) dark++;
    }
  }
  const total = size * size;
  const pct = (dark * 100) / total;
  const prevFive = Math.floor(pct / 5) * 5;
  const nextFive = prevFive + 5;
  score += Math.min(Math.abs(prevFive - 50) / 5, Math.abs(nextFive - 50) / 5) * 10;

  return score;
}

// ---------- Public API ----------

export interface QRMatrix {
  modules: boolean[][];
  size: number;
}

/**
 * Encode a string into a QR code module matrix.
 * Returns a square boolean grid where `true` = dark module.
 */
export function encodeQR(text: string): QRMatrix {
  const bytes = new TextEncoder().encode(text);

  // Pick smallest version
  let version = 0;
  for (let v = 1; v <= 10; v++) {
    const vi = VERSION_TABLE[v - 1];
    const cap = dataCapacity(vi);
    // Byte mode: 4 (mode) + charCountBits + dataLength*8
    const charCountBits = v <= 9 ? 8 : 16;
    const bitsNeeded = 4 + charCountBits + bytes.length * 8;
    if (Math.ceil(bitsNeeded / 8) <= cap) {
      version = v;
      break;
    }
  }
  if (version === 0) throw new Error('Text too long for QR versions 1-10');

  const vi = VERSION_TABLE[version - 1];
  const size = 17 + version * 4;

  // Encode and interleave
  const dataCw = encodeData(text, version);
  const finalCw = interleaveCodewords(dataCw, version);

  // Try all 8 masks, pick the best
  let bestScore = Infinity;
  let bestMatrix: boolean[][] = [];

  for (let mask = 0; mask < 8; mask++) {
    const matrix = createMatrix(size);

    // Place function patterns
    placeFinderPattern(matrix, 0, 0);
    placeFinderPattern(matrix, 0, size - 7);
    placeFinderPattern(matrix, size - 7, 0);

    // Alignment patterns
    const aps = vi.alignmentPatterns;
    for (const r of aps) {
      for (const c of aps) {
        // Skip if overlapping finder pattern
        if (r <= 8 && c <= 8) continue;
        if (r <= 8 && c >= size - 8) continue;
        if (r >= size - 8 && c <= 8) continue;
        placeAlignmentPattern(matrix, r, c);
      }
    }

    placeTimingPatterns(matrix);
    reserveFormatInfo(matrix);
    reserveVersionInfo(matrix, version);

    // Place data
    placeData(matrix, finalCw);

    // Apply mask
    const maskFn = MASK_FUNCTIONS[mask];

    // Re-place data with mask applied
    const maskedMatrix = createMatrix(size);
    placeFinderPattern(maskedMatrix, 0, 0);
    placeFinderPattern(maskedMatrix, 0, size - 7);
    placeFinderPattern(maskedMatrix, size - 7, 0);
    for (const r of aps) {
      for (const c of aps) {
        if (r <= 8 && c <= 8) continue;
        if (r <= 8 && c >= size - 8) continue;
        if (r >= size - 8 && c <= 8) continue;
        placeAlignmentPattern(maskedMatrix, r, c);
      }
    }
    placeTimingPatterns(maskedMatrix);
    reserveFormatInfo(maskedMatrix);
    reserveVersionInfo(maskedMatrix, version);

    // Track which cells are data (null after function patterns)
    const isData: boolean[][] = maskedMatrix.map((row) => row.map((v) => v === null));

    // Place data
    placeData(maskedMatrix, finalCw);

    // Apply mask only to data modules
    const finalResult: boolean[][] = maskedMatrix.map((row, r) =>
      row.map((val, c) => {
        const v = val ?? false;
        if (isData[r][c] && maskFn(r, c)) return !v;
        return v;
      }),
    );

    // Write format and version info
    writeFormatInfo(finalResult, mask);
    writeVersionInfo(finalResult, version);

    const score = penaltyScore(finalResult);
    if (score < bestScore) {
      bestScore = score;
      bestMatrix = finalResult;
    }
  }

  return { modules: bestMatrix, size };
}
