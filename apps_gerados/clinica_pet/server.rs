// API REST Rust 100% std puro (sem Cargo/crates!) — MEA Zero-LLM App Builder v10.
#![allow(dead_code)]

use std::collections::{BTreeMap, HashSet};
use std::collections::hash_map::RandomState;
use std::env;
use std::fs;
use std::hash::{BuildHasher, Hasher};
use std::io::{Read, Write};
use std::net::{TcpListener, TcpStream};
use std::path::{Path, PathBuf};
use std::process::{Command, Stdio};
use std::sync::Arc;
use std::thread;
use std::time::{SystemTime, UNIX_EPOCH};

const PBKDF2_ITER: u32 = 120_000;

// ---------- SHA-256 (FIPS 180-4) + HMAC + PBKDF2 em std puro ----------
const SHA_K: [u32; 64] = [
    0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5,
    0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174,
    0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da,
    0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967,
    0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85,
    0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
    0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3,
    0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2,
];

fn sha256(data: &[u8]) -> [u8; 32] {
    let mut h: [u32; 8] = [
        0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a,
        0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19,
    ];
    let bit_len = (data.len() as u64) * 8;
    let mut buf = Vec::with_capacity(data.len() + 72);
    buf.extend_from_slice(data);
    buf.push(0x80);
    while (buf.len() % 64) != 56 {
        buf.push(0);
    }
    buf.extend_from_slice(&bit_len.to_be_bytes());

    let mut w = [0u32; 64];
    for chunk in buf.chunks_exact(64) {
        for i in 0..16 {
            w[i] = u32::from_be_bytes([chunk[4*i], chunk[4*i+1], chunk[4*i+2], chunk[4*i+3]]);
        }
        for i in 16..64 {
            let s0 = w[i-15].rotate_right(7) ^ w[i-15].rotate_right(18) ^ (w[i-15] >> 3);
            let s1 = w[i-2].rotate_right(17) ^ w[i-2].rotate_right(19) ^ (w[i-2] >> 10);
            w[i] = w[i-16].wrapping_add(s0).wrapping_add(w[i-7]).wrapping_add(s1);
        }
        let (mut a, mut b, mut c, mut d, mut e, mut f, mut g, mut hh) =
            (h[0], h[1], h[2], h[3], h[4], h[5], h[6], h[7]);
        for i in 0..64 {
            let s1 = e.rotate_right(6) ^ e.rotate_right(11) ^ e.rotate_right(25);
            let ch = (e & f) ^ ((!e) & g);
            let t1 = hh.wrapping_add(s1).wrapping_add(ch).wrapping_add(SHA_K[i]).wrapping_add(w[i]);
            let s0 = a.rotate_right(2) ^ a.rotate_right(13) ^ a.rotate_right(22);
            let maj = (a & b) ^ (a & c) ^ (b & c);
            let t2 = s0.wrapping_add(maj);
            hh = g; g = f; f = e; e = d.wrapping_add(t1);
            d = c; c = b; b = a; a = t1.wrapping_add(t2);
        }
        h[0] = h[0].wrapping_add(a); h[1] = h[1].wrapping_add(b);
        h[2] = h[2].wrapping_add(c); h[3] = h[3].wrapping_add(d);
        h[4] = h[4].wrapping_add(e); h[5] = h[5].wrapping_add(f);
        h[6] = h[6].wrapping_add(g); h[7] = h[7].wrapping_add(hh);
    }
    let mut out = [0u8; 32];
    for (i, v) in h.iter().enumerate() {
        out[4*i..4*i+4].copy_from_slice(&v.to_be_bytes());
    }
    out
}

fn hmac_sha256(key: &[u8], msg: &[u8]) -> [u8; 32] {
    let mut k_pad = [0u8; 64];
    if key.len() > 64 {
        let kh = sha256(key);
        k_pad[..32].copy_from_slice(&kh);
    } else {
        k_pad[..key.len()].copy_from_slice(key);
    }
    let mut inner = Vec::with_capacity(64 + msg.len());
    for i in 0..64 { inner.push(k_pad[i] ^ 0x36); }
    inner.extend_from_slice(msg);
    let i_hash = sha256(&inner);

    let mut outer = [0u8; 96];
    for i in 0..64 { outer[i] = k_pad[i] ^ 0x5c; }
    outer[64..96].copy_from_slice(&i_hash);
    sha256(&outer)
}

fn pbkdf2_sha256(pw: &[u8], salt: &[u8], iter: u32) -> [u8; 32] {
    let mut first = Vec::with_capacity(salt.len() + 4);
    first.extend_from_slice(salt);
    first.extend_from_slice(&1u32.to_be_bytes());
    let mut u = hmac_sha256(pw, &first);
    let mut t = u;
    for _ in 1..iter {
        u = hmac_sha256(pw, &u);
        for j in 0..32 { t[j] ^= u[j]; }
    }
    t
}

fn ct_eq(a: &[u8], b: &[u8]) -> bool {
    if a.len() != b.len() { return false; }
    let mut diff = 0u8;
    for i in 0..a.len() { diff |= a[i] ^ b[i]; }
    diff == 0
}

fn to_hex(bytes: &[u8]) -> String {
    let mut s = String::with_capacity(bytes.len() * 2);
    for b in bytes {
        use std::fmt::Write;
        let _ = write!(&mut s, "{:02x}", b);
    }
    s
}

fn from_hex(hex: &str) -> Option<Vec<u8>> {
    if hex.len() % 2 != 0 { return None; }
    let mut out = Vec::with_capacity(hex.len() / 2);
    for i in (0..hex.len()).step_by(2) {
        out.push(u8::from_str_radix(&hex[i..i+2], 16).ok()?);
    }
    Some(out)
}

// RandomState do std usa CSPRNG do SO (BCryptGenRandom no Windows)
fn random_bytes(n: usize) -> Vec<u8> {
    let mut out = Vec::with_capacity(n);
    let mut ctr = 0u64;
    while out.len() < n {
        let rs = RandomState::new();
        let mut hr = rs.build_hasher();
        hr.write_u64(ctr);
        hr.write_u128(SystemTime::now().duration_since(UNIX_EPOCH).unwrap_or_default().as_nanos());
        let h = sha256(&hr.finish().to_le_bytes());
        out.extend_from_slice(&h);
        ctr += 1;
    }
    out.truncate(n);
    out
}

fn hash_password(pw: &str) -> String {
    let salt = random_bytes(16);
    let dk = pbkdf2_sha256(pw.as_bytes(), &salt, PBKDF2_ITER);
    format!("{}${}", to_hex(&salt), to_hex(&dk))
}

fn verify_password(pw: &str, stored: &str) -> bool {
    let mut sp = stored.splitn(2, '$');
    let (Some(sh), Some(dh)) = (sp.next(), sp.next()) else { return false; };
    let (Some(salt), Some(exp)) = (from_hex(sh), from_hex(dh)) else { return false; };
    let cand = pbkdf2_sha256(pw.as_bytes(), &salt, PBKDF2_ITER);
    ct_eq(&cand, &exp)
}

fn b64url_encode(data: &[u8]) -> String {
    const TBL: &[u8; 64] = b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_";
    let mut out = String::with_capacity((data.len() * 4 + 2) / 3);
    for chunk in data.chunks(3) {
        let b0 = chunk[0] as u32;
        let b1 = if chunk.len() > 1 { chunk[1] as u32 } else { 0 };
        let b2 = if chunk.len() > 2 { chunk[2] as u32 } else { 0 };
        let n = (b0 << 16) | (b1 << 8) | b2;
        out.push(TBL[((n >> 18) & 63) as usize] as char);
        out.push(TBL[((n >> 12) & 63) as usize] as char);
        if chunk.len() > 1 { out.push(TBL[((n >> 6) & 63) as usize] as char); }
        if chunk.len() > 2 { out.push(TBL[(n & 63) as usize] as char); }
    }
    out
}

fn b64url_decode(s: &str) -> Option<Vec<u8>> {
    let val = |c: u8| -> Option<u32> {
        match c {
            b'A'..=b'Z' => Some((c - b'A') as u32),
            b'a'..=b'z' => Some((c - b'a' + 26) as u32),
            b'0'..=b'9' => Some((c - b'0' + 52) as u32),
            b'-' => Some(62),
            b'_' => Some(63),
            _ => None,
        }
    };
    let bytes = s.as_bytes();
    let mut out = Vec::with_capacity(bytes.len() * 3 / 4);
    for chunk in bytes.chunks(4) {
        if chunk.len() < 2 { return None; }
        let v0 = val(chunk[0])?;
        let v1 = val(chunk[1])?;
        let v2 = if chunk.len() > 2 { val(chunk[2])? } else { 0 };
        let v3 = if chunk.len() > 3 { val(chunk[3])? } else { 0 };
        let n = (v0 << 18) | (v1 << 12) | (v2 << 6) | v3;
        out.push(((n >> 16) & 255) as u8);
        if chunk.len() > 2 { out.push(((n >> 8) & 255) as u8); }
        if chunk.len() > 3 { out.push((n & 255) as u8); }
    }
    Some(out)
}

fn now_secs() -> u64 {
    SystemTime::now().duration_since(UNIX_EPOCH).unwrap_or_default().as_secs()
}

fn create_token(user: &str, role: &str, secret: &str) -> String {
    let mut m = BTreeMap::new();
    m.insert("sub".to_string(), Val::Str(user.to_string()));
    m.insert("role".to_string(), Val::Str(role.to_string()));
    m.insert("exp".to_string(), Val::Num((now_secs() + 3600) as f64));
    let raw = b64url_encode(Val::Obj(m).to_json().as_bytes());
    let sig = b64url_encode(&hmac_sha256(secret.as_bytes(), raw.as_bytes()));
    format!("{}.{}", raw, sig)
}

fn verify_token(tok: &str, secret: &str) -> Option<(String, String)> {
    let mut sp = tok.splitn(2, '.');
    let (Some(raw), Some(sig)) = (sp.next(), sp.next()) else { return None; };
    let exp_sig = b64url_encode(&hmac_sha256(secret.as_bytes(), raw.as_bytes()));
    if !ct_eq(sig.as_bytes(), exp_sig.as_bytes()) { return None; }
    let dec = b64url_decode(raw)?;
    let txt = String::from_utf8(dec).ok()?;
    let Val::Obj(m) = parse_json(&txt)? else { return None; };
    let exp = m.get("exp").and_then(|v| v.as_f64()).unwrap_or(0.0) as u64;
    if exp < now_secs() { return None; }
    Some((m.get("sub")?.as_str_lossy(), m.get("role")?.as_str_lossy()))
}

// ---------- JSON Value + Parser + Serializer (Zero crates) ----------
#[derive(Clone, Debug)]
enum Val {
    Null,
    Bool(bool),
    Num(f64),
    Str(String),
    Arr(Vec<Val>),
    Obj(BTreeMap<String, Val>),
}

impl Val {
    fn as_f64(&self) -> Option<f64> {
        match self {
            Val::Num(n) => Some(*n),
            Val::Str(s) => s.trim().parse::<f64>().ok(),
            _ => None,
        }
    }
    fn as_str_lossy(&self) -> String {
        match self {
            Val::Str(s) => s.clone(),
            Val::Num(n) => {
                if n.fract() == 0.0 && n.abs() < 9e15 { format!("{}", *n as i64) } else { format!("{}", n) }
            }
            Val::Bool(b) => b.to_string(),
            Val::Null => String::new(),
            _ => self.to_json(),
        }
    }
    fn as_obj(&self) -> Option<&BTreeMap<String, Val>> {
        if let Val::Obj(m) = self { Some(m) } else { None }
    }
    fn as_arr(&self) -> Option<&Vec<Val>> {
        if let Val::Arr(a) = self { Some(a) } else { None }
    }
    fn to_json(&self) -> String {
        match self {
            Val::Null => "null".to_string(),
            Val::Bool(b) => if *b { "true" } else { "false" }.to_string(),
            Val::Num(n) => {
                if !n.is_finite() { "0".to_string() }
                else if n.fract() == 0.0 && n.abs() < 9e15 { format!("{}", *n as i64) }
                else { format!("{}", n) }
            }
            Val::Str(s) => json_esc(s),
            Val::Arr(a) => {
                let parts: Vec<String> = a.iter().map(|v| v.to_json()).collect();
                format!("[{}]", parts.join(","))
            }
            Val::Obj(m) => {
                let parts: Vec<String> = m.iter().map(|(k, v)| format!("{}:{}", json_esc(k), v.to_json())).collect();
                format!("{{{}}}", parts.join(","))
            }
        }
    }
}

fn json_esc(s: &str) -> String {
    let mut out = String::with_capacity(s.len() + 2);
    out.push('"');
    for c in s.chars() {
        match c {
            '"' => out.push_str("\\\""),
            '\\' => out.push_str("\\\\"),
            '\n' => out.push_str("\\n"),
            '\r' => out.push_str("\\r"),
            '\t' => out.push_str("\\t"),
            c if (c as u32) < 0x20 => {
                use std::fmt::Write;
                let _ = write!(&mut out, "\\u{:04x}", c as u32);
            }
            _ => out.push(c),
        }
    }
    out.push('"');
    out
}

struct JP<'a> { b: &'a [u8], i: usize }
impl<'a> JP<'a> {
    fn ws(&mut self) {
        while self.i < self.b.len() && matches!(self.b[self.i], b' ' | b'\t' | b'\r' | b'\n') { self.i += 1; }
    }
    fn parse(&mut self) -> Option<Val> {
        self.ws();
        let &c = self.b.get(self.i)?;
        match c {
            b'{' => self.obj(),
            b'[' => self.arr(),
            b'"' => Some(Val::Str(self.str_lit()?)),
            b't' => { self.i += 4; Some(Val::Bool(true)) }
            b'f' => { self.i += 5; Some(Val::Bool(false)) }
            b'n' => { self.i += 4; Some(Val::Null) }
            _ => self.num(),
        }
    }
    fn obj(&mut self) -> Option<Val> {
        self.i += 1; self.ws();
        let mut m = BTreeMap::new();
        if self.b.get(self.i) == Some(&b'}') { self.i += 1; return Some(Val::Obj(m)); }
        loop {
            self.ws();
            let k = self.str_lit()?;
            self.ws();
            if self.b.get(self.i) != Some(&b':') { return None; }
            self.i += 1;
            let v = self.parse()?;
            m.insert(k, v);
            self.ws();
            match self.b.get(self.i)? {
                b',' => self.i += 1,
                b'}' => { self.i += 1; return Some(Val::Obj(m)); }
                _ => return None,
            }
        }
    }
    fn arr(&mut self) -> Option<Val> {
        self.i += 1; self.ws();
        let mut a = Vec::new();
        if self.b.get(self.i) == Some(&b']') { self.i += 1; return Some(Val::Arr(a)); }
        loop {
            a.push(self.parse()?);
            self.ws();
            match self.b.get(self.i)? {
                b',' => self.i += 1,
                b']' => { self.i += 1; return Some(Val::Arr(a)); }
                _ => return None,
            }
        }
    }
    fn str_lit(&mut self) -> Option<String> {
        if self.b.get(self.i) != Some(&b'"') { return None; }
        self.i += 1;
        let mut bytes = Vec::new();
        while self.i < self.b.len() {
            let c = self.b[self.i]; self.i += 1;
            if c == b'"' { return String::from_utf8(bytes).ok(); }
            if c == b'\\' && self.i < self.b.len() {
                let e = self.b[self.i]; self.i += 1;
                match e {
                    b'"' => bytes.push(b'"'),
                    b'\\' => bytes.push(b'\\'),
                    b'/' => bytes.push(b'/'),
                    b'b' => bytes.push(8),
                    b'f' => bytes.push(12),
                    b'n' => bytes.push(b'\n'),
                    b'r' => bytes.push(b'\r'),
                    b't' => bytes.push(b'\t'),
                    b'u' if self.i + 4 <= self.b.len() => {
                        let hx = std::str::from_utf8(&self.b[self.i..self.i+4]).ok()?;
                        self.i += 4;
                        let cp = u32::from_str_radix(hx, 16).ok()?;
                        if let Some(ch) = char::from_u32(cp) {
                            let mut tmp = [0u8; 4];
                            bytes.extend_from_slice(ch.encode_utf8(&mut tmp).as_bytes());
                        }
                    }
                    _ => bytes.push(e),
                }
            } else {
                bytes.push(c);
            }
        }
        None
    }
    fn num(&mut self) -> Option<Val> {
        let start = self.i;
        if self.b.get(self.i) == Some(&b'-') { self.i += 1; }
        while self.i < self.b.len() && matches!(self.b[self.i], b'0'..=b'9' | b'.' | b'e' | b'E' | b'+' | b'-') {
            self.i += 1;
        }
        let s = std::str::from_utf8(&self.b[start..self.i]).ok()?;
        Some(Val::Num(s.parse::<f64>().ok()?))
    }
}

fn parse_json(s: &str) -> Option<Val> {
    JP { b: s.as_bytes(), i: 0 }.parse()
}

// ---------- SQLite3 CLI (Hex literals -> zero SQL injection) ----------
fn sql_lit(v: &Val) -> String {
    match v {
        Val::Null => "NULL".to_string(),
        Val::Bool(b) => if *b { "1" } else { "0" }.to_string(),
        Val::Num(n) => {
            if !n.is_finite() { "0".to_string() }
            else if n.fract() == 0.0 && n.abs() < 9e15 { format!("{}", *n as i64) }
            else { format!("{}", n) }
        }
        Val::Str(s) => format!("CAST(X'{}' AS TEXT)", to_hex(s.as_bytes())),
        _ => format!("CAST(X'{}' AS TEXT)", to_hex(v.to_json().as_bytes())),
    }
}

struct AppState {
    bp: Val,
    fe_dir: PathBuf,
    db_path: String,
    sqlite_bin: String,
    secret: String,
}

impl AppState {
    fn exec_sql(&self, sql: &str, as_json: bool) -> Result<String, String> {
        let mut cmd = Command::new(&self.sqlite_bin);
        cmd.arg("-cmd").arg(".timeout 5000");
        if as_json { cmd.arg("-json"); }
        cmd.arg(&self.db_path).stdin(Stdio::piped()).stdout(Stdio::piped()).stderr(Stdio::piped());
        let mut child = cmd.spawn().map_err(|e| e.to_string())?;
        if let Some(mut sin) = child.stdin.take() {
            let _ = sin.write_all(sql.as_bytes());
        }
        let out = child.wait_with_output().map_err(|e| e.to_string())?;
        if !out.status.success() {
            let e = String::from_utf8_lossy(&out.stderr).trim().to_string();
            return Err(if e.is_empty() { String::from_utf8_lossy(&out.stdout).trim().to_string() } else { e });
        }
        Ok(String::from_utf8_lossy(&out.stdout).trim().to_string())
    }
    fn query_rows(&self, sql: &str) -> Result<Vec<Val>, String> {
        let raw = self.exec_sql(sql, true)?;
        if raw.is_empty() { return Ok(Vec::new()); }
        match parse_json(&raw) {
            Some(Val::Arr(a)) => Ok(a),
            _ => Err(format!("erro parse JSON sqlite3: {}", raw)),
        }
    }
    fn find_entity(&self, table: &str) -> Option<&BTreeMap<String, Val>> {
        let ents = self.bp.as_obj()?.get("entities")?.as_arr()?;
        for e in ents {
            if let Some(em) = e.as_obj() {
                if em.get("table").map(|v| v.as_str_lossy()).as_deref() == Some(table) {
                    return Some(em);
                }
            }
        }
        None
    }
    fn rules(&self) -> &[Val] {
        self.bp.as_obj().and_then(|m| m.get("rules")).and_then(|v| v.as_arr()).map(|v| v.as_slice()).unwrap_or(&[])
    }
    fn state_rule(&self, ename: &str) -> Option<&BTreeMap<String, Val>> {
        for r in self.rules() {
            if let Some(rm) = r.as_obj() {
                if rm.get("type").map(|v| v.as_str_lossy()).as_deref() == Some("state_transition")
                    && rm.get("entity").map(|v| v.as_str_lossy()).as_deref() == Some(ename) {
                    return Some(rm);
                }
            }
        }
        None
    }
}

fn check_op(actual: Option<&Val>, op: &str, expected: Option<&Val>) -> bool {
    if op == "non_empty" {
        return actual.map(|v| !v.as_str_lossy().trim().is_empty()).unwrap_or(false);
    }
    let Some(a) = actual else { return false; };
    let Some(e) = expected else { return false; };
    if let (Some(af), Some(ef)) = (a.as_f64(), e.as_f64()) {
        return match op {
            ">" => af > ef, ">=" => af >= ef, "<" => af < ef, "<=" => af <= ef,
            "==" => af == ef, "!=" => af != ef, _ => false,
        };
    }
    let (sa, se) = (a.as_str_lossy(), e.as_str_lossy());
    match op { "==" => sa == se, "!=" => sa != se, _ => false }
}

fn round2(v: f64) -> f64 { (v * 100.0).round() / 100.0 }

fn has_role(ent: &BTreeMap<String, Val>, key: &str, role: &str, def: &[&str]) -> bool {
    if let Some(Val::Arr(arr)) = ent.get(key) {
        return arr.iter().any(|x| x.as_str_lossy() == role);
    }
    def.iter().any(|&d| d == role)
}

fn err_json(msg: &str) -> String {
    let mut m = BTreeMap::new();
    m.insert("error".to_string(), Val::Str(msg.to_string()));
    Val::Obj(m).to_json()
}

fn errs_json(errs: Vec<String>) -> String {
    let mut m = BTreeMap::new();
    m.insert("errors".to_string(), Val::Arr(errs.into_iter().map(Val::Str).collect()));
    Val::Obj(m).to_json()
}

fn send_http(stream: &mut TcpStream, code: u16, ctype: &str, body: &[u8]) {
    let reason = match code {
        200 => "OK", 201 => "Created", 400 => "Bad Request",
        401 => "Unauthorized", 403 => "Forbidden", 404 => "Not Found", _ => "Internal Server Error",
    };
    let hdr = format!(
        "HTTP/1.1 {} {}\r\nContent-Type: {}\r\nContent-Length: {}\r\nConnection: close\r\n\r\n",
        code, reason, ctype, body.len()
    );
    let _ = stream.write_all(hdr.as_bytes());
    let _ = stream.write_all(body);
    let _ = stream.flush();
}

fn send_json(stream: &mut TcpStream, code: u16, json: &str) {
    send_http(stream, code, "application/json; charset=utf-8", json.as_bytes());
}

fn send_file(stream: &mut TcpStream, p: &Path, ctype: &str) {
    match fs::read(p) {
        Ok(b) => send_http(stream, 200, ctype, &b),
        Err(_) => send_json(stream, 404, &err_json("Arquivo nao encontrado")),
    }
}

fn read_request(stream: &mut TcpStream) -> Option<(String, String, BTreeMap<String, String>, Vec<u8>)> {
    let mut buf = Vec::new();
    let mut tmp = [0u8; 4096];
    let hdr_end;
    loop {
        let n = stream.read(&mut tmp).ok()?;
        if n == 0 { return None; }
        buf.extend_from_slice(&tmp[..n]);
        if let Some(pos) = buf.windows(4).position(|w| w == b"\r\n\r\n") {
            hdr_end = pos + 4;
            break;
        }
        if buf.len() > 65536 { return None; }
    }
    let hdr_str = String::from_utf8_lossy(&buf[..hdr_end - 4]).to_string();
    let mut lines = hdr_str.split("\r\n");
    let req_line = lines.next()?;
    let mut rp = req_line.split_whitespace();
    let method = rp.next()?.to_string();
    let raw_path = rp.next()?;
    let path = raw_path.split('?').next().unwrap_or("/").to_string();
    let mut headers = BTreeMap::new();
    for line in lines {
        if let Some(pos) = line.find(':') {
            headers.insert(line[..pos].trim().to_lowercase(), line[pos+1..].trim().to_string());
        }
    }
    let clen = headers.get("content-length").and_then(|v| v.parse::<usize>().ok()).unwrap_or(0).min(1_048_576);
    let mut body = buf[hdr_end..].to_vec();
    while body.len() < clen {
        let n = stream.read(&mut tmp).ok()?;
        if n == 0 { break; }
        body.extend_from_slice(&tmp[..n]);
    }
    body.truncate(clen);
    Some((method, path, headers, body))
}

fn handle_client(mut stream: TcpStream, st: Arc<AppState>) {
    let Some((method, path, headers, body_bytes)) = read_request(&mut stream) else { return; };
    let auth_user = || -> Option<(String, String)> {
        let hdr = headers.get("authorization")?;
        let tok = hdr.strip_prefix("Bearer ")?.trim();
        verify_token(tok, &st.secret)
    };
    let segs: Vec<&str> = path.strip_prefix("/api/").map(|s| s.split('/').collect()).unwrap_or_default();

    if method == "GET" {
        if path == "/" { return send_file(&mut stream, &st.fe_dir.join("index.html"), "text/html; charset=utf-8"); }
        if path == "/style.css" { return send_file(&mut stream, &st.fe_dir.join("style.css"), "text/css; charset=utf-8"); }
        if path == "/api_client.js" { return send_file(&mut stream, &st.fe_dir.join("api_client.js"), "application/javascript; charset=utf-8"); }
        if path == "/api/health" {
            let app = st.bp.as_obj().and_then(|m| m.get("app")).map(|v| v.as_str_lossy()).unwrap_or_default();
            let mut m = BTreeMap::new();
            m.insert("status".into(), Val::Str("ok".into()));
            m.insert("app".into(), Val::Str(app));
            m.insert("backend".into(), Val::Str("rust".into()));
            return send_json(&mut stream, 200, &Val::Obj(m).to_json());
        }
        if path == "/api/me" {
            let Some((u, r)) = auth_user() else { return send_json(&mut stream, 401, &err_json("Nao autenticado")); };
            let mut m = BTreeMap::new();
            m.insert("user".into(), Val::Str(u));
            m.insert("role".into(), Val::Str(r));
            return send_json(&mut stream, 200, &Val::Obj(m).to_json());
        }
        if segs.len() == 1 {
            if let Some(ent) = st.find_entity(segs[0]) {
                let Some((_, role)) = auth_user() else { return send_json(&mut stream, 401, &err_json("Nao autenticado")); };
                if !has_role(ent, "roles_read", &role, &["admin", "user"]) { return send_json(&mut stream, 403, &err_json("Sem permissao")); }
                let tbl = ent.get("table").unwrap().as_str_lossy();
                return match st.query_rows(&format!("SELECT * FROM {} ORDER BY id DESC;", tbl)) {
                    Ok(rows) => send_json(&mut stream, 200, &Val::Arr(rows).to_json()),
                    Err(e) => send_json(&mut stream, 500, &err_json(&e)),
                };
            }
        }
        if segs.len() == 2 && segs[1].chars().all(|c| c.is_ascii_digit()) {
            if let Some(ent) = st.find_entity(segs[0]) {
                let Some((_, role)) = auth_user() else { return send_json(&mut stream, 401, &err_json("Nao autenticado")); };
                if !has_role(ent, "roles_read", &role, &["admin", "user"]) { return send_json(&mut stream, 403, &err_json("Sem permissao")); }
                let tbl = ent.get("table").unwrap().as_str_lossy();
                return match st.query_rows(&format!("SELECT * FROM {} WHERE id = {};", tbl, segs[1])) {
                    Ok(rows) if !rows.is_empty() => send_json(&mut stream, 200, &rows[0].to_json()),
                    Ok(_) => send_json(&mut stream, 404, &err_json("Nao encontrado")),
                    Err(e) => send_json(&mut stream, 500, &err_json(&e)),
                };
            }
        }
    }

    if method == "POST" {
        let body_str = String::from_utf8_lossy(&body_bytes).to_string();
        let body_map = parse_json(&body_str).and_then(|v| if let Val::Obj(m) = v { Some(m) } else { None }).unwrap_or_default();

        if path == "/api/login" {
            let uname = body_map.get("username").map(|v| v.as_str_lossy().trim().to_string()).unwrap_or_default();
            let pwd = body_map.get("password").map(|v| v.as_str_lossy()).unwrap_or_default();
            let q = format!("SELECT id, username, password_hash, role FROM users WHERE username = {};", sql_lit(&Val::Str(uname.clone())));
            let rows = match st.query_rows(&q) {
                Ok(r) => r,
                Err(e) => return send_json(&mut stream, 500, &err_json(&e)),
            };
            if rows.is_empty() { return send_json(&mut stream, 401, &err_json("Credenciais invalidas")); }
            let urow = rows[0].as_obj().unwrap();
            let stored = urow.get("password_hash").map(|v| v.as_str_lossy()).unwrap_or_default();
            if !verify_password(&pwd, &stored) { return send_json(&mut stream, 401, &err_json("Credenciais invalidas")); }
            let role = urow.get("role").map(|v| v.as_str_lossy()).unwrap_or_default();
            let tok = create_token(&uname, &role, &st.secret);
            let mut m = BTreeMap::new();
            m.insert("token".into(), Val::Str(tok));
            m.insert("user".into(), Val::Str(uname));
            m.insert("role".into(), Val::Str(role));
            return send_json(&mut stream, 200, &Val::Obj(m).to_json());
        }

        if segs.len() == 1 {
            if let Some(ent) = st.find_entity(segs[0]) {
                let Some((uname, role)) = auth_user() else { return send_json(&mut stream, 401, &err_json("Nao autenticado")); };
                if !has_role(ent, "roles_write", &role, &["admin", "user"]) { return send_json(&mut stream, 403, &err_json("Sem permissao")); }
                let ename = ent.get("name").unwrap().as_str_lossy();
                let tbl = ent.get("table").unwrap().as_str_lossy();
                let fields = ent.get("fields").and_then(|v| v.as_arr()).unwrap();

                let mut auto_fields = HashSet::new();
                for r in st.rules() {
                    if let Some(rm) = r.as_obj() {
                        if rm.get("entity").map(|v| v.as_str_lossy()).as_deref() != Some(&ename) { continue; }
                        let rt = rm.get("type").map(|v| v.as_str_lossy()).unwrap_or_default();
                        if rt == "compute_if" || rt == "derive" {
                            if let Some(tf) = rm.get("target_field") { auto_fields.insert(tf.as_str_lossy()); }
                        }
                        if rt == "state_transition" {
                            if let Some(sf) = rm.get("field") { auto_fields.insert(sf.as_str_lossy()); }
                        }
                    }
                }

                let mut payload = BTreeMap::new();
                let mut errs = Vec::new();
                for f in fields {
                    let fm = f.as_obj().unwrap();
                    let fn_name = fm.get("name").unwrap().as_str_lossy();
                    let ft = fm.get("type").unwrap().as_str_lossy();
                    let req = !matches!(fm.get("required"), Some(Val::Bool(false)));
                    let raw = body_map.get(&fn_name);
                    let empty = match raw {
                        None | Some(Val::Null) => true,
                        Some(Val::Str(s)) => s.trim().is_empty(),
                        _ => false,
                    };
                    if empty {
                        if auto_fields.contains(&fn_name) {
                            payload.insert(fn_name, if ft == "str" { Val::Str(String::new()) } else { Val::Num(0.0) });
                            continue;
                        }
                        if req { errs.push(format!("Campo obrigatorio ausente: {}", fn_name)); }
                        continue;
                    }
                    let rv = raw.unwrap();
                    match ft.as_str() {
                        "int" => match rv.as_f64() {
                            Some(n) => { payload.insert(fn_name, Val::Num(n.trunc())); }
                            None => errs.push(format!("Tipo invalido para {}", fn_name)),
                        },
                        "float" => match rv.as_f64() {
                            Some(n) => { payload.insert(fn_name, Val::Num(n)); }
                            None => errs.push(format!("Tipo invalido para {}", fn_name)),
                        },
                        "bool" => {
                            let b = matches!(rv, Val::Bool(true));
                            payload.insert(fn_name, Val::Num(if b { 1.0 } else { 0.0 }));
                        }
                        _ => { payload.insert(fn_name, Val::Str(rv.as_str_lossy().trim().to_string())); }
                    }
                }
                if !errs.is_empty() { return send_json(&mut stream, 400, &errs_json(errs)); }

                // DSL Rules: 1) initial state 2) validate 3) compute_if 4) derive
                if let Some(sr) = st.state_rule(&ename) {
                    if let (Some(sf), Some(iv)) = (sr.get("field"), sr.get("initial")) {
                        payload.insert(sf.as_str_lossy(), iv.clone());
                    }
                }
                let mut r_errs = Vec::new();
                for r in st.rules() {
                    if let Some(rm) = r.as_obj() {
                        if rm.get("type").map(|v| v.as_str_lossy()).as_deref() == Some("validate")
                            && rm.get("entity").map(|v| v.as_str_lossy()).as_deref() == Some(&ename) {
                            let fld = rm.get("field").unwrap().as_str_lossy();
                            let op = rm.get("op").unwrap().as_str_lossy();
                            if !check_op(payload.get(&fld), &op, rm.get("value")) {
                                let msg = rm.get("message").map(|v| v.as_str_lossy()).unwrap_or_else(|| format!("Regra invalida em {}", fld));
                                r_errs.push(msg);
                            }
                        }
                    }
                }
                if !r_errs.is_empty() { return send_json(&mut stream, 400, &errs_json(r_errs)); }

                for r in st.rules() {
                    if let Some(rm) = r.as_obj() {
                        if rm.get("type").map(|v| v.as_str_lossy()).as_deref() == Some("compute_if")
                            && rm.get("entity").map(|v| v.as_str_lossy()).as_deref() == Some(&ename) {
                            let wf = rm.get("when_field").unwrap().as_str_lossy();
                            let op = rm.get("op").unwrap().as_str_lossy();
                            let tf = rm.get("target_field").unwrap().as_str_lossy();
                            if check_op(payload.get(&wf), &op, rm.get("threshold")) {
                                let formula = rm.get("formula").map(|v| v.as_str_lossy()).unwrap_or_default();
                                if formula == "percent_of" {
                                    let sf = rm.get("source_field").unwrap().as_str_lossy();
                                    let sv = payload.get(&sf).and_then(|v| v.as_f64()).unwrap_or(0.0);
                                    let fac = rm.get("factor").and_then(|v| v.as_f64()).unwrap_or(0.0);
                                    payload.insert(tf, Val::Num(round2(sv * fac)));
                                } else if formula == "set_value" {
                                    payload.insert(tf, rm.get("then_value").cloned().unwrap_or(Val::Null));
                                } else {
                                    payload.insert(tf, rm.get("else_value").cloned().unwrap_or(Val::Num(0.0)));
                                }
                            } else {
                                payload.insert(tf, rm.get("else_value").cloned().unwrap_or(Val::Num(0.0)));
                            }
                        }
                    }
                }

                for r in st.rules() {
                    if let Some(rm) = r.as_obj() {
                        if rm.get("type").map(|v| v.as_str_lossy()).as_deref() == Some("derive")
                            && rm.get("entity").map(|v| v.as_str_lossy()).as_deref() == Some(&ename) {
                            let tf = rm.get("target_field").unwrap().as_str_lossy();
                            let lv = rm.get("left").and_then(|k| payload.get(&k.as_str_lossy())).and_then(|v| v.as_f64()).unwrap_or(0.0);
                            let rv = rm.get("right").and_then(|k| payload.get(&k.as_str_lossy())).and_then(|v| v.as_f64()).unwrap_or(0.0);
                            let expr = rm.get("expr").map(|v| v.as_str_lossy()).unwrap_or_default();
                            let res = match expr.as_str() { "add" => lv + rv, "sub" => lv - rv, "mul" => lv * rv, _ => 0.0 };
                            payload.insert(tf, Val::Num(round2(res)));
                        }
                    }
                }

                let mut cols = Vec::new();
                let mut vals = Vec::new();
                for f in fields {
                    let fn_name = f.as_obj().unwrap().get("name").unwrap().as_str_lossy();
                    cols.push(fn_name.clone());
                    vals.push(sql_lit(payload.get(&fn_name).unwrap_or(&Val::Null)));
                }
                cols.push("owner".to_string());
                vals.push(sql_lit(&Val::Str(uname)));
                let sql = format!(
                    "INSERT INTO {} ({}) VALUES ({}); SELECT * FROM {} WHERE id = last_insert_rowid();",
                    tbl, cols.join(", "), vals.join(", "), tbl
                );
                return match st.query_rows(&sql) {
                    Ok(rows) if !rows.is_empty() => send_json(&mut stream, 201, &rows[0].to_json()),
                    Ok(_) => send_json(&mut stream, 500, &err_json("Falha ao inserir")),
                    Err(e) => send_json(&mut stream, 500, &err_json(&e)),
                };
            }
        }

        if segs.len() == 3 && segs[2] == "transition" && segs[1].chars().all(|c| c.is_ascii_digit()) {
            if let Some(ent) = st.find_entity(segs[0]) {
                let Some((_, role)) = auth_user() else { return send_json(&mut stream, 401, &err_json("Nao autenticado")); };
                if !has_role(ent, "roles_write", &role, &["admin", "user"]) { return send_json(&mut stream, 403, &err_json("Sem permissao")); }
                let ename = ent.get("name").unwrap().as_str_lossy();
                let tbl = ent.get("table").unwrap().as_str_lossy();
                let Some(sr) = st.state_rule(&ename) else { return send_json(&mut stream, 400, &err_json("Entidade sem maquina de estados")); };
                let sf = sr.get("field").unwrap().as_str_lossy();
                let rows = match st.query_rows(&format!("SELECT * FROM {} WHERE id = {};", tbl, segs[1])) {
                    Ok(r) => r, Err(e) => return send_json(&mut stream, 500, &err_json(&e)),
                };
                if rows.is_empty() { return send_json(&mut stream, 404, &err_json("Registro nao encontrado")); }
                let cur = rows[0].as_obj().and_then(|m| m.get(&sf)).map(|v| v.as_str_lossy()).unwrap_or_default();
                let nxt = body_map.get("next").map(|v| v.as_str_lossy().trim().to_string()).unwrap_or_default();
                let allowed = sr.get("transitions").and_then(|t| t.as_obj()).and_then(|tm| tm.get(&cur)).and_then(|v| v.as_arr());
                let ok = allowed.map(|a| a.iter().any(|x| x.as_str_lossy() == nxt)).unwrap_or(false);
                if !ok { return send_json(&mut stream, 400, &err_json(&format!("Transicao invalida: {} -> {}", cur, nxt))); }
                let sql = format!("UPDATE {} SET {} = {} WHERE id = {}; SELECT * FROM {} WHERE id = {};",
                    tbl, sf, sql_lit(&Val::Str(nxt)), segs[1], tbl, segs[1]);
                return match st.query_rows(&sql) {
                    Ok(u) if !u.is_empty() => send_json(&mut stream, 200, &u[0].to_json()),
                    Ok(_) => send_json(&mut stream, 500, &err_json("Falha ao atualizar")),
                    Err(e) => send_json(&mut stream, 500, &err_json(&e)),
                };
            }
        }
    }

    if method == "DELETE" && segs.len() == 2 && segs[1].chars().all(|c| c.is_ascii_digit()) {
        if let Some(ent) = st.find_entity(segs[0]) {
            let Some((_, role)) = auth_user() else { return send_json(&mut stream, 401, &err_json("Nao autenticado")); };
            if !has_role(ent, "roles_delete", &role, &["admin"]) { return send_json(&mut stream, 403, &err_json("Somente admin pode excluir")); }
            let tbl = ent.get("table").unwrap().as_str_lossy();
            let sql = format!("DELETE FROM {} WHERE id = {}; SELECT changes() AS deleted_count;", tbl, segs[1]);
            return match st.query_rows(&sql) {
                Ok(rows) if !rows.is_empty() && rows[0].as_obj().and_then(|m| m.get("deleted_count")).and_then(|v| v.as_f64()).unwrap_or(0.0) > 0.0 => {
                    send_json(&mut stream, 200, "{\"deleted\":true}")
                }
                Ok(_) => send_json(&mut stream, 404, &err_json("Nao encontrado")),
                Err(e) => send_json(&mut stream, 500, &err_json(&e)),
            };
        }
    }

    send_json(&mut stream, 404, &err_json("Rota inexistente"));
}

fn main() {
    let args: Vec<String> = env::args().collect();
    let mut host = "127.0.0.1".to_string();
    let mut port = "8080".to_string();
    let mut db_arg = String::new();
    let mut i = 1;
    while i < args.len() {
        match args[i].as_str() {
            "--host" if i + 1 < args.len() => { host = args[i+1].clone(); i += 2; }
            "--port" if i + 1 < args.len() => { port = args[i+1].clone(); i += 2; }
            "--db" if i + 1 < args.len() => { db_arg = args[i+1].clone(); i += 2; }
            _ => i += 1,
        }
    }

    let mut base_dir = env::current_exe().ok().and_then(|p| p.parent().map(|d| d.to_path_buf())).unwrap_or_else(|| PathBuf::from("."));
    if !base_dir.join("blueprint.json").exists() {
        base_dir = env::current_dir().unwrap_or_else(|_| PathBuf::from("."));
    }
    let bp_txt = fs::read_to_string(base_dir.join("blueprint.json")).expect("erro lendo blueprint.json");
    let bp = parse_json(&bp_txt).expect("erro parse blueprint.json");
    let db_path = if db_arg.is_empty() { base_dir.join("app.db").to_string_lossy().to_string() } else { db_arg };
    let sqlite_bin = env::var("MEA_SQLITE3").ok().filter(|s| !s.is_empty()).unwrap_or_else(|| "sqlite3".to_string());
    let secret = env::var("MEA_APP_SECRET").ok().filter(|s| !s.is_empty()).unwrap_or_else(|| to_hex(&random_bytes(32)));

    let st = Arc::new(AppState {
        bp,
        fe_dir: base_dir.join("frontend"),
        db_path,
        sqlite_bin,
        secret,
    });

    let schema = fs::read_to_string(base_dir.join("schema.sql")).expect("erro lendo schema.sql");
    let init_sql = format!(
        "{}\nINSERT OR IGNORE INTO users (username, password_hash, role) VALUES ({}, {}, {});\nINSERT OR IGNORE INTO users (username, password_hash, role) VALUES ({}, {}, {});\n",
        schema,
        sql_lit(&Val::Str("admin".into())), sql_lit(&Val::Str(hash_password("Admin@123"))), sql_lit(&Val::Str("admin".into())),
        sql_lit(&Val::Str("operador".into())), sql_lit(&Val::Str(hash_password("User@123"))), sql_lit(&Val::Str("user".into()))
    );
    st.exec_sql(&init_sql, false).expect("falha inicializando SQLite");

    let listener = TcpListener::bind(format!("{}:{}", host, port)).expect("falha bind TCP");
    let real_port = listener.local_addr().unwrap().port();
    println!("READY {}", real_port);
    let _ = std::io::stdout().flush();

    for conn in listener.incoming() {
        if let Ok(stream) = conn {
            let st_c = Arc::clone(&st);
            thread::spawn(move || handle_client(stream, st_c));
        }
    }
}
