import {
  createCipheriv,
  randomBytes,
  scrypt,
  type ScryptOptions,
  timingSafeEqual,
} from "node:crypto";

/**
 * Password protection shared with the backend (backend/src/secret_crypto.py uses the same formats).
 *
 * - Login passwords are hashed one-way with scrypt:   scrypt$N$r$p$<salt b64>$<hash b64>
 * - IRIS passwords are encrypted with AES-256-GCM:   enc:v1:<b64 of iv(12) | tag(16) | ciphertext>
 *   because the automation server must recover them to log in to the IRIS portal.
 */

const SCRYPT_PREFIX = "scrypt$";
const ENC_PREFIX = "enc:v1:";
const SCRYPT_N = 16384;
const SCRYPT_R = 8;
const SCRYPT_P = 1;
const SCRYPT_LEN = 64;

function scryptAsync(
  password: string,
  salt: Buffer,
  keylen: number,
  options: ScryptOptions,
): Promise<Buffer> {
  return new Promise((resolve, reject) => {
    scrypt(password, salt, keylen, options, (err, key) =>
      err ? reject(err) : resolve(key),
    );
  });
}

export function isHashed(value: unknown): value is string {
  return typeof value === "string" && value.startsWith(SCRYPT_PREFIX);
}

export async function hashPassword(password: string): Promise<string> {
  const salt = randomBytes(16);
  const digest = await scryptAsync(password, salt, SCRYPT_LEN, {
    N: SCRYPT_N,
    r: SCRYPT_R,
    p: SCRYPT_P,
  });
  return [
    "scrypt",
    SCRYPT_N,
    SCRYPT_R,
    SCRYPT_P,
    salt.toString("base64"),
    digest.toString("base64"),
  ].join("$");
}

export async function verifyPassword(
  password: string,
  stored: string,
): Promise<boolean> {
  if (!isHashed(stored)) return false;
  const parts = stored.split("$");
  if (parts.length !== 6) return false;
  const [, n, r, p, saltB64, hashB64] = parts;
  const expected = Buffer.from(hashB64, "base64");
  const digest = await scryptAsync(
    password,
    Buffer.from(saltB64, "base64"),
    expected.length,
    { N: Number(n), r: Number(r), p: Number(p) },
  );
  return digest.length === expected.length && timingSafeEqual(digest, expected);
}

/** Constant-time comparison for accounts created before hashing was added. */
export function legacyPasswordMatches(password: string, stored: unknown) {
  if (typeof stored !== "string") return false;
  const a = Buffer.from(password, "utf8");
  const b = Buffer.from(stored, "utf8");
  return a.length === b.length && timingSafeEqual(a, b);
}

function encryptionKey(): Buffer | null {
  const raw = process.env.IRIS_ENCRYPTION_KEY;
  if (!raw) return null;
  const key = Buffer.from(raw, "base64");
  if (key.length !== 32) {
    throw new Error("IRIS_ENCRYPTION_KEY must be base64 of exactly 32 bytes");
  }
  return key;
}

export function encryptSecret(plaintext: string, key: Buffer): string {
  const iv = randomBytes(12);
  const cipher = createCipheriv("aes-256-gcm", key, iv);
  const ciphertext = Buffer.concat([
    cipher.update(plaintext, "utf8"),
    cipher.final(),
  ]);
  const tag = cipher.getAuthTag();
  return ENC_PREFIX + Buffer.concat([iv, tag, ciphertext]).toString("base64");
}

/**
 * Encrypts the IRIS password for storage. IRIS_ENCRYPTION_KEY is required in production;
 * in local development without a key the value is stored as entered, with a warning.
 */
export function protectIrisPassword(plaintext: string): string {
  const key = encryptionKey();
  if (key) return encryptSecret(plaintext, key);
  if (process.env.NODE_ENV === "production") {
    throw new Error("IRIS_ENCRYPTION_KEY is not configured");
  }
  console.warn(
    "IRIS_ENCRYPTION_KEY is not set: storing the IRIS password unencrypted (development only).",
  );
  return plaintext;
}
