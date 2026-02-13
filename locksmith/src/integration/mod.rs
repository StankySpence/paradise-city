//! Ecosystem integration
//!
//! Integrates Locksmith with Paradise City buildings (Control Tower, Factory, Port, Library).

use crate::Result;
use serde::{Deserialize, Serialize};
use std::collections::HashMap;

/// Ecosystem integration manager
pub struct EcosystemIntegration {
    authenticated_agents: HashMap<String, AgentAuth>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct AgentAuth {
    pub agent_id: String,
    pub building: String,
    pub scopes: Vec<String>,
    pub expires_at: Option<chrono::DateTime<chrono::Utc>>,
}

impl EcosystemIntegration {
    /// Create new ecosystem integration
    pub fn new() -> Self {
        Self {
            authenticated_agents: HashMap::new(),
        }
    }

    /// Authenticate an agent from a building
    pub fn authenticate_agent(
        &mut self,
        agent_id: &str,
        building: &str,
        scopes: Vec<String>,
    ) -> Result<String> {
        let auth = AgentAuth {
            agent_id: agent_id.to_string(),
            building: building.to_string(),
            scopes,
            expires_at: Some(chrono::Utc::now() + chrono::Duration::hours(24)),
        };
        let token = format!("token-{}", uuid::Uuid::new_v4());
        self.authenticated_agents.insert(token.clone(), auth);
        Ok(token)
    }

    /// Verify agent token
    pub fn verify_token(&self, token: &str) -> Result<&AgentAuth> {
        self.authenticated_agents
            .get(token)
            .ok_or_else(|| anyhow::anyhow!("Invalid token"))
    }

    /// Audit credential access
    pub fn audit_access(
        &self,
        agent_id: &str,
        credential_id: &str,
        operation: &str,
    ) -> Result<()> {
        // Placeholder: In full implementation, would log to audit system
        tracing::info!(
            agent_id = agent_id,
            credential_id = credential_id,
            operation = operation,
            "Credential access audited"
        );
        Ok(())
    }

    /// Get agent scopes
    pub fn get_scopes(&self, token: &str) -> Result<Vec<String>> {
        let auth = self.verify_token(token)?;
        Ok(auth.scopes.clone())
    }

    /// Check if agent has scope
    pub fn has_scope(&self, token: &str, scope: &str) -> bool {
        if let Ok(auth) = self.verify_token(token) {
            auth.scopes.iter().any(|s| s == scope || s == "read:all")
        } else {
            false
        }
    }
}

impl Default for EcosystemIntegration {
    fn default() -> Self {
        Self::new()
    }
}

/// Building-specific access levels
pub struct BuildingAccess;

impl BuildingAccess {
    /// Get default scopes for a building
    pub fn default_scopes(building: &str) -> Vec<String> {
        match building {
            "factory" => vec!["read:all".to_string()],
            "testtrack" => vec!["read:test_*".to_string()],
            "port" => vec!["read:external".to_string()],
            "controltower" => vec!["read:all".to_string(), "rotate".to_string()],
            _ => vec!["read:basic".to_string()],
        }
    }
}

/// Python bridge: Get usage statistics as JSON
pub fn usage_stats_json() -> Result<String> {
    use crate::health::UsageTracker;

    // In a full implementation, this would load usage data from persistent storage
    // For now, we create a sample tracker to demonstrate the API
    let tracker = UsageTracker::new();
    let summary = tracker.summary();

    let json = serde_json::to_string_pretty(&summary)?;
    Ok(json)
}

/// Python bridge: Get rotation recommendations as JSON
pub fn rotation_recommendations_json() -> Result<String> {
    use crate::health::UsageTracker;

    // In a full implementation, this would load usage data from persistent storage
    // For now, we create a sample tracker to demonstrate the API
    let tracker = UsageTracker::new();
    let recommendations = tracker.rotation_recommendations();

    let json = serde_json::to_string_pretty(&recommendations)?;
    Ok(json)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_authenticate_agent() {
        let mut integration = EcosystemIntegration::new();
        let token = integration
            .authenticate_agent("agent1", "factory", vec!["read:all".to_string()])
            .unwrap();
        assert!(!token.is_empty());
    }

    #[test]
    fn test_verify_token() {
        let mut integration = EcosystemIntegration::new();
        let token = integration
            .authenticate_agent("agent1", "factory", vec!["read:all".to_string()])
            .unwrap();
        let auth = integration.verify_token(&token).unwrap();
        assert_eq!(auth.agent_id, "agent1");
        assert_eq!(auth.building, "factory");
    }

    #[test]
    fn test_has_scope() {
        let mut integration = EcosystemIntegration::new();
        let token = integration
            .authenticate_agent("agent1", "factory", vec!["read:all".to_string()])
            .unwrap();
        assert!(integration.has_scope(&token, "read:all"));
        assert!(integration.has_scope(&token, "read:test"));
    }

    #[test]
    fn test_building_access_scopes() {
        let scopes = BuildingAccess::default_scopes("factory");
        assert!(scopes.contains(&"read:all".to_string()));
    }

    #[test]
    fn test_usage_stats_json() {
        let result = usage_stats_json();
        assert!(result.is_ok());
        let json = result.unwrap();
        assert!(json.contains("[")); // Should be a JSON array
    }

    #[test]
    fn test_rotation_recommendations_json() {
        let result = rotation_recommendations_json();
        assert!(result.is_ok());
        let json = result.unwrap();
        assert!(json.contains("[")); // Should be a JSON array
    }
}
