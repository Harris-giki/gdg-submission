import { NextResponse } from "next/server";
import {
  hashPassword,
  isHashed,
  legacyPasswordMatches,
  verifyPassword,
} from "@/lib/crypto";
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

    const user = await users.findOne(
      { email: String(email).toLowerCase().trim() },
      {
        projection: {
          email: 1,
          password: 1,
          iris_email: 1,
          name: 1,
          full_name: 1,
          cnic: 1,
          phone: 1,
        },
      },
    );

    let valid = false;
    if (user) {
      if (isHashed(user.password)) {
        valid = await verifyPassword(String(password), user.password);
      } else if (legacyPasswordMatches(String(password), user.password)) {
        // Account created before hashing was added: upgrade it to a hash now
        valid = true;
        await users.updateOne(
          { _id: user._id },
          {
            $set: {
              password: await hashPassword(String(password)),
              updatedAt: new Date(),
            },
          },
        );
      }
    }

    if (!user || !valid) {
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
