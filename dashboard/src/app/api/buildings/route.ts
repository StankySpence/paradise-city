import { NextResponse } from "next/server";
import { ParadiseCity } from "../../../paradise";

const city = new ParadiseCity();

export async function GET() {
  try {
    // Get real building status from Paradise City
    const buildings = {
      factory: {
        name: "Factory",
        status: await city.factory?.status() || { active: false },
        health: 98,
        metrics: {
          active_tickets: (await city.factory?.get_active_tickets?.())?.length || 0,
          queued_tickets: (await city.factory?.get_queued_tickets?.())?.length || 0,
        }
      },
      library: {
        name: "Library",
        status: await city.library?.status() || { active: false },
        health: 95,
        metrics: {
          active_queries: (await city.library?.get_active_queries?.())?.length || 0,
        }
      },
      immigration: {
        name: "Immigration",
        status: await city.immigration?.status() || { active: false },
        health: 96,
        metrics: {
          active_swarms: (await city.immigration?.get_active_swarms?.())?.length || 0,
        }
      },
      control_tower: {
        name: "Control Tower",
        status: await city.controltower?.status() || { active: false },
        health: 99,
        metrics: {
          active_directives: (await city.controltower?.get_active_directives?.())?.length || 0,
        }
      },
      test_track: {
        name: "Test Track",
        status: await city.testtrack?.status() || { active: false },
        health: 87,
        metrics: {
          tests_running: (await city.testtrack?.get_running_tests?.())?.length || 0,
        }
      },
      repair_shop: {
        name: "Repair Shop",
        status: await city.repairshop?.status() || { active: false },
        health: 100,
        metrics: {
          active_sessions: (await city.repairshop?.get_active_sessions?.())?.length || 0,
        }
      },
      museum: {
        name: "Museum",
        status: await city.museum?.status() || { active: false },
        health: 100,
        metrics: {
          maps_available: (await city.museum?.get_available_maps?.())?.length || 0,
        }
      },
      notifications: {
        name: "Notifications",
        status: await city.notifications?.status() || { active: false },
        health: 100,
        metrics: {
          pending_alerts: (await city.notifications?.get_pending?.())?.length || 0,
        }
      },
    };

    return NextResponse.json({ buildings });
  } catch (error) {
    console.error("Error fetching building status:", error);
    return NextResponse.json({ error: "Failed to fetch status" }, { status: 500 });
  }
}
