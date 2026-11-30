import { type Collection, type Document, MongoClient } from "mongodb";

// One client per server process, reused across requests (and across hot reloads in dev).
// Opening a fresh Atlas connection per request costs a DNS + TLS + auth round trip each time.
declare global {
  var _mongoClientPromise: Promise<MongoClient> | undefined;
}

function connectionString(): string {
  const raw = process.env.MONGODB_CONNECTION_STRING;
  if (!raw) {
    throw new Error("MONGODB_CONNECTION_STRING is not defined");
  }
  let uri = raw.trim().replace(/\/$/, "");
  if (!uri.includes("?")) {
    uri += "?retryWrites=true&w=majority";
  }
  return uri;
}

export function getMongoClient(): Promise<MongoClient> {
  if (!global._mongoClientPromise) {
    const client = new MongoClient(connectionString(), {
      // Each serverless instance holds its own pool; keep it small for Atlas connection limits
      maxPoolSize: 10,
      serverSelectionTimeoutMS: 10000,
    });
    global._mongoClientPromise = client.connect().catch((err) => {
      // Don't cache a failed connection; the next request retries
      global._mongoClientPromise = undefined;
      throw err;
    });
  }
  return global._mongoClientPromise;
}

export async function getUsersCollection<
  T extends Document = Document,
>(): Promise<Collection<T>> {
  const client = await getMongoClient();
  return client
    .db(process.env.MONGODB_DATABASE_NAME || "users_auth")
    .collection<T>("users");
}

// Maps driver errors to a safe client-facing message
export function dbErrorMessage(error: unknown, fallback: string): string {
  const err = error as { code?: number; codeName?: string; message?: string };
  if (
    err.code === 8000 ||
    err.codeName === "AtlasError" ||
    err.message?.includes("authentication failed")
  ) {
    return "Database authentication failed. Please verify your MongoDB credentials.";
  }
  if (err.message?.includes("MONGODB_CONNECTION_STRING")) {
    return "Server configuration error";
  }
  return `${fallback}: ${err.message || "Unknown error"}`;
}
