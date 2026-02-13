//! Provider specifications module
//!
//! Defines how Keysmith interacts with different service providers,
//! including health check methods, key formats, and refresh logic.

use serde::{Deserialize, Serialize};
use std::path::Path;

use crate::Result;

/// Provider specification
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ProviderSpec {
    pub provider: ProviderInfo,
    #[serde(default)]
    pub health_check: Option<HealthCheckSpec>,
    #[serde(default)]
    pub expiration: Option<ExpirationSpec>,
    #[serde(default)]
    pub rotation: Option<RotationSpec>,
}

/// Basic provider information
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ProviderInfo {
    pub id: String,
    pub name: String,
    #[serde(rename = "type")]
    pub credential_type: String,
    #[serde(default)]
    pub key_format: Option<String>,
    #[serde(default)]
    pub docs_url: Option<String>,
    #[serde(default)]
    pub console_url: Option<String>,
}

/// Health check specification
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct HealthCheckSpec {
    pub method: String, // api_call, http_status, jwt_decode
    #[serde(default)]
    pub endpoint: Option<String>,
    #[serde(default)]
    pub test_payload: Option<String>,
    #[serde(default)]
    pub success_codes: Option<Vec<u16>>,
    #[serde(default)]
    pub auth_header: Option<String>,
    #[serde(default)]
    pub auth_prefix: Option<String>,
}

/// Expiration specification
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ExpirationSpec {
    #[serde(rename = "type")]
    pub expiry_type: String, // none, jwt, fixed_days, manual
    #[serde(default)]
    pub default_days: Option<i64>,
    #[serde(default)]
    pub warning_days: Option<i64>,
}

/// Rotation specification
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct RotationSpec {
    pub supported: bool,
    #[serde(default)]
    pub api_endpoint: Option<String>,
    #[serde(default)]
    pub manual_url: Option<String>,
    #[serde(default)]
    pub instructions: Option<String>,
}

/// Provider summary for listing
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ProviderSummary {
    pub id: String,
    pub name: String,
    pub builtin: bool,
}

/// Get list of built-in providers
pub fn list_builtin() -> Vec<ProviderSummary> {
    BUILTIN_PROVIDERS
        .iter()
        .map(|(id, name)| ProviderSummary {
            id: id.to_string(),
            name: name.to_string(),
            builtin: true,
        })
        .collect()
}

/// Get list of custom providers
pub fn list_custom(providers_dir: &Path) -> Result<Vec<ProviderSummary>> {
    let mut providers = vec![];

    if !providers_dir.exists() {
        return Ok(providers);
    }

    for entry in std::fs::read_dir(providers_dir)? {
        let entry = entry?;
        let path = entry.path();

        if path.extension().map(|e| e == "toml").unwrap_or(false) {
            if let Ok(content) = std::fs::read_to_string(&path) {
                if let Ok(spec) = toml::from_str::<ProviderSpec>(&content) {
                    providers.push(ProviderSummary {
                        id: spec.provider.id,
                        name: spec.provider.name,
                        builtin: false,
                    });
                }
            }
        }
    }

    Ok(providers)
}

/// Get a provider specification
pub fn get_spec(id: &str, providers_dir: &Path) -> Result<ProviderSpec> {
    // Check custom providers first
    let custom_path = providers_dir.join(format!("{}.toml", id));
    if custom_path.exists() {
        let content = std::fs::read_to_string(&custom_path)?;
        return Ok(toml::from_str(&content)?);
    }

    // Return built-in spec
    get_builtin_spec(id)
}

/// Built-in provider IDs and names
const BUILTIN_PROVIDERS: &[(&str, &str)] = &[
    ("anthropic", "Anthropic"),
    ("openai", "OpenAI"),
    ("github", "GitHub"),
    ("vercel", "Vercel"),
    ("railway", "Railway"),
    ("stripe", "Stripe"),
    ("aws", "AWS"),
    ("supabase", "Supabase"),
    ("cloudflare", "Cloudflare"),
    ("netlify", "Netlify"),
    ("openrouter", "OpenRouter"),
    ("groq", "Groq"),
    ("together", "Together AI"),
    ("replicate", "Replicate"),
    ("huggingface", "Hugging Face"),
];

/// Get built-in provider specification
fn get_builtin_spec(id: &str) -> Result<ProviderSpec> {
    match id {
        "anthropic" => Ok(spec_anthropic()),
        "openai" => Ok(spec_openai()),
        "github" => Ok(spec_github()),
        "vercel" => Ok(spec_vercel()),
        "railway" => Ok(spec_railway()),
        "stripe" => Ok(spec_stripe()),
        "aws" => Ok(spec_aws()),
        "supabase" => Ok(spec_supabase()),
        "cloudflare" => Ok(spec_cloudflare()),
        "netlify" => Ok(spec_netlify()),
        "openrouter" => Ok(spec_openrouter()),
        "groq" => Ok(spec_groq()),
        "together" => Ok(spec_together()),
        "replicate" => Ok(spec_replicate()),
        "huggingface" => Ok(spec_huggingface()),
        _ => anyhow::bail!("Unknown provider: {}. Use 'ks providers add' to add custom providers.", id),
    }
}

fn spec_anthropic() -> ProviderSpec {
    ProviderSpec {
        provider: ProviderInfo {
            id: "anthropic".into(),
            name: "Anthropic".into(),
            credential_type: "api_key".into(),
            key_format: Some("sk-ant-api03-*".into()),
            docs_url: Some("https://docs.anthropic.com/en/api/getting-started".into()),
            console_url: Some("https://console.anthropic.com/settings/keys".into()),
        },
        health_check: Some(HealthCheckSpec {
            method: "api_call".into(),
            endpoint: Some("https://api.anthropic.com/v1/messages".into()),
            test_payload: Some(r#"{"model":"claude-haiku-4-5-20251001","max_tokens":1,"messages":[{"role":"user","content":"hi"}]}"#.into()),
            success_codes: Some(vec![200]),
            auth_header: Some("x-api-key".into()),
            auth_prefix: None,
        }),
        expiration: Some(ExpirationSpec {
            expiry_type: "none".into(),
            default_days: None,
            warning_days: None,
        }),
        rotation: Some(RotationSpec {
            supported: false,
            api_endpoint: None,
            manual_url: Some("https://console.anthropic.com/settings/keys".into()),
            instructions: Some("Create a new key and revoke the old one".into()),
        }),
    }
}

fn spec_openai() -> ProviderSpec {
    ProviderSpec {
        provider: ProviderInfo {
            id: "openai".into(),
            name: "OpenAI".into(),
            credential_type: "api_key".into(),
            key_format: Some("sk-*".into()),
            docs_url: Some("https://platform.openai.com/docs/api-reference".into()),
            console_url: Some("https://platform.openai.com/api-keys".into()),
        },
        health_check: Some(HealthCheckSpec {
            method: "api_call".into(),
            endpoint: Some("https://api.openai.com/v1/models".into()),
            test_payload: None,
            success_codes: Some(vec![200]),
            auth_header: Some("Authorization".into()),
            auth_prefix: Some("Bearer ".into()),
        }),
        expiration: Some(ExpirationSpec {
            expiry_type: "none".into(),
            default_days: None,
            warning_days: None,
        }),
        rotation: Some(RotationSpec {
            supported: false,
            api_endpoint: None,
            manual_url: Some("https://platform.openai.com/api-keys".into()),
            instructions: Some("Create a new key and delete the old one".into()),
        }),
    }
}

fn spec_github() -> ProviderSpec {
    ProviderSpec {
        provider: ProviderInfo {
            id: "github".into(),
            name: "GitHub".into(),
            credential_type: "api_key".into(),
            key_format: Some("ghp_* or github_pat_*".into()),
            docs_url: Some("https://docs.github.com/en/rest".into()),
            console_url: Some("https://github.com/settings/tokens".into()),
        },
        health_check: Some(HealthCheckSpec {
            method: "api_call".into(),
            endpoint: Some("https://api.github.com/user".into()),
            test_payload: None,
            success_codes: Some(vec![200]),
            auth_header: Some("Authorization".into()),
            auth_prefix: Some("Bearer ".into()),
        }),
        expiration: Some(ExpirationSpec {
            expiry_type: "manual".into(),
            default_days: Some(90),
            warning_days: Some(14),
        }),
        rotation: Some(RotationSpec {
            supported: false,
            api_endpoint: None,
            manual_url: Some("https://github.com/settings/tokens".into()),
            instructions: Some("Generate new token with same scopes".into()),
        }),
    }
}

fn spec_vercel() -> ProviderSpec {
    ProviderSpec {
        provider: ProviderInfo {
            id: "vercel".into(),
            name: "Vercel".into(),
            credential_type: "api_key".into(),
            key_format: None,
            docs_url: Some("https://vercel.com/docs/rest-api".into()),
            console_url: Some("https://vercel.com/account/tokens".into()),
        },
        health_check: Some(HealthCheckSpec {
            method: "api_call".into(),
            endpoint: Some("https://api.vercel.com/v2/user".into()),
            test_payload: None,
            success_codes: Some(vec![200]),
            auth_header: Some("Authorization".into()),
            auth_prefix: Some("Bearer ".into()),
        }),
        expiration: Some(ExpirationSpec {
            expiry_type: "none".into(),
            default_days: None,
            warning_days: None,
        }),
        rotation: Some(RotationSpec {
            supported: false,
            api_endpoint: None,
            manual_url: Some("https://vercel.com/account/tokens".into()),
            instructions: None,
        }),
    }
}

fn spec_railway() -> ProviderSpec {
    ProviderSpec {
        provider: ProviderInfo {
            id: "railway".into(),
            name: "Railway".into(),
            credential_type: "api_key".into(),
            key_format: None,
            docs_url: Some("https://docs.railway.app/reference/public-api".into()),
            console_url: Some("https://railway.app/account/tokens".into()),
        },
        health_check: Some(HealthCheckSpec {
            method: "api_call".into(),
            endpoint: Some("https://backboard.railway.app/graphql/v2".into()),
            test_payload: Some(r#"{"query":"{ me { id } }"}"#.into()),
            success_codes: Some(vec![200]),
            auth_header: Some("Authorization".into()),
            auth_prefix: Some("Bearer ".into()),
        }),
        expiration: Some(ExpirationSpec {
            expiry_type: "manual".into(),
            default_days: Some(365),
            warning_days: Some(30),
        }),
        rotation: Some(RotationSpec {
            supported: false,
            api_endpoint: None,
            manual_url: Some("https://railway.app/account/tokens".into()),
            instructions: None,
        }),
    }
}

fn spec_stripe() -> ProviderSpec {
    ProviderSpec {
        provider: ProviderInfo {
            id: "stripe".into(),
            name: "Stripe".into(),
            credential_type: "api_key".into(),
            key_format: Some("sk_live_* or sk_test_*".into()),
            docs_url: Some("https://stripe.com/docs/api".into()),
            console_url: Some("https://dashboard.stripe.com/apikeys".into()),
        },
        health_check: Some(HealthCheckSpec {
            method: "api_call".into(),
            endpoint: Some("https://api.stripe.com/v1/balance".into()),
            test_payload: None,
            success_codes: Some(vec![200]),
            auth_header: Some("Authorization".into()),
            auth_prefix: Some("Bearer ".into()),
        }),
        expiration: Some(ExpirationSpec {
            expiry_type: "none".into(),
            default_days: None,
            warning_days: None,
        }),
        rotation: Some(RotationSpec {
            supported: true,
            api_endpoint: None,
            manual_url: Some("https://dashboard.stripe.com/apikeys".into()),
            instructions: Some("Roll key from Stripe dashboard".into()),
        }),
    }
}

fn spec_aws() -> ProviderSpec {
    ProviderSpec {
        provider: ProviderInfo {
            id: "aws".into(),
            name: "AWS".into(),
            credential_type: "api_key".into(),
            key_format: Some("AKIA*".into()),
            docs_url: Some("https://docs.aws.amazon.com/".into()),
            console_url: Some("https://console.aws.amazon.com/iam/".into()),
        },
        health_check: Some(HealthCheckSpec {
            method: "none".into(),
            endpoint: None,
            test_payload: None,
            success_codes: None,
            auth_header: None,
            auth_prefix: None,
        }),
        expiration: Some(ExpirationSpec {
            expiry_type: "manual".into(),
            default_days: Some(90),
            warning_days: Some(14),
        }),
        rotation: Some(RotationSpec {
            supported: true,
            api_endpoint: None,
            manual_url: Some("https://console.aws.amazon.com/iam/".into()),
            instructions: Some("Rotate via IAM console or AWS CLI".into()),
        }),
    }
}

fn spec_supabase() -> ProviderSpec {
    ProviderSpec {
        provider: ProviderInfo {
            id: "supabase".into(),
            name: "Supabase".into(),
            credential_type: "api_key".into(),
            key_format: Some("sbp_*".into()),
            docs_url: Some("https://supabase.com/docs".into()),
            console_url: Some("https://supabase.com/dashboard/account/tokens".into()),
        },
        health_check: Some(HealthCheckSpec {
            method: "none".into(),
            endpoint: None,
            test_payload: None,
            success_codes: None,
            auth_header: None,
            auth_prefix: None,
        }),
        expiration: Some(ExpirationSpec {
            expiry_type: "none".into(),
            default_days: None,
            warning_days: None,
        }),
        rotation: Some(RotationSpec {
            supported: false,
            api_endpoint: None,
            manual_url: Some("https://supabase.com/dashboard/account/tokens".into()),
            instructions: None,
        }),
    }
}

fn spec_cloudflare() -> ProviderSpec {
    ProviderSpec {
        provider: ProviderInfo {
            id: "cloudflare".into(),
            name: "Cloudflare".into(),
            credential_type: "api_key".into(),
            key_format: None,
            docs_url: Some("https://developers.cloudflare.com/api/".into()),
            console_url: Some("https://dash.cloudflare.com/profile/api-tokens".into()),
        },
        health_check: Some(HealthCheckSpec {
            method: "api_call".into(),
            endpoint: Some("https://api.cloudflare.com/client/v4/user/tokens/verify".into()),
            test_payload: None,
            success_codes: Some(vec![200]),
            auth_header: Some("Authorization".into()),
            auth_prefix: Some("Bearer ".into()),
        }),
        expiration: Some(ExpirationSpec {
            expiry_type: "manual".into(),
            default_days: None,
            warning_days: Some(14),
        }),
        rotation: Some(RotationSpec {
            supported: false,
            api_endpoint: None,
            manual_url: Some("https://dash.cloudflare.com/profile/api-tokens".into()),
            instructions: None,
        }),
    }
}

fn spec_netlify() -> ProviderSpec {
    ProviderSpec {
        provider: ProviderInfo {
            id: "netlify".into(),
            name: "Netlify".into(),
            credential_type: "api_key".into(),
            key_format: None,
            docs_url: Some("https://docs.netlify.com/api/get-started/".into()),
            console_url: Some("https://app.netlify.com/user/applications#personal-access-tokens".into()),
        },
        health_check: Some(HealthCheckSpec {
            method: "api_call".into(),
            endpoint: Some("https://api.netlify.com/api/v1/user".into()),
            test_payload: None,
            success_codes: Some(vec![200]),
            auth_header: Some("Authorization".into()),
            auth_prefix: Some("Bearer ".into()),
        }),
        expiration: Some(ExpirationSpec {
            expiry_type: "none".into(),
            default_days: None,
            warning_days: None,
        }),
        rotation: Some(RotationSpec {
            supported: false,
            api_endpoint: None,
            manual_url: Some("https://app.netlify.com/user/applications#personal-access-tokens".into()),
            instructions: None,
        }),
    }
}

fn spec_openrouter() -> ProviderSpec {
    ProviderSpec {
        provider: ProviderInfo {
            id: "openrouter".into(),
            name: "OpenRouter".into(),
            credential_type: "api_key".into(),
            key_format: Some("sk-or-*".into()),
            docs_url: Some("https://openrouter.ai/docs".into()),
            console_url: Some("https://openrouter.ai/keys".into()),
        },
        health_check: Some(HealthCheckSpec {
            method: "api_call".into(),
            endpoint: Some("https://openrouter.ai/api/v1/auth/key".into()),
            test_payload: None,
            success_codes: Some(vec![200]),
            auth_header: Some("Authorization".into()),
            auth_prefix: Some("Bearer ".into()),
        }),
        expiration: Some(ExpirationSpec {
            expiry_type: "none".into(),
            default_days: None,
            warning_days: None,
        }),
        rotation: Some(RotationSpec {
            supported: false,
            api_endpoint: None,
            manual_url: Some("https://openrouter.ai/keys".into()),
            instructions: None,
        }),
    }
}

fn spec_groq() -> ProviderSpec {
    ProviderSpec {
        provider: ProviderInfo {
            id: "groq".into(),
            name: "Groq".into(),
            credential_type: "api_key".into(),
            key_format: Some("gsk_*".into()),
            docs_url: Some("https://console.groq.com/docs".into()),
            console_url: Some("https://console.groq.com/keys".into()),
        },
        health_check: Some(HealthCheckSpec {
            method: "api_call".into(),
            endpoint: Some("https://api.groq.com/openai/v1/models".into()),
            test_payload: None,
            success_codes: Some(vec![200]),
            auth_header: Some("Authorization".into()),
            auth_prefix: Some("Bearer ".into()),
        }),
        expiration: Some(ExpirationSpec {
            expiry_type: "none".into(),
            default_days: None,
            warning_days: None,
        }),
        rotation: Some(RotationSpec {
            supported: false,
            api_endpoint: None,
            manual_url: Some("https://console.groq.com/keys".into()),
            instructions: None,
        }),
    }
}

fn spec_together() -> ProviderSpec {
    ProviderSpec {
        provider: ProviderInfo {
            id: "together".into(),
            name: "Together AI".into(),
            credential_type: "api_key".into(),
            key_format: None,
            docs_url: Some("https://docs.together.ai/".into()),
            console_url: Some("https://api.together.xyz/settings/api-keys".into()),
        },
        health_check: Some(HealthCheckSpec {
            method: "api_call".into(),
            endpoint: Some("https://api.together.xyz/v1/models".into()),
            test_payload: None,
            success_codes: Some(vec![200]),
            auth_header: Some("Authorization".into()),
            auth_prefix: Some("Bearer ".into()),
        }),
        expiration: Some(ExpirationSpec {
            expiry_type: "none".into(),
            default_days: None,
            warning_days: None,
        }),
        rotation: Some(RotationSpec {
            supported: false,
            api_endpoint: None,
            manual_url: Some("https://api.together.xyz/settings/api-keys".into()),
            instructions: None,
        }),
    }
}

fn spec_replicate() -> ProviderSpec {
    ProviderSpec {
        provider: ProviderInfo {
            id: "replicate".into(),
            name: "Replicate".into(),
            credential_type: "api_key".into(),
            key_format: Some("r8_*".into()),
            docs_url: Some("https://replicate.com/docs".into()),
            console_url: Some("https://replicate.com/account/api-tokens".into()),
        },
        health_check: Some(HealthCheckSpec {
            method: "api_call".into(),
            endpoint: Some("https://api.replicate.com/v1/account".into()),
            test_payload: None,
            success_codes: Some(vec![200]),
            auth_header: Some("Authorization".into()),
            auth_prefix: Some("Bearer ".into()),
        }),
        expiration: Some(ExpirationSpec {
            expiry_type: "none".into(),
            default_days: None,
            warning_days: None,
        }),
        rotation: Some(RotationSpec {
            supported: false,
            api_endpoint: None,
            manual_url: Some("https://replicate.com/account/api-tokens".into()),
            instructions: None,
        }),
    }
}

fn spec_huggingface() -> ProviderSpec {
    ProviderSpec {
        provider: ProviderInfo {
            id: "huggingface".into(),
            name: "Hugging Face".into(),
            credential_type: "api_key".into(),
            key_format: Some("hf_*".into()),
            docs_url: Some("https://huggingface.co/docs/api-inference/".into()),
            console_url: Some("https://huggingface.co/settings/tokens".into()),
        },
        health_check: Some(HealthCheckSpec {
            method: "api_call".into(),
            endpoint: Some("https://huggingface.co/api/whoami-v2".into()),
            test_payload: None,
            success_codes: Some(vec![200]),
            auth_header: Some("Authorization".into()),
            auth_prefix: Some("Bearer ".into()),
        }),
        expiration: Some(ExpirationSpec {
            expiry_type: "none".into(),
            default_days: None,
            warning_days: None,
        }),
        rotation: Some(RotationSpec {
            supported: false,
            api_endpoint: None,
            manual_url: Some("https://huggingface.co/settings/tokens".into()),
            instructions: None,
        }),
    }
}

/// Credential metadata for rotation analysis
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct CredentialMeta {
    pub provider: String,
    pub created_at: String,
    pub last_rotated: Option<String>,
    pub access_count: u64,
}

/// Rotation schedule entry with actionable recommendations
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct RotationScheduleEntry {
    pub provider: String,
    pub action: String,       // "rotate_now", "rotate_soon", "ok"
    pub reason: String,
    pub days_until_due: i64,  // negative = overdue
}

/// Rotation policy for a specific provider
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct RotationPolicy {
    pub max_age_days: u64,
    pub rotate_on_anomaly: bool,
    pub notify_days_before: u64,
}

impl Default for RotationPolicy {
    fn default() -> Self {
        Self {
            max_age_days: 90,
            rotate_on_anomaly: true,
            notify_days_before: 14,
        }
    }
}

/// Rotation advisor that analyzes credential age and usage patterns
pub struct RotationAdvisor {
    max_age_days: u64,
    custom_policies: std::collections::HashMap<String, RotationPolicy>,
}

impl RotationAdvisor {
    /// Create a new rotation advisor with default settings
    pub fn new() -> Self {
        Self {
            max_age_days: 90,
            custom_policies: std::collections::HashMap::new(),
        }
    }

    /// Set a custom rotation policy for a specific provider
    pub fn set_policy(&mut self, provider: &str, policy: RotationPolicy) {
        self.custom_policies.insert(provider.to_string(), policy);
    }

    /// Check all credentials and generate rotation schedule
    pub fn check_all(&self, credentials: &[CredentialMeta]) -> Vec<RotationScheduleEntry> {
        credentials
            .iter()
            .filter_map(|cred| self.check(cred))
            .collect()
    }

    /// Check a single credential and return rotation recommendation
    pub fn check(&self, credential: &CredentialMeta) -> Option<RotationScheduleEntry> {
        use chrono::{DateTime, Utc};

        // Get policy for this provider (custom or default)
        let policy = self.custom_policies
            .get(&credential.provider)
            .cloned()
            .unwrap_or_else(|| RotationPolicy {
                max_age_days: self.max_age_days,
                ..Default::default()
            });

        // Parse dates
        let created_at = match DateTime::parse_from_rfc3339(&credential.created_at) {
            Ok(dt) => dt.with_timezone(&Utc),
            Err(_) => return None,
        };

        let last_rotated = credential.last_rotated.as_ref().and_then(|lr| {
            DateTime::parse_from_rfc3339(lr)
                .ok()
                .map(|dt| dt.with_timezone(&Utc))
        });

        // Use last_rotated if available, otherwise created_at
        let reference_date = last_rotated.unwrap_or(created_at);
        let now = Utc::now();
        let age_days = (now - reference_date).num_days();

        // Calculate days until rotation due
        let max_age = policy.max_age_days as i64;
        let days_until_due = max_age - age_days;

        // Determine action and reason
        let (action, reason) = if age_days >= max_age {
            (
                "rotate_now".to_string(),
                format!("Credential is {} days old (max: {} days)", age_days, max_age)
            )
        } else if days_until_due <= policy.notify_days_before as i64 {
            (
                "rotate_soon".to_string(),
                format!(
                    "Rotation due in {} days ({}% of max age)",
                    days_until_due,
                    (age_days * 100) / max_age
                )
            )
        } else if policy.rotate_on_anomaly && credential.access_count > 1000 && age_days > 30 {
            // High-use credential should rotate more frequently
            (
                "rotate_soon".to_string(),
                format!(
                    "High-use credential ({} accesses) should rotate frequently",
                    credential.access_count
                )
            )
        } else {
            (
                "ok".to_string(),
                format!("Rotation due in {} days", days_until_due)
            )
        };

        Some(RotationScheduleEntry {
            provider: credential.provider.clone(),
            action,
            reason,
            days_until_due,
        })
    }
}

impl Default for RotationAdvisor {
    fn default() -> Self {
        Self::new()
    }
}

#[cfg(test)]
mod rotation_tests {
    use super::*;

    #[test]
    fn test_rotation_advisor_new() {
        let advisor = RotationAdvisor::new();
        assert_eq!(advisor.max_age_days, 90);
        assert!(advisor.custom_policies.is_empty());
    }

    #[test]
    fn test_set_custom_policy() {
        let mut advisor = RotationAdvisor::new();
        let policy = RotationPolicy {
            max_age_days: 30,
            rotate_on_anomaly: false,
            notify_days_before: 7,
        };

        advisor.set_policy("github", policy.clone());
        assert_eq!(advisor.custom_policies.get("github").unwrap().max_age_days, 30);
    }

    #[test]
    fn test_check_overdue_credential() {
        use chrono::{Duration, Utc};

        let advisor = RotationAdvisor::new();

        // Create a credential that's 100 days old (overdue for 90-day policy)
        let old_date = (Utc::now() - Duration::days(100)).to_rfc3339();
        let cred = CredentialMeta {
            provider: "github".to_string(),
            created_at: old_date,
            last_rotated: None,
            access_count: 50,
        };

        let result = advisor.check(&cred);
        assert!(result.is_some());
        let entry = result.unwrap();
        assert_eq!(entry.action, "rotate_now");
        assert!(entry.days_until_due < 0);
    }

    #[test]
    fn test_check_soon_credential() {
        use chrono::{Duration, Utc};

        let advisor = RotationAdvisor::new();

        // Create a credential that's 80 days old (10 days until due)
        let recent_date = (Utc::now() - Duration::days(80)).to_rfc3339();
        let cred = CredentialMeta {
            provider: "anthropic".to_string(),
            created_at: recent_date,
            last_rotated: None,
            access_count: 25,
        };

        let result = advisor.check(&cred);
        assert!(result.is_some());
        let entry = result.unwrap();
        assert_eq!(entry.action, "rotate_soon");
        assert!(entry.days_until_due > 0 && entry.days_until_due <= 14);
    }

    #[test]
    fn test_check_ok_credential() {
        use chrono::{Duration, Utc};

        let advisor = RotationAdvisor::new();

        // Create a credential that's 30 days old (60 days until due)
        let recent_date = (Utc::now() - Duration::days(30)).to_rfc3339();
        let cred = CredentialMeta {
            provider: "openai".to_string(),
            created_at: recent_date,
            last_rotated: None,
            access_count: 10,
        };

        let result = advisor.check(&cred);
        assert!(result.is_some());
        let entry = result.unwrap();
        assert_eq!(entry.action, "ok");
        assert!(entry.days_until_due > 14);
    }

    #[test]
    fn test_check_high_use_anomaly() {
        use chrono::{Duration, Utc};

        let advisor = RotationAdvisor::new();

        // Create a credential with high access count
        let date = (Utc::now() - Duration::days(40)).to_rfc3339();
        let cred = CredentialMeta {
            provider: "stripe".to_string(),
            created_at: date,
            last_rotated: None,
            access_count: 1500, // High use
        };

        let result = advisor.check(&cred);
        assert!(result.is_some());
        let entry = result.unwrap();
        assert_eq!(entry.action, "rotate_soon");
        assert!(entry.reason.contains("High-use"));
    }

    #[test]
    fn test_check_all_credentials() {
        use chrono::{Duration, Utc};

        let advisor = RotationAdvisor::new();

        let credentials = vec![
            CredentialMeta {
                provider: "github".to_string(),
                created_at: (Utc::now() - Duration::days(100)).to_rfc3339(),
                last_rotated: None,
                access_count: 50,
            },
            CredentialMeta {
                provider: "anthropic".to_string(),
                created_at: (Utc::now() - Duration::days(30)).to_rfc3339(),
                last_rotated: None,
                access_count: 25,
            },
        ];

        let schedule = advisor.check_all(&credentials);
        assert_eq!(schedule.len(), 2);
        assert!(schedule.iter().any(|e| e.action == "rotate_now"));
        assert!(schedule.iter().any(|e| e.action == "ok"));
    }

    #[test]
    fn test_last_rotated_takes_precedence() {
        use chrono::{Duration, Utc};

        let advisor = RotationAdvisor::new();

        // Created 200 days ago but rotated 20 days ago
        let cred = CredentialMeta {
            provider: "aws".to_string(),
            created_at: (Utc::now() - Duration::days(200)).to_rfc3339(),
            last_rotated: Some((Utc::now() - Duration::days(20)).to_rfc3339()),
            access_count: 100,
        };

        let result = advisor.check(&cred);
        assert!(result.is_some());
        let entry = result.unwrap();
        assert_eq!(entry.action, "ok");
        assert!(entry.days_until_due > 60); // Should be ~70 days
    }
}
