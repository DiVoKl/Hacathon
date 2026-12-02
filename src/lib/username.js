// Usernames sign in against an internal, non-deliverable address
// ("dana" → "dana@nexus.local"), so nobody has to type a real email.
// Anything containing "@" is treated as a real address and used unchanged,
// which keeps every existing account signing in exactly as before.
export const USERNAME_DOMAIN = "nexus.local";

export function normalizeUsername(value = "") {
  return value
    .trim()
    .toLowerCase()
    .replace(/\s+/g, ".")
    .replace(/[^a-z0-9._-]/g, "");
}

export function resolveLoginAddress(input = "") {
  const value = input.trim();
  if (!value) return "";
  if (value.includes("@")) return value;
  const username = normalizeUsername(value);
  return username ? `${username}@${USERNAME_DOMAIN}` : "";
}

export const isUsernameAddress = (value = "") => value.toLowerCase().endsWith(`@${USERNAME_DOMAIN}`);