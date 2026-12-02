/**
 * Geographically accurate city coordinates for the operational map.
 * Coordinates are public WGS84 city-centre positions.
 * Infrastructure assets are SIMULATED landmarks placed a few hundred metres
 * from the city centre — never the real location of a sensitive facility.
 */
export const ISRAEL_CENTER = [31.4, 34.95];
export const ISRAEL_ZOOM = 7;

export const CITIES = [
  { code: "ashdod", en: "Ashdod", he: "אשדוד", lat: 31.8014, lng: 34.6435, region: "South" },
  { code: "ashkelon", en: "Ashkelon", he: "אשקלון", lat: 31.6688, lng: 34.5742, region: "South" },
  { code: "tel_aviv", en: "Tel Aviv", he: "תל אביב", lat: 32.0853, lng: 34.7818, region: "Dan" },
  { code: "jerusalem", en: "Jerusalem", he: "ירושלים", lat: 31.7683, lng: 35.2137, region: "Jerusalem" },
  { code: "haifa", en: "Haifa", he: "חיפה", lat: 32.794, lng: 34.9896, region: "North" },
  { code: "beer_sheva", en: "Beer Sheva", he: "באר שבע", lat: 31.253, lng: 34.7915, region: "South" },
  { code: "rishon", en: "Rishon LeZion", he: "ראשון לציון", lat: 31.973, lng: 34.7925, region: "Center" },
  { code: "netanya", en: "Netanya", he: "נתניה", lat: 32.3215, lng: 34.8532, region: "Sharon" },
  { code: "eilat", en: "Eilat", he: "אילת", lat: 29.5577, lng: 34.9519, region: "South" },
  { code: "rehovot", en: "Rehovot", he: "רחובות", lat: 31.8928, lng: 34.8113, region: "Center" },
  { code: "petah_tikva", en: "Petah Tikva", he: "פתח תקווה", lat: 32.084, lng: 34.8878, region: "Center" },
  { code: "tiberias", en: "Tiberias", he: "טבריה", lat: 32.794, lng: 35.53, region: "North" },
  { code: "kiryat_shmona", en: "Kiryat Shmona", he: "קריית שמונה", lat: 33.2074, lng: 35.5702, region: "North" },
];

export const cityOf = (code) => CITIES.find((c) => c.code === code) || null;

/** The eight infrastructure categories required for the map filters. */
export const ASSET_CATEGORIES = [
  "electricity",
  "water",
  "communications",
  "healthcare",
  "transportation",
  "cybersecurity",
  "municipal",
  "emergency",
];

export const ASSET_CATEGORY_LABEL = {
  electricity: { en: "Electricity", he: "חשמל" },
  water: { en: "Water", he: "מים" },
  communications: { en: "Communications", he: "תקשורת" },
  healthcare: { en: "Healthcare", he: "בריאות" },
  transportation: { en: "Transportation", he: "תחבורה" },
  cybersecurity: { en: "Cybersecurity", he: "סייבר" },
  municipal: { en: "Municipal services", he: "שירותים מוניציפליים" },
  emergency: { en: "Emergency services", he: "שירותי חירום" },
};

/** Legacy `type` value kept so older screens and rules keep working. */
export const CATEGORY_TO_TYPE = {
  electricity: "power",
  water: "water",
  communications: "communications",
  healthcare: "medical",
  transportation: "transport",
  cybersecurity: "government",
  municipal: "government",
  emergency: "dispatch",
};

export const ASSET_STATUSES = ["operational", "at_risk", "degraded", "disrupted", "under_repair", "restored"];

export const ASSET_STATUS_LABEL = {
  operational: { en: "Operational", he: "תקין" },
  at_risk: { en: "At risk", he: "בסיכון" },
  degraded: { en: "Degraded", he: "פגיעה חלקית" },
  disrupted: { en: "Disrupted", he: "מושבת" },
  under_repair: { en: "Under repair", he: "בשיקום" },
  restored: { en: "Restored", he: "שוקם" },
};

/**
 * Simulated infrastructure landmarks, one or two per city.
 * Positions are approximate (city area) and deliberately fictional.
 */
export const ASSET_SEED = [
  {
    code: "ast_ashdod_power",
    name: "Ashdod regional electricity distribution system",
    name_he: "מערכת חלוקת החשמל האזורית אשדוד",
    city: "ashdod",
    category: "electricity",
    service_code: "svc_electric",
    owner_org: "Israel Electric Corp. (simulated)",
    description: "Simulated regional distribution node feeding southern industrial and residential zones.",
  },
  {
    code: "ast_ashkelon_water",
    name: "Ashkelon regional water distribution system",
    name_he: "מערכת אספקת המים האזורית אשקלון",
    city: "ashkelon",
    category: "water",
    service_code: "svc_water",
    owner_org: "Mekorot (simulated)",
    description: "Simulated pumping and distribution station for the southern coastal strip.",
  },
  {
    code: "ast_tlv_telecom",
    name: "Tel Aviv telecommunications network",
    name_he: "רשת התקשורת תל אביב",
    city: "tel_aviv",
    category: "communications",
    service_code: "svc_emergency_comm",
    owner_org: "National carrier (simulated)",
    description: "Simulated metropolitan transport and cellular aggregation network.",
  },
  {
    code: "ast_tlv_cyber",
    name: "Tel Aviv cyber defence operations centre",
    name_he: "מרכז הגנת סייבר תל אביב",
    city: "tel_aviv",
    category: "cybersecurity",
    service_code: "svc_internet",
    owner_org: "CERT-IL (simulated)",
    description: "Simulated monitoring and incident-response cell for national networks.",
  },
  {
    code: "ast_jlm_emergency",
    name: "Jerusalem emergency coordination services",
    name_he: "שירותי תיאום חירום ירושלים",
    city: "jerusalem",
    category: "emergency",
    service_code: "svc_dispatch",
    owner_org: "Municipal emergency authority (simulated)",
    description: "Simulated coordination centre linking police, fire and medical dispatch.",
  },
  {
    code: "ast_jlm_municipal",
    name: "Jerusalem municipal information systems",
    name_he: "מערכות המידע העירוניות ירושלים",
    city: "jerusalem",
    category: "municipal",
    service_code: "svc_municipal",
    owner_org: "Municipality (simulated)",
    description: "Simulated municipal ERP, permits and citizen-service platform.",
  },
  {
    code: "ast_haifa_transport",
    name: "Haifa logistics and transportation services",
    name_he: "שירותי לוגיסטיקה ותחבורה חיפה",
    city: "haifa",
    category: "transportation",
    service_code: "svc_transport",
    owner_org: "Port & rail authority (simulated)",
    description: "Simulated port logistics and rail signalling coordination hub.",
  },
  {
    code: "ast_haifa_medical",
    name: "Haifa bay healthcare coordination centre",
    name_he: "מרכז תיאום בריאות מפרץ חיפה",
    city: "haifa",
    category: "healthcare",
    service_code: "svc_hospital_is",
    owner_org: "Regional health trust (simulated)",
    description: "Simulated bed-capacity and ambulance routing coordination.",
  },
  {
    code: "ast_bsheva_comm",
    name: "Beer Sheva regional communications network",
    name_he: "רשת התקשורת האזורית באר שבע",
    city: "beer_sheva",
    category: "communications",
    service_code: "svc_internet",
    owner_org: "National carrier (simulated)",
    description: "Simulated southern backhaul and public-safety radio network.",
  },
  {
    code: "ast_bsheva_power",
    name: "Beer Sheva southern grid control",
    name_he: "בקרת רשת דרום באר שבע",
    city: "beer_sheva",
    category: "electricity",
    service_code: "svc_electric",
    owner_org: "Israel Electric Corp. (simulated)",
    description: "Simulated grid control room for the Negev region.",
  },
  {
    code: "ast_netanya_municipal",
    name: "Netanya municipal information systems",
    name_he: "מערכות המידע העירוניות נתניה",
    city: "netanya",
    category: "municipal",
    service_code: "svc_municipal",
    owner_org: "Municipality (simulated)",
    description: "Simulated citizen services and municipal network core.",
  },
  {
    code: "ast_eilat_transport",
    name: "Eilat regional transportation services",
    name_he: "שירותי התחבורה האזוריים אילת",
    city: "eilat",
    category: "transportation",
    service_code: "svc_transport",
    owner_org: "Port authority (simulated)",
    description: "Simulated port traffic management and border crossing systems.",
  },
  {
    code: "ast_rishon_water",
    name: "Rishon LeZion water network node",
    name_he: "צומת רשת המים ראשון לציון",
    city: "rishon",
    category: "water",
    service_code: "svc_water",
    owner_org: "Mekorot (simulated)",
    description: "Simulated pressure and quality monitoring node.",
  },
  {
    code: "ast_rehovot_medical",
    name: "Rehovot medical research network",
    name_he: "רשת המחקר הרפואי רחובות",
    city: "rehovot",
    category: "healthcare",
    service_code: "svc_hospital_is",
    owner_org: "Research hospital (simulated)",
    description: "Simulated clinical data network supporting regional hospitals.",
  },
  {
    code: "ast_petah_cyber",
    name: "Petah Tikva security operations centre",
    name_he: "מרכז פעולות אבטחה פתח תקווה",
    city: "petah_tikva",
    category: "cybersecurity",
    service_code: "svc_internet",
    owner_org: "Managed security provider (simulated)",
    description: "Simulated SOC serving municipal and healthcare customers.",
  },
  {
    code: "ast_tiberias_emergency",
    name: "Tiberias emergency response centre",
    name_he: "מרכז תגובת חירום טבריה",
    city: "tiberias",
    category: "emergency",
    service_code: "svc_dispatch",
    owner_org: "Regional emergency authority (simulated)",
    description: "Simulated dispatch and alerting hub for the Sea of Galilee area.",
  },
  {
    code: "ast_kiryat_power",
    name: "Kiryat Shmona northern grid substation",
    name_he: "תחנת משנה צפונית קריית שמונה",
    city: "kiryat_shmona",
    category: "electricity",
    service_code: "svc_electric",
    owner_org: "Israel Electric Corp. (simulated)",
    description: "Simulated substation serving the northern border communities.",
  },
  {
    code: "ast_kiryat_comm",
    name: "Kiryat Shmona communications relay",
    name_he: "ממסר תקשורת קריית שמונה",
    city: "kiryat_shmona",
    category: "communications",
    service_code: "svc_emergency_comm",
    owner_org: "National carrier (simulated)",
    description: "Simulated microwave and fibre relay for the northern sector.",
  },
];

/** Builds the full records for seeding (approximate city-area coordinates). */
export function assetSeedRecords() {
  return ASSET_SEED.map((asset, index) => {
    const city = cityOf(asset.city);
    const offsetLat = ((index % 3) - 1) * 0.012;
    const offsetLng = ((index % 4) - 1.5) * 0.012;
    return {
      ...asset,
      city_he: city?.he || "",
      type: CATEGORY_TO_TYPE[asset.category] || "government",
      region: city?.region || "",
      lat: Number((city.lat + offsetLat).toFixed(5)),
      lng: Number((city.lng + offsetLng).toFixed(5)),
      status: "operational",
      incident_codes: [],
      last_updated_at: new Date().toISOString(),
      is_simulated: true,
    };
  });
}

/** Assets associated with an incident, by code or by city name. */
export function assetsForIncident(assets = [], incident) {
  if (!incident) return [];
  const codes = incident.affected_infrastructure || [];
  return assets.filter(
    (asset) =>
      codes.includes(asset.code) ||
      (incident.location_name || "").toLowerCase().includes((asset.city || "").replace(/_/g, " ")) ||
      (asset.city && String(incident.location_name || "").toLowerCase().startsWith(asset.city.replace(/_/g, " ")))
  );
}