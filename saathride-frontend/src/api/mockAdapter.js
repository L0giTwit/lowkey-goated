/* Isolated Local Simulation Adapter (explicitly enabled only; never silent in production).
 * Mirrors the exact SaathRide REST API response shapes for offline UI evaluation.
 */

import { defaultTermBreakDate } from "../utils/format.js";

const MOCK_KEY = "saathride_offline_sim_db_v1";

function initialSimDb() {
  const depDate = defaultTermBreakDate();
  const now = new Date().toISOString();
  return {
    users: [
      {
        user_id: "sim-student-01",
        full_name: "Ananya Sharma (Simulated)",
        university_email: "student1@campus.ac.in",
        university_id: "univ-001",
        role: "STUDENT",
        verification_status: "VERIFIED",
        email_verified: true,
        admin_approved: true,
        campus_affiliation: "Hostel Block A",
        created_at: now,
        updated_at: now
      },
      {
        user_id: "sim-student-02",
        full_name: "Rohan Verma (Simulated)",
        university_email: "student2@campus.ac.in",
        university_id: "univ-001",
        role: "STUDENT",
        verification_status: "VERIFIED",
        email_verified: true,
        admin_approved: true,
        campus_affiliation: "Hostel Block B",
        created_at: now,
        updated_at: now
      },
      {
        user_id: "sim-admin-01",
        full_name: "Campus Safety Admin (Simulated)",
        university_email: "safety.admin@campus.ac.in",
        university_id: "univ-001",
        role: "ADMIN",
        verification_status: "VERIFIED",
        email_verified: true,
        admin_approved: true,
        campus_affiliation: "Student Affairs",
        created_at: now,
        updated_at: now
      }
    ],
    pickupPoints: [
      {
        point_id: "pkp-main-gate",
        university_id: "univ-001",
        name: "University Main Gate Plaza",
        approximate_address: "Main Campus Entry Gate, NH-16 Service Road",
        coordinates: { latitude: 20.1485, longitude: 85.6712 },
        category: "CAMPUS_GATE",
        is_active: true
      },
      {
        point_id: "pkp-hostel-quad",
        university_id: "univ-001",
        name: "Hostel Quadrangle Bus Shelter",
        approximate_address: "Central Student Hostel Circle",
        coordinates: { latitude: 20.1460, longitude: 85.6685 },
        category: "HOSTEL_HUB",
        is_active: true
      }
    ],
    posts: [
      {
        post_id: "sim-post-01",
        creator_id: "sim-student-02",
        university_id: "univ-001",
        origin_area: "Hostel Block B",
        origin_coordinates: { latitude: 20.1478, longitude: 85.6704 },
        destination_type: "RAILWAY_STATION",
        destination_name: "Bhubaneswar Railway Station",
        destination_id: "dest-rly-bbs",
        destination_coordinates: { latitude: 20.2669, longitude: 85.8435 },
        departure_date: depDate,
        departure_window_start: "06:00",
        departure_window_end: "07:30",
        approximate_number_of_travellers: 1,
        preferred_pickup_area: "University Main Gate",
        post_status: "GROUPED",
        active_group_id: "sim-grp-01",
        created_at: now,
        updated_at: now
      }
    ],
    groups: [
      {
        group_id: "sim-grp-01",
        university_id: "univ-001",
        organiser_id: "sim-student-02",
        destination_id: "dest-rly-bbs",
        destination_name: "Bhubaneswar Railway Station",
        destination_type: "RAILWAY_STATION",
        destination_coordinates: { latitude: 20.2669, longitude: 85.8435 },
        departure_date: depDate,
        departure_window: { start: "06:00", end: "07:30" },
        member_ids: ["sim-student-02"],
        member_count: 1,
        preferred_group_size: 4,
        proposed_pickup_points: [],
        confirmed_pickup_point: null,
        group_status: "FORMING",
        created_at: now,
        updated_at: now
      }
    ],
    proposals: [],
    joinRequests: [],
    trips: [],
    reports: []
  };
}

function loadSimDb() {
  try {
    return JSON.parse(localStorage.getItem(MOCK_KEY)) || initialSimDb();
  } catch {
    return initialSimDb();
  }
}

function saveSimDb(db) {
  localStorage.setItem(MOCK_KEY, JSON.stringify(db));
}

export async function mockRequest(path, options = {}, currentUser = null) {
  const db = loadSimDb();
  const method = (options.method || "GET").toUpperCase();
  const body = options.body ? JSON.parse(options.body) : null;
  const cleanPath = path.split("?")[0];

  if (cleanPath === "/health") {
    return { status: "simulated", service: "SaathRide-Sim", storage_backend: "simulated", auth_mode: "simulated" };
  }

  if (cleanPath === "/api/v1/auth/login" && method === "POST") {
    const user = db.users.find((u) => u.university_email === body.university_email) || db.users[0];
    return { access_token: `sim-tok-${user.user_id}`, token_type: "bearer", expires_in: 3600, user };
  }

  if (cleanPath === "/api/v1/auth/register" && method === "POST") {
    const now = new Date().toISOString();
    const user = {
      user_id: `sim-u-${Date.now().toString(36)}`,
      full_name: body.full_name,
      university_email: body.university_email,
      university_id: "univ-001",
      role: body.role || "STUDENT",
      verification_status: "VERIFIED",
      email_verified: true,
      admin_approved: true,
      campus_affiliation: body.campus_affiliation || null,
      created_at: now,
      updated_at: now
    };
    db.users.push(user);
    saveSimDb(db);
    return { access_token: `sim-tok-${user.user_id}`, token_type: "bearer", expires_in: 3600, user };
  }

  if (cleanPath === "/api/v1/users/me") {
    return currentUser || db.users[0];
  }

  if (cleanPath === "/api/v1/pickup-points") {
    return db.pickupPoints;
  }

  if (cleanPath === "/api/v1/travel-posts" && method === "GET") {
    const uid = currentUser?.user_id || db.users[0].user_id;
    const items = db.posts.filter((p) => p.creator_id === uid);
    return { items, page: 1, limit: 20, total: items.length, has_next: false };
  }

  if (cleanPath === "/api/v1/travel-posts" && method === "POST") {
    const now = new Date().toISOString();
    const post = {
      ...body,
      post_id: `sim-post-${Date.now().toString(36)}`,
      creator_id: currentUser?.user_id || db.users[0].user_id,
      university_id: "univ-001",
      post_status: "PUBLISHED",
      active_group_id: null,
      created_at: now,
      updated_at: now
    };
    db.posts.unshift(post);
    saveSimDb(db);
    return post;
  }

  if (cleanPath.endsWith("/matches") || cleanPath === "/api/v1/matches/search") {
    const cand = db.posts[0];
    const pkp = db.pickupPoints[0];
    return {
      query_post_id: null,
      total_candidates_evaluated: db.posts.length,
      matches: cand
        ? [
            {
              post_id: cand.post_id,
              university_id: "univ-001",
              origin_area: cand.origin_area,
              match_score: 91,
              destination: cand.destination_name,
              destination_id: cand.destination_id,
              destination_type: cand.destination_type,
              departure_date: cand.departure_date,
              departure_window: { start: cand.departure_window_start, end: cand.departure_window_end },
              approximate_number_of_travellers: cand.approximate_number_of_travellers,
              suggested_pickup_point: {
                point_id: pkp.point_id,
                name: pkp.name,
                approximate_address: pkp.approximate_address,
                latitude: pkp.coordinates.latitude,
                longitude: pkp.coordinates.longitude,
                estimated_walk_minutes_requester: 4.5,
                estimated_walk_minutes_candidate: 5.0,
                estimated_distance_km_requester: 0.4,
                estimated_distance_km_candidate: 0.45,
                accessibility_score: 94
              },
              alternative_pickup_points: [],
              score_breakdown: {
                route_compatibility_score: 92,
                departure_window_score: 90,
                pickup_accessibility_score: 91,
                route_similarity_method: "HEURISTIC_FALLBACK",
                detour_ratio: 1.08,
                time_overlap_minutes: 90
              },
              match_reasons: [
                "[Simulated] Same destination and compatible road corridor",
                "Overlapping departure window (90 min overlap)",
                `Convenient common pickup at ${pkp.name}`
              ],
              active_group_id: cand.active_group_id
            }
          ]
        : []
    };
  }

  if (cleanPath === "/api/v1/term-break-board") {
    const p = db.posts[0];
    return {
      university_id: "univ-001",
      page: 1,
      limit: 20,
      total_posts: db.posts.length,
      has_next: false,
      groups: p
        ? [
            {
              destination_id: p.destination_id,
              destination_name: p.destination_name,
              destination_type: p.destination_type,
              departure_date: p.departure_date,
              total_posts: db.posts.length,
              time_buckets: [
                {
                  bucket: "EARLY_MORNING",
                  label: "Early Morning (00:00 – 07:00)",
                  slots: [
                    {
                      start: p.departure_window_start,
                      end: p.departure_window_end,
                      post_count: db.posts.length,
                      posts: db.posts.map((item) => ({
                        post_id: item.post_id,
                        university_id: item.university_id,
                        origin_area: item.origin_area,
                        approximate_origin_coordinates: item.origin_coordinates,
                        destination_type: item.destination_type,
                        destination_name: item.destination_name,
                        destination_id: item.destination_id,
                        departure_date: item.departure_date,
                        departure_window_start: item.departure_window_start,
                        departure_window_end: item.departure_window_end,
                        approximate_number_of_travellers: item.approximate_number_of_travellers,
                        preferred_pickup_area: item.preferred_pickup_area,
                        post_status: item.post_status,
                        active_group_id: item.active_group_id
                      }))
                    }
                  ]
                }
              ]
            }
          ]
        : []
    };
  }

  if (cleanPath === "/api/v1/groups/my") return db.groups;
  if (cleanPath === "/api/v1/join-requests/my") return db.joinRequests;
  if (cleanPath === "/api/v1/trips/my") return db.trips;
  if (cleanPath === "/api/v1/reports/my") return db.reports;
  if (cleanPath === "/api/v1/admin/dashboard") {
    return {
      university_id: "univ-001",
      total_users: db.users.length,
      pending_verifications: 0,
      suspended_users: 0,
      active_travel_posts: db.posts.length,
      active_groups: db.groups.length,
      confirmed_trips: db.trips.length,
      open_reports: db.reports.length,
      under_review_reports: 0,
      approved_pickup_points: db.pickupPoints.length
    };
  }
  if (cleanPath === "/api/v1/admin/users") return db.users;
  if (cleanPath === "/api/v1/admin/reports") return db.reports;

  return {};
}
