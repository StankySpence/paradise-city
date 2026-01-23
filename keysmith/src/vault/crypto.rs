//! Cryptographic operations for vault encryption
//!
//! Uses AES-256-GCM for credential encryption with random nonces.

use aes_gcm::{
    aead::{Aead, KeyInit, OsRng},
    Aes256Gcm, Nonce,
};
use rand::RngCore;
use zeroize::Zeroizing;

use crate::Result;

/// Nonce size for AES-GCM (96 bits)
const NONCE_SIZE: usize = 12;

/// Key size for AES-256 (256 bits)
const KEY_SIZE: usize = 32;

/// Cryptographic operations handler
pub struct Crypto {
    _private: (),
}

impl Crypto {
    pub fn new() -> Self {
        Self { _private: () }
    }

    /// Generate a new random master key
    pub fn generate_key(&self) -> Zeroizing<Vec<u8>> {
        let mut key = Zeroizing::new(vec![0u8; KEY_SIZE]);
        OsRng.fill_bytes(&mut key);
        key
    }

    /// Encrypt data with the given key
    ///
    /// Returns nonce || ciphertext
    pub fn encrypt(&self, plaintext: &[u8], key: &[u8]) -> Result<Vec<u8>> {
        if key.len() != KEY_SIZE {
            anyhow::bail!("Invalid key size: expected {}, got {}", KEY_SIZE, key.len());
        }

        let cipher = Aes256Gcm::new_from_slice(key)
            .map_err(|e| anyhow::anyhow!("Failed to create cipher: {}", e))?;

        // Generate random nonce
        let mut nonce_bytes = [0u8; NONCE_SIZE];
        OsRng.fill_bytes(&mut nonce_bytes);
        let nonce = Nonce::from_slice(&nonce_bytes);

        // Encrypt
        let ciphertext = cipher
            .encrypt(nonce, plaintext)
            .map_err(|e| anyhow::anyhow!("Encryption failed: {}", e))?;

        // Prepend nonce to ciphertext
        let mut result = Vec::with_capacity(NONCE_SIZE + ciphertext.len());
        result.extend_from_slice(&nonce_bytes);
        result.extend_from_slice(&ciphertext);

        Ok(result)
    }

    /// Decrypt data with the given key
    ///
    /// Expects nonce || ciphertext format
    pub fn decrypt(&self, data: &[u8], key: &[u8]) -> Result<Vec<u8>> {
        if key.len() != KEY_SIZE {
            anyhow::bail!("Invalid key size: expected {}, got {}", KEY_SIZE, key.len());
        }

        if data.len() < NONCE_SIZE {
            anyhow::bail!("Data too short to contain nonce");
        }

        let cipher = Aes256Gcm::new_from_slice(key)
            .map_err(|e| anyhow::anyhow!("Failed to create cipher: {}", e))?;

        // Split nonce and ciphertext
        let (nonce_bytes, ciphertext) = data.split_at(NONCE_SIZE);
        let nonce = Nonce::from_slice(nonce_bytes);

        // Decrypt
        let plaintext = cipher
            .decrypt(nonce, ciphertext)
            .map_err(|e| anyhow::anyhow!("Decryption failed: {}", e))?;

        Ok(plaintext)
    }

    /// Derive a key from a password using Argon2id
    #[allow(dead_code)]
    pub fn derive_key(&self, password: &str, salt: &[u8]) -> Result<Zeroizing<Vec<u8>>> {
        use argon2::{password_hash::SaltString, Argon2, PasswordHasher};

        let salt_string = SaltString::encode_b64(salt)
            .map_err(|e| anyhow::anyhow!("Invalid salt: {}", e))?;

        let argon2 = Argon2::default();

        let hash = argon2
            .hash_password(password.as_bytes(), &salt_string)
            .map_err(|e| anyhow::anyhow!("Key derivation failed: {}", e))?;

        let hash_bytes = hash.hash.ok_or_else(|| anyhow::anyhow!("No hash output"))?;

        // Take first 32 bytes for key
        let mut key = Zeroizing::new(vec![0u8; KEY_SIZE]);
        key.copy_from_slice(&hash_bytes.as_bytes()[..KEY_SIZE]);

        Ok(key)
    }
}

impl Default for Crypto {
    fn default() -> Self {
        Self::new()
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_encrypt_decrypt_roundtrip() {
        let crypto = Crypto::new();
        let key = crypto.generate_key();
        let plaintext = b"Hello, Keysmith!";

        let encrypted = crypto.encrypt(plaintext, &key).unwrap();
        let decrypted = crypto.decrypt(&encrypted, &key).unwrap();

        assert_eq!(plaintext.as_slice(), decrypted.as_slice());
    }

    #[test]
    fn test_different_nonces() {
        let crypto = Crypto::new();
        let key = crypto.generate_key();
        let plaintext = b"Hello, Keysmith!";

        let encrypted1 = crypto.encrypt(plaintext, &key).unwrap();
        let encrypted2 = crypto.encrypt(plaintext, &key).unwrap();

        // Same plaintext should produce different ciphertexts (different nonces)
        assert_ne!(encrypted1, encrypted2);

        // But both should decrypt to same plaintext
        assert_eq!(
            crypto.decrypt(&encrypted1, &key).unwrap(),
            crypto.decrypt(&encrypted2, &key).unwrap()
        );
    }

    #[test]
    fn test_wrong_key_fails() {
        let crypto = Crypto::new();
        let key1 = crypto.generate_key();
        let key2 = crypto.generate_key();
        let plaintext = b"Hello, Keysmith!";

        let encrypted = crypto.encrypt(plaintext, &key1).unwrap();
        let result = crypto.decrypt(&encrypted, &key2);

        assert!(result.is_err());
    }
}
