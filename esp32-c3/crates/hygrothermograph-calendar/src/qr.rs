//! Minimal `no_std` ISO/IEC 18004 QR Code encoder (Version 3-M, 29x29, Byte
//! mode).
//!
//! Direct integer port of `generate_qr_matrix` in `ui/scripts/generate_ui.py`.

pub const QR_SIZE: usize = 29;
const DATA_CW: usize = 44;
const EC_CW: usize = 26;
const TOTAL_CW: usize = DATA_CW + EC_CW;

pub struct QrMatrix {
    modules: [[bool; QR_SIZE]; QR_SIZE],
}

impl QrMatrix {
    pub fn get(&self, r: usize, c: usize) -> bool { self.modules[r][c] }
}

fn gf_tables() -> ([u8; 512], [u8; 256]) {
    let mut exp = [0u8; 512];
    let mut log = [0u8; 256];
    let mut x: usize = 1;
    for (i, slot) in exp.iter_mut().enumerate().take(255) {
        *slot = x as u8;
        log[x] = i as u8;
        x <<= 1;
        if x & 0x100 != 0 {
            x ^= 0x11D;
        }
    }
    for i in 255..512usize {
        exp[i] = exp[i - 255];
    }
    (exp, log)
}

fn gf_mul(a: u8, b: u8, exp: &[u8; 512], log: &[u8; 256]) -> u8 {
    if a == 0 || b == 0 {
        0
    } else {
        exp[usize::from(log[usize::from(a)]) + usize::from(log[usize::from(b)])]
    }
}

fn rs_encode(data: &[u8; DATA_CW]) -> [u8; EC_CW] {
    let (exp, log) = gf_tables();
    let mut poly = [0u8; EC_CW + 1];
    poly[0] = 1;
    let mut gen_len = 1usize;
    for i in 0..EC_CW {
        let mut nxt = [0u8; EC_CW + 1];
        for j in 0..gen_len {
            nxt[j] ^= poly[j];
            nxt[j + 1] ^= gf_mul(poly[j], exp[i], &exp, &log);
        }
        poly = nxt;
        gen_len += 1;
    }

    let mut res = [0u8; TOTAL_CW];
    res[..DATA_CW].copy_from_slice(data);
    for i in 0..DATA_CW {
        let coef = res[i];
        if coef != 0 {
            for j in 0..gen_len {
                res[i + j] ^= gf_mul(poly[j], coef, &exp, &log);
            }
        }
    }

    let mut ec = [0u8; EC_CW];
    ec.copy_from_slice(&res[DATA_CW..]);
    ec
}

const fn mask_fn(mask: usize, r: usize, c: usize) -> bool {
    match mask {
        0 => (r + c).is_multiple_of(2),
        1 => r.is_multiple_of(2),
        2 => c.is_multiple_of(3),
        3 => (r + c).is_multiple_of(3),
        4 => (r / 2 + c / 3).is_multiple_of(2),
        5 => ((r * c) % 2) + ((r * c) % 3) == 0,
        6 => (((r * c) % 2) + ((r * c) % 3)).is_multiple_of(2),
        _ => (((r + c) % 2) + ((r * c) % 3)).is_multiple_of(2),
    }
}

fn format_bits(mask: usize) -> u16 {
    // EC level M = 00
    let data = mask as u16;
    let mut d = data << 10;
    for i in (10..=14).rev() {
        if (d >> i) & 1 != 0 {
            d ^= 0x537 << (i - 10);
        }
    }
    ((data << 10) | d) ^ 0x5412
}

fn place_finder(m: &mut [[i8; QR_SIZE]; QR_SIZE], r0: usize, c0: usize) {
    for r in 0..7usize {
        for c in 0..7usize {
            let dark = r == 0
                || r == 6
                || c == 0
                || c == 6
                || (2..=4).contains(&r) && (2..=4).contains(&c);
            m[r0 + r][c0 + c] = if dark { 1 } else { 0 };
        }
    }
    for i in 0..8usize {
        if r0 == 0 && c0 == 0 {
            m[7][i] = 0;
            m[i][7] = 0;
        } else if r0 == 0 {
            m[7][c0 - 1 + i] = 0;
            m[i][c0 - 1] = 0;
        } else {
            m[r0 - 1][i] = 0;
            m[r0 - 1 + i][7] = 0;
        }
    }
}

fn penalty(m: &[[bool; QR_SIZE]; QR_SIZE]) -> u32 {
    let mut score: u32 = 0;
    for row in m {
        let mut run = 1u32;
        for c in 1..QR_SIZE {
            if row[c] == row[c - 1] {
                run += 1;
            } else {
                if run >= 5 {
                    score += run - 2;
                }
                run = 1;
            }
        }
        if run >= 5 {
            score += run - 2;
        }
    }
    for c in 0..QR_SIZE {
        let mut run = 1u32;
        for r in 1..QR_SIZE {
            if m[r][c] == m[r - 1][c] {
                run += 1;
            } else {
                if run >= 5 {
                    score += run - 2;
                }
                run = 1;
            }
        }
        if run >= 5 {
            score += run - 2;
        }
    }
    for r in 0..(QR_SIZE - 1) {
        for c in 0..(QR_SIZE - 1) {
            let v = m[r][c];
            if m[r][c + 1] == v && m[r + 1][c] == v && m[r + 1][c + 1] == v {
                score += 3;
            }
        }
    }
    score
}

/// Encodes UTF-8 `payload` (up to 42 bytes) into a 29x29 Version 3-M QR matrix.
pub fn encode_v3_m(payload: &[u8]) -> QrMatrix {
    let len = payload.len().min(DATA_CW - 2);
    let mut bits = [0u8; DATA_CW * 8];
    let mut bit_pos = 0usize;

    fn push(bits: &mut [u8], bit_pos: &mut usize, val: u32, n: usize) {
        for i in (0..n).rev() {
            if *bit_pos < bits.len() {
                bits[*bit_pos] = ((val >> i) & 1) as u8;
                *bit_pos += 1;
            }
        }
    }

    push(&mut bits, &mut bit_pos, 0b0100, 4); // Byte mode
    push(&mut bits, &mut bit_pos, len as u32, 8);
    for &b in &payload[..len] {
        push(&mut bits, &mut bit_pos, u32::from(b), 8);
    }
    let term = 4.min(bits.len().saturating_sub(bit_pos));
    push(&mut bits, &mut bit_pos, 0, term);
    while !bit_pos.is_multiple_of(8) {
        push(&mut bits, &mut bit_pos, 0, 1);
    }

    let mut data = [0u8; DATA_CW];
    let mut byte_idx = 0usize;
    let mut i = 0usize;
    while i + 8 <= bit_pos && byte_idx < DATA_CW {
        let mut b = 0u8;
        for j in 0..8 {
            b = (b << 1) | bits[i + j];
        }
        data[byte_idx] = b;
        byte_idx += 1;
        i += 8;
    }
    const PADS: [u8; 2] = [0xEC, 0x11];
    let mut p = 0usize;
    while byte_idx < DATA_CW {
        data[byte_idx] = PADS[p & 1];
        byte_idx += 1;
        p += 1;
    }

    let ec = rs_encode(&data);
    let mut full = [0u8; TOTAL_CW];
    full[..DATA_CW].copy_from_slice(&data);
    full[DATA_CW..].copy_from_slice(&ec);

    let mut base = [[-1i8; QR_SIZE]; QR_SIZE];
    place_finder(&mut base, 0, 0);
    place_finder(&mut base, 0, QR_SIZE - 7);
    place_finder(&mut base, QR_SIZE - 7, 0);

    // Alignment pattern at (22, 22) for Version 3.
    for dr in -2isize..=2 {
        for dc in -2isize..=2 {
            let dark = dr.abs() == 2 || dc.abs() == 2 || (dr == 0 && dc == 0);
            base[(22 + dr) as usize][(22 + dc) as usize] = if dark { 1 } else { 0 };
        }
    }

    // Timing patterns.
    for idx in 8..(QR_SIZE - 8) {
        let v = if idx.is_multiple_of(2) { 1 } else { 0 };
        base[6][idx] = v;
        base[idx][6] = v;
    }

    // Dark module.
    base[QR_SIZE - 8][8] = 1;

    // Reserve format info cells.
    for idx in 0..9 {
        if base[8][idx] == -1 {
            base[8][idx] = 0;
        }
        if base[idx][8] == -1 {
            base[idx][8] = 0;
        }
    }
    for idx in (QR_SIZE - 8)..QR_SIZE {
        if base[8][idx] == -1 {
            base[8][idx] = 0;
        }
        if base[idx][8] == -1 {
            base[idx][8] = 0;
        }
    }

    // Track data bit positions.
    let mut is_data = [[false; QR_SIZE]; QR_SIZE];
    for r in 0..QR_SIZE {
        for c in 0..QR_SIZE {
            is_data[r][c] = base[r][c] == -1;
        }
    }

    // Place data + EC bits in zigzag columns.
    let mut stream_idx = 0usize;
    let total_bits = TOTAL_CW * 8;
    let mut col = (QR_SIZE - 1) as isize;
    let mut up = true;
    while col >= 0 {
        if col == 6 {
            col -= 1;
        }
        for step in 0..QR_SIZE {
            let r = if up { QR_SIZE - 1 - step } else { step };
            for off in 0..2isize {
                let c = (col - off) as usize;
                if is_data[r][c] {
                    let bit = if stream_idx < total_bits {
                        (full[stream_idx >> 3] >> (7 - (stream_idx & 7))) & 1
                    } else {
                        0
                    };
                    base[r][c] = bit as i8;
                    stream_idx += 1;
                }
            }
        }
        up = !up;
        col -= 2;
    }

    // Choose best mask (0..=7).
    let mut best_score = u32::MAX;
    let mut best = [[false; QR_SIZE]; QR_SIZE];
    for mask in 0..8usize {
        let mut mat = [[false; QR_SIZE]; QR_SIZE];
        for r in 0..QR_SIZE {
            for c in 0..QR_SIZE {
                let mut v = base[r][c] != 0;
                if is_data[r][c] && mask_fn(mask, r, c) {
                    v = !v;
                }
                mat[r][c] = v;
            }
        }
        let fb = format_bits(mask);
        for idx in 0..15usize {
            let b = ((fb >> idx) & 1) != 0;
            if idx < 6 {
                mat[8][idx] = b;
            } else if idx < 8 {
                mat[8][idx + 1] = b;
            } else {
                mat[QR_SIZE - 15 + idx][8] = b;
            }
            if idx < 8 {
                mat[QR_SIZE - 1 - idx][8] = b;
            } else {
                mat[8][QR_SIZE - 15 + idx] = b;
            }
        }
        let sc = penalty(&mat);
        if sc < best_score {
            best_score = sc;
            best = mat;
        }
    }

    QrMatrix { modules: best }
}
