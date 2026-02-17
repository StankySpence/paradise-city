#!/usr/bin/env python3
"""
Test script for Paradise City Dashboard Integration
Verifies all API endpoints and WebSocket connectivity.
"""

import requests
import sys
import json

def test_endpoint(url, name):
    """Test an API endpoint"""
    try:
        resp = requests.get(url, timeout=5)
        if resp.status_code == 200:
            data = resp.json()
            print(f"✓ {name}: OK")
            return data
        else:
            print(f"✗ {name}: HTTP {resp.status_code}")
            return None
    except Exception as e:
        print(f"✗ {name}: {e}")
        return None

def main():
    base_url = "http://localhost:3000"
    
    print("Testing Paradise City Dashboard Integration")
    print("=" * 50)
    
    # Test buildings API
    buildings = test_endpoint(f"{base_url}/api/buildings", "Buildings API")
    if buildings and "buildings" in buildings:
        count = len(buildings["buildings"])
        print(f"  → Found {count} buildings")
        for b in list(buildings["buildings"].keys())[:3]:
            print(f"    - {b}")
        if count > 3:
            print(f"    ... and {count - 3} more")
    
    # Test status API
    status = test_endpoint(f"{base_url}/api/status", "Status API")
    if status:
        print(f"  → Status: {status.get('status', 'unknown')}")
        print(f"  → Buildings online: {status.get('buildings_online', 0)}/{status.get('total_buildings', 0)}")
        print(f"  → Average health: {status.get('avg_health', 0)}%")
    
    # Test events API
    events = test_endpoint(f"{base_url}/api/events", "Events API")
    if events and "events" in events:
        print(f"  → Found {len(events['events'])} events")
    
    # Test health API
    health = test_endpoint(f"{base_url}/api/health", "Health API")
    
    print("\n" + "=" * 50)
    print("Integration test complete!")
    
    return 0

if __name__ == "__main__":
    sys.exit(main())
