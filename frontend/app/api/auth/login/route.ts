import { NextResponse } from "next/server";
import { dbErrorMessage, getUsersCollection } from "@/lib/mongodb";

export async function POST(req: Request) {
  try {
    const { email, password } = await req.json();

    if (!email || !password) {
      return NextResponse.json(
        { error: "Email and password are required" },
        { status: 400 },
      );
    }

    const users = await getUsersCollection();

    // Check if user exists with matching email and password
    const user = await users.findOne(
      {
        email: email.toLowerCase().trim(),
        password: password, // In production, this should be hashed
      },
      {
        projection: {
          email: 1,
          iris_email: 1,
          name: 1,
          full_name: 1,
          cnic: 1,
          phone: 1,
        },
      },
    );

    if (!user) {
      return NextResponse.json(
        { error: "Invalid credentials. Please try again." },
        { status: 401 },
      );
    }

    return NextResponse.json({
      success: true,
      email: user.email,
      iris_email: user.iris_email || user.email, // Fallback to email if iris_email not set
      name: user.name || user.full_name || "User",
      cnic: user.cnic || "",
      phone: user.phone || "",
    });
  } catch (error: unknown) {
    console.error("Login error:", error);
    return NextResponse.json(
      {
        error: dbErrorMessage(error, "An error occurred during authentication"),
      },
      { status: 500 },
    );
  }
}
