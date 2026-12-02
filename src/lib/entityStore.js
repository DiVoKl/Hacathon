import { base44 } from "@/api/base44Client";

/**
 * One shared, throttled cache for every operational collection.
 *
 * The app used to reload all twelve collections on every realtime event, which
 * multiplied into hundreds of `entity_list` calls per minute while the crisis
 * simulation was writing records. This store:
 *   - keeps one cached copy per collection, shared by every component;
 *   - de-duplicates concurrent reads of the same collection;
 *   - serves cached rows within a TTL instead of asking again;
 *   - patches the cache directly from realtime events (no refetch);
 *   - caps list calls at MAX_CALLS per rolling 60s and honours a 429 cooldown.
 */

const WINDOW_MS = 60_000;
const MAX_CALLS = 40; // target ceiling, comfortably under the server's 70
const MIN_GAP_MS = 120; // smooths bursts so calls are spread, not stacked
const DEFAULT_TTL_MS = 20_000;
const COOLDOWN_MS = 20_000;
const MAX_COOLDOWN_MS = 60_000;

const DEV = Boolean(import.meta.env?.DEV);

const collections = new Map();
const callLog = [];
const listeners = new Set();

let cooldownUntil = 0;
let realtimeStop = null;

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

function prune(now) {
  while (callLog.length && now - callLog[0] > WINDOW_MS) callLog.shift();
}

let emitQueued = false;

/** Coalesces every cache change in the same tick into a single React update. */
function emit() {
  if (emitQueued) return;
  emitQueued = true;
  Promise.resolve().then(() => {
    emitQueued = false;
    listeners.forEach((listener) => {
      try {
        listener();
      } catch {
        /* a broken listener must not stop the others */
      }
    });
  });
}

function sortRows(rows, sort) {
  if (!sort) return rows;
  const desc = sort.startsWith("-");
  const field = desc ? sort.slice(1) : sort;
  const copy = rows.slice();
  copy.sort((a, b) => {
    const av = a?.[field];
    const bv = b?.[field];
    if (av == null && bv == null) return 0;
    if (av == null) return 1;
    if (bv == null) return -1;
    if (typeof av === "number" && typeof bv === "number") return desc ? bv - av : av - bv;
    const as = String(av);
    const bs = String(bv);
    return desc ? bs.localeCompare(as) : as.localeCompare(bs);
  });
  return copy;
}

function isRateLimit(error) {
  const message = String(error?.message || "");
  return (
    error?.status === 429 ||
    /rate limit/i.test(message) ||
    error?.data?.extra_data?.reason === "rate_limit" ||
    error?.data?.reason === "rate_limit"
  );
}

/** Server-provided retry delay when present, otherwise a safe default. */
function retryDelay(error) {
  const raw =
    error?.data?.retry_after ??
    error?.data?.retryAfter ??
    error?.retryAfter ??
    error?.data?.extra_data?.retry_after ??
    error?.headers?.["retry-after"];
  let ms = COOLDOWN_MS;
  const value = Number(raw);
  if (Number.isFinite(value) && value > 0) ms = value > 1000 ? value : value * 1000;
  return Math.min(Math.max(ms, 2_000), MAX_COOLDOWN_MS);
}

/**
 * Waits for a free slot. Every caller shares the same window and cooldown.
 * Returns false when the wait would exceed maxWaitMs, so a throttled app falls
 * back to cached rows instead of hanging.
 */
async function acquire(key, maxWaitMs = 5_000) {
  const deadline = Date.now() + maxWaitMs;
  for (;;) {
    const now = Date.now();

    if (now < cooldownUntil) {
      const wait = Math.min(cooldownUntil - now, 1_000);
      if (now + wait > deadline) return false;
      await sleep(wait);
      continue;
    }

    prune(now);

    if (callLog.length >= MAX_CALLS) {
      const wait = Math.max(callLog[0] + WINDOW_MS - now + 50, 100);
      if (now + wait > deadline) return false;
      await sleep(wait);
      continue;
    }

    const last = callLog[callLog.length - 1] || 0;
    if (now - last < MIN_GAP_MS) {
      const wait = MIN_GAP_MS - (now - last);
      if (now + wait > deadline) return false;
      await sleep(wait);
      continue;
    }

    callLog.push(Date.now());
    if (DEV) {
      console.debug(`[nexus/api] list ${key} — ${callLog.length}/${MAX_CALLS} in the last 60s`);
      if (callLog.length >= MAX_CALLS) {
        console.warn(`[nexus/api] ${callLog.length} list calls in 60s — throttling further requests`);
      }
    }
    return true;
  }
}

export function registerCollection(key, entity, sort, limit = 300) {
  if (!collections.has(key)) {
    collections.set(key, {
      key,
      entity,
      sort,
      limit,
      rows: [],
      updatedAt: 0,
      inFlight: null,
      stale: true,
    });
  }
  return key;
}

export function snapshot() {
  const out = {};
  collections.forEach((collection, key) => {
    out[key] = collection.rows;
  });
  return out;
}

export function subscribeAll(listener) {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

export function markStale(keys) {
  const list = Array.isArray(keys) ? keys : [keys];
  list.forEach((key) => {
    const collection = collections.get(key);
    if (collection) collection.stale = true;
  });
}

/**
 * Reads one collection. Returns cached rows immediately when they are still
 * fresh, joins an identical request that is already running, and never throws:
 * on failure (including 429) the last good rows are returned.
 */
export async function loadCollection(key, { force = false, ttl = DEFAULT_TTL_MS } = {}) {
  const collection = collections.get(key);
  if (!collection) return [];

  const isFresh = collection.updatedAt && Date.now() - collection.updatedAt < ttl;
  if (!force && isFresh && !collection.stale) return collection.rows;
  if (collection.inFlight) return collection.inFlight;

  collection.inFlight = (async () => {
    try {
      const acquired = await acquire(key, force ? 15_000 : 5_000);
      if (!acquired) {
        collection.stale = true;
        return collection.rows;
      }
      const result = await base44.entities[collection.entity].list(collection.sort, collection.limit);
      const rows = Array.isArray(result) ? result : result?.items || [];
      collection.rows = sortRows(rows, collection.sort);
      collection.updatedAt = Date.now();
      collection.stale = false;
      emit();
      return collection.rows;
    } catch (error) {
      collection.stale = true;
      if (isRateLimit(error)) {
        const delay = retryDelay(error);
        cooldownUntil = Math.max(cooldownUntil, Date.now() + delay);
        if (DEV) {
          console.warn(`[nexus/api] 429 on ${key} — pausing all requests for ${Math.round(delay / 1000)}s`);
        }
      }
      return collection.rows;
    } finally {
      collection.inFlight = null;
    }
  })();

  return collection.inFlight;
}

export function loadMany(keys, options) {
  return Promise.all(keys.map((key) => loadCollection(key, options)));
}

/**
 * A one-off read for code outside the React tree (the simulation engine). It
 * shares the same budget and cooldown, so it can never push the app over the
 * limit. Returns null when throttled — callers degrade instead of failing.
 */
export async function trackedList(entity, sort, limit = 100, maxWaitMs = 5_000) {
  const acquired = await acquire(entity, maxWaitMs);
  if (!acquired) return null;
  try {
    const result = await base44.entities[entity].list(sort, limit);
    return Array.isArray(result) ? result : result?.items || [];
  } catch (error) {
    if (isRateLimit(error)) {
      cooldownUntil = Math.max(cooldownUntil, Date.now() + retryDelay(error));
    }
    return null;
  }
}

/**
 * Applies a realtime event to the cached rows, so a write never costs a read.
 * A collection that has never been loaded is only marked stale.
 */
export function applyEvent(key, event) {
  const collection = collections.get(key);
  if (!collection || !event) return;
  if (!collection.updatedAt) {
    collection.stale = true;
    return;
  }

  const record = event.data;
  const id = event.id || record?.id;
  if (!id) {
    collection.stale = true;
    return;
  }

  if (event.type === "delete") {
    collection.rows = collection.rows.filter((row) => row.id !== id);
  } else {
    const index = collection.rows.findIndex((row) => row.id === id);
    if (index >= 0) {
      const next = collection.rows.slice();
      next[index] = { ...next[index], ...record };
      collection.rows = sortRows(next, collection.sort);
    } else if (record) {
      collection.rows = sortRows([record, ...collection.rows], collection.sort);
    } else {
      collection.stale = true;
      return;
    }
  }

  collection.updatedAt = Date.now();
  collection.stale = false;
  emit();
}

/** One subscription per entity for the whole app, however many components render. */
export function startRealtime(mapping) {
  if (realtimeStop) return realtimeStop;
  const unsubs = [];
  Object.entries(mapping).forEach(([entity, key]) => {
    try {
      const unsubscribe = base44.entities[entity].subscribe((event) => applyEvent(key, event));
      if (typeof unsubscribe === "function") unsubs.push(unsubscribe);
    } catch {
      /* realtime is an optimisation, not a requirement */
    }
  });
  realtimeStop = () => {
    unsubs.forEach((unsubscribe) => unsubscribe());
    unsubs.length = 0;
    realtimeStop = null;
  };
  return realtimeStop;
}

export function getStats() {
  prune(Date.now());
  return {
    callsLastMinute: callLog.length,
    limit: MAX_CALLS,
    coolingDownUntil: cooldownUntil > Date.now() ? new Date(cooldownUntil).toISOString() : null,
    collections: Array.from(collections.values()).map((collection) => ({
      key: collection.key,
      rows: collection.rows.length,
      stale: collection.stale,
      ageSeconds: collection.updatedAt ? Math.round((Date.now() - collection.updatedAt) / 1000) : null,
    })),
  };
}

if (typeof globalThis !== "undefined" && DEV) {
  globalThis.__NEXUS_API__ = getStats;
}