import { NextRequest, NextResponse } from "next/server";
import { getUsersCollection } from "@/lib/mongodb";

// The automation server (Railway) owns all automation state; this route relays to it so the
// frontend works the same on Vercel's stateless functions as locally.
const backendUrl = () =>
  process.env.BACKEND_AUTOMATION_URL || "http://localhost:8000";

const backendHeaders = () => ({
  "Content-Type": "application/json",
  // Shared secret: session state contains screenshots of the user's IRIS account
  "X-Rahbar-Key": process.env.AUTOMATION_API_KEY || "",
});

const log = (level: string, message: string, data?: unknown) => {
  console.log(
    `[${new Date().toISOString()}] [AUTOMATION-API] [${level}] ${message}`,
    data ? JSON.stringify(data) : "",
  );
};

async function relay(path: string, init?: RequestInit) {
  const res = await fetch(`${backendUrl()}${path}`, {
    ...init,
    headers: backendHeaders(),
    cache: "no-store",
  });
  const data = await res.json().catch(() => ({}));
  return NextResponse.json(data, { status: res.status });
}

export async function POST(request: NextRequest) {
  try {
    const body = await request.json();
    const { action, sessionId, taxData, userEmail, timeToAutomation } = body;
    log("INFO", `POST action=${action} session=${sessionId ?? "-"}`);

    if (
      ["start", "captcha_answer", "decision"].includes(action) &&
      !sessionId
    ) {
      return NextResponse.json(
        { error: "Session ID required" },
        { status: 400 },
      );
    }

    switch (action) {
      case "start":
        // Awaited: a fire-and-forget request may be dropped when a serverless function returns
        return relay("/api/automation/start", {
          method: "POST",
          body: JSON.stringify({
            sessionId,
            taxData,
            userEmail,
            timeToAutomation,
          }),
        });

      case "captcha_answer":
        return relay(
          `/api/automation/captcha/${encodeURIComponent(sessionId)}`,
          {
            method: "POST",
            body: JSON.stringify({ answer: String(body.answer || "") }),
          },
        );

      case "decision":
        return relay(
          `/api/automation/decision/${encodeURIComponent(sessionId)}`,
          {
            method: "POST",
            body: JSON.stringify({ decision: body.decision }),
          },
        );

      case "increment_retries": {
        // Increment num_of_retries in MongoDB
        log("INFO", `=== INCREMENT_RETRIES for user: ${userEmail} ===`);

        if (!userEmail) {
          log("ERROR", "Missing userEmail");
          return NextResponse.json(
            { error: "userEmail is required" },
            { status: 400 },
          );
        }

        try {
          const users = await getUsersCollection();
          const searchEmail = userEmail.toLowerCase().trim();
          log(
            "INFO",
            `Incrementing num_of_retries for iris_email: ${searchEmail}`,
          );

          // $inc creates the field with value 1 if it doesn't exist
          const result = await users.updateOne(
            { iris_email: searchEmail },
            {
              $inc: { num_of_retries: 1 },
              $set: { updatedAt: new Date() },
            },
          );

          log("INFO", `Update result:`, {
            matchedCount: result.matchedCount,
            modifiedCount: result.modifiedCount,
            upsertedCount: result.upsertedCount,
          });

          if (result.matchedCount > 0) {
            log(
              "INFO",
              `Successfully incremented num_of_retries for user: ${userEmail}`,
            );
            return NextResponse.json({
              success: true,
              matchedCount: result.matchedCount,
              modifiedCount: result.modifiedCount,
            });
          } else {
            log("WARN", `No document found or updated for user: ${userEmail}`);
            return NextResponse.json(
              {
                success: false,
                message: "User not found or update failed",
                matchedCount: result.matchedCount,
                modifiedCount: result.modifiedCount,
              },
              { status: 404 },
            );
          }
        } catch (error) {
          log("ERROR", `Error incrementing retries: ${error}`);
          console.error("Full error:", error);
          return NextResponse.json(
            { error: "Failed to increment retries", details: String(error) },
            { status: 500 },
          );
        }
      }

      case "update_time_to_automation": {
        // Update time_to_automation in MongoDB
        log("INFO", `=== UPDATE_TIME_TO_AUTOMATION for user: ${userEmail} ===`);
        log("INFO", `Time to automation: ${timeToAutomation} seconds`);

        if (
          !userEmail ||
          timeToAutomation === null ||
          timeToAutomation === undefined
        ) {
          log("ERROR", "Missing userEmail or timeToAutomation");
          return NextResponse.json(
            { error: "userEmail and timeToAutomation are required" },
            { status: 400 },
          );
        }

        try {
          const users = await getUsersCollection();

          const result = await users.updateOne(
            { iris_email: userEmail.toLowerCase().trim() },
            {
              $set: {
                time_to_automation: timeToAutomation,
                updatedAt: new Date(),
              },
            },
          );

          // Check matchedCount (document found) instead of modifiedCount
          // modifiedCount can be 0 if the value is the same, but the update still succeeded
          if (result.matchedCount > 0) {
            log(
              "INFO",
              `Updated time_to_automation to ${timeToAutomation} seconds for user: ${userEmail} (matched: ${result.matchedCount}, modified: ${result.modifiedCount})`,
            );
            return NextResponse.json({ success: true });
          } else {
            log("WARN", `No document found for user: ${userEmail}`);
            return NextResponse.json(
              { success: false, message: "User not found" },
              { status: 404 },
            );
          }
        } catch (error) {
          log("ERROR", `Error updating time_to_automation: ${error}`);
          return NextResponse.json(
            { error: "Failed to update time_to_automation" },
            { status: 500 },
          );
        }
      }

      default:
        return NextResponse.json({ error: "Invalid action" }, { status: 400 });
    }
  } catch (error) {
    log("ERROR", `Automation API error: ${error}`);
    return NextResponse.json(
      { error: "Internal server error" },
      { status: 500 },
    );
  }
}

export async function GET(request: NextRequest) {
  const { searchParams } = new URL(request.url);
  const sessionId = searchParams.get("sessionId");
  if (!sessionId) {
    return NextResponse.json({ error: "Session ID required" }, { status: 400 });
  }
  const have = searchParams.get("have") ?? "-1";
  try {
    return await relay(
      `/api/automation/state/${encodeURIComponent(sessionId)}?have=${encodeURIComponent(have)}`,
    );
  } catch (error) {
    log("ERROR", `State relay failed: ${error}`);
    return NextResponse.json(
      { error: "Automation server unreachable" },
      { status: 502 },
    );
  }
}
