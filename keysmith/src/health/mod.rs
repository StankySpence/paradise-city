//! Health check module
//!
//! Provides health checking capabilities for credentials using
//! provider-specific validation methods.

use reqwest::Client;
use std::time::Duration;

use crate::providers::{get_spec, HealthCheckSpec};
use crate::vault::HealthStatus;
use crate::Result;

/// Health checker for credentials
pub struct HealthChecker {
    client: Client,
}

impl HealthChecker {
    pub fn new() -> Self {
        let client = Client::builder()
            .timeout(Duration::from_secs(10))
            .build()
            .expect("Failed to create HTTP client");

        Self { client }
    }

    /// Check the health of a credential
    pub async fn check(&self, provider: &str, value: &str) -> Result<HealthStatus> {
        // Try to get provider spec
        let spec = match get_spec(provider, &crate::default_vault_path().join("providers")) {
            Ok(s) => s,
            Err(_) => {
                // Unknown provider - can't check health
                return Ok(HealthStatus::Unknown);
            }
        };

        // Get health check spec
        let health_spec = match spec.health_check {
            Some(h) if h.method != "none" => h,
            _ => return Ok(HealthStatus::Unknown),
        };

        // Perform the check
        self.perform_check(&health_spec, value).await
    }

    async fn perform_check(&self, spec: &HealthCheckSpec, value: &str) -> Result<HealthStatus> {
        match spec.method.as_str() {
            "api_call" => self.check_api_call(spec, value).await,
            "http_status" => self.check_http_status(spec, value).await,
            "jwt_decode" => self.check_jwt(value),
            _ => Ok(HealthStatus::Unknown),
        }
    }

    async fn check_api_call(&self, spec: &HealthCheckSpec, value: &str) -> Result<HealthStatus> {
        let endpoint = match &spec.endpoint {
            Some(e) => e,
            None => return Ok(HealthStatus::Unknown),
        };

        // Build auth header
        let auth_value = match (&spec.auth_prefix, &spec.auth_header) {
            (Some(prefix), Some(_)) => format!("{}{}", prefix, value),
            (None, Some(_)) => value.to_string(),
            _ => value.to_string(),
        };

        let auth_header = spec.auth_header.as_deref().unwrap_or("Authorization");

        // Build request
        let mut request = if spec.test_payload.is_some() {
            self.client.post(endpoint)
        } else {
            self.client.get(endpoint)
        };

        request = request.header(auth_header, &auth_value);

        // Add payload if present
        if let Some(payload) = &spec.test_payload {
            request = request
                .header("Content-Type", "application/json")
                .body(payload.clone());
        }

        // For Anthropic, add required headers
        if endpoint.contains("anthropic.com") {
            request = request
                .header("anthropic-version", "2023-06-01")
                .header("Content-Type", "application/json");
        }

        // Execute request
        let response = match request.send().await {
            Ok(r) => r,
            Err(e) => {
                if e.is_timeout() {
                    return Ok(HealthStatus::Error("Timeout".into()));
                }
                return Ok(HealthStatus::Error(format!("Connection error: {}", e)));
            }
        };

        let status = response.status().as_u16();
        let success_codes = spec.success_codes.as_ref().map(|c| c.as_slice()).unwrap_or(&[200]);

        if success_codes.contains(&status) {
            Ok(HealthStatus::Healthy)
        } else if status == 401 || status == 403 {
            Ok(HealthStatus::Revoked)
        } else {
            Ok(HealthStatus::Error(format!("HTTP {}", status)))
        }
    }

    async fn check_http_status(&self, spec: &HealthCheckSpec, value: &str) -> Result<HealthStatus> {
        // Same as api_call but only checks status code
        self.check_api_call(spec, value).await
    }

    fn check_jwt(&self, value: &str) -> Result<HealthStatus> {
        // Simple JWT expiration check
        let parts: Vec<&str> = value.split('.').collect();
        if parts.len() != 3 {
            return Ok(HealthStatus::Unknown);
        }

        // Decode payload (base64)
        let payload = match base64_decode(parts[1]) {
            Ok(p) => p,
            Err(_) => return Ok(HealthStatus::Unknown),
        };

        // Parse JSON
        let json: serde_json::Value = match serde_json::from_slice(&payload) {
            Ok(j) => j,
            Err(_) => return Ok(HealthStatus::Unknown),
        };

        // Check exp claim
        if let Some(exp) = json.get("exp").and_then(|e| e.as_i64()) {
            let now = chrono::Utc::now().timestamp();
            if exp < now {
                return Ok(HealthStatus::Expired);
            }
            // Warn if expiring in 7 days
            if exp < now + (7 * 24 * 60 * 60) {
                return Ok(HealthStatus::Expiring);
            }
        }

        Ok(HealthStatus::Healthy)
    }
}

impl Default for HealthChecker {
    fn default() -> Self {
        Self::new()
    }
}

/// Simple base64 decode (URL-safe)
fn base64_decode(input: &str) -> Result<Vec<u8>> {
    use base64::{engine::general_purpose::URL_SAFE_NO_PAD, Engine};

    // Pad if necessary
    let padded = match input.len() % 4 {
        2 => format!("{}==", input),
        3 => format!("{}=", input),
        _ => input.to_string(),
    };

    URL_SAFE_NO_PAD
        .decode(&padded)
        .or_else(|_| {
            // Try standard base64
            use base64::engine::general_purpose::STANDARD;
            STANDARD.decode(&padded)
        })
        .map_err(|e| anyhow::anyhow!("Base64 decode error: {}", e))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[tokio::test]
    async fn test_health_checker_unknown_provider() {
        let checker = HealthChecker::new();
        let status = checker.check("unknown_provider_xyz", "some_key").await.unwrap();
        assert!(matches!(status, HealthStatus::Unknown));
    }
}
