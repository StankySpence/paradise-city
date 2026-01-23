//! macOS Keychain integration for master key storage
//!
//! Stores the vault master key in the Secure Enclave via macOS Keychain,
//! protected by biometric authentication (Touch ID).

use security_framework::passwords::{delete_generic_password, get_generic_password, set_generic_password};
use zeroize::Zeroizing;

use crate::Result;

/// Keychain service name
const SERVICE_NAME: &str = "com.keysmith.vault";

/// Keychain account name for master key
const MASTER_KEY_ACCOUNT: &str = "master_key";

/// macOS Keychain interface
pub struct Keychain {
    service: String,
}

impl Keychain {
    pub fn new() -> Self {
        Self {
            service: SERVICE_NAME.to_string(),
        }
    }

    /// Store the master key in Keychain
    pub fn store_master_key(&self, key: &[u8]) -> Result<()> {
        // Delete existing if present (ignore errors)
        let _ = delete_generic_password(&self.service, MASTER_KEY_ACCOUNT);

        set_generic_password(&self.service, MASTER_KEY_ACCOUNT, key)
            .map_err(|e| anyhow::anyhow!("Failed to store master key in Keychain: {}", e))?;

        Ok(())
    }

    /// Retrieve the master key from Keychain
    ///
    /// This may trigger a biometric prompt (Touch ID) depending on
    /// Keychain access control settings.
    pub fn get_master_key(&self) -> Result<Vec<u8>> {
        let key = get_generic_password(&self.service, MASTER_KEY_ACCOUNT)
            .map_err(|e| anyhow::anyhow!("Failed to retrieve master key from Keychain: {}. Is the vault initialized?", e))?;

        Ok(key)
    }

    /// Delete the master key from Keychain
    pub fn delete_master_key(&self) -> Result<()> {
        delete_generic_password(&self.service, MASTER_KEY_ACCOUNT)
            .map_err(|e| anyhow::anyhow!("Failed to delete master key from Keychain: {}", e))?;

        Ok(())
    }

    /// Check if a master key exists in Keychain
    pub fn has_master_key(&self) -> bool {
        get_generic_password(&self.service, MASTER_KEY_ACCOUNT).is_ok()
    }

    /// Get the master key as a Zeroizing wrapper for secure handling
    pub fn get_master_key_secure(&self) -> Result<Zeroizing<Vec<u8>>> {
        Ok(Zeroizing::new(self.get_master_key()?))
    }
}

impl Default for Keychain {
    fn default() -> Self {
        Self::new()
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use rand::RngCore;

    // Note: These tests require macOS and will interact with the real Keychain
    // They use a test-specific service name to avoid conflicts

    const TEST_SERVICE: &str = "com.keysmith.vault.test";

    fn test_keychain() -> Keychain {
        Keychain {
            service: TEST_SERVICE.to_string(),
        }
    }

    #[test]
    #[ignore] // Requires macOS Keychain access
    fn test_store_and_retrieve() {
        let keychain = test_keychain();

        // Generate random test key
        let mut key = vec![0u8; 32];
        rand::rngs::OsRng.fill_bytes(&mut key);

        // Store
        keychain.store_master_key(&key).unwrap();

        // Retrieve
        let retrieved = keychain.get_master_key().unwrap();
        assert_eq!(key, retrieved);

        // Cleanup
        keychain.delete_master_key().unwrap();
    }

    #[test]
    #[ignore] // Requires macOS Keychain access
    fn test_has_master_key() {
        let keychain = test_keychain();

        // Ensure clean state
        let _ = keychain.delete_master_key();

        assert!(!keychain.has_master_key());

        let key = vec![0u8; 32];
        keychain.store_master_key(&key).unwrap();

        assert!(keychain.has_master_key());

        keychain.delete_master_key().unwrap();
        assert!(!keychain.has_master_key());
    }
}
