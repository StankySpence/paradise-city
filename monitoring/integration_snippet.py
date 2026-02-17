"""
Integration script for adding monitoring to Paradise City app.py

Add this to the bottom of app.py (before if __name__ == '__main__'):

    # Register monitoring routes
    try:
        from monitoring.dashboard_api import register_monitoring_routes
        register_monitoring_routes(app)
    except ImportError as e:
        print(f"Monitoring dashboard not available: {e}")
"""

# This file serves as documentation for integrating the monitoring system
# The actual integration is done by importing and calling register_monitoring_routes

INTEGRATION_CODE = """
# ============================================
# MONITORING INTEGRATION
# ============================================

try:
    from monitoring.dashboard_api import register_monitoring_routes
    register_monitoring_routes(app)
    print("✓ Monitoring dashboard integrated")
except ImportError as e:
    print(f"Note: Monitoring dashboard not available: {e}")
"""

if __name__ == "__main__":
    print("To integrate monitoring into app.py, add this code before the main block:")
    print()
    print(INTEGRATION_CODE)
